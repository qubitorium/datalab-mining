"""Universal, content-aware dataset loader for CSV, TSV, TXT, DATA, XLSX (1 sheet), ARFF, JSON, and ZIP."""

from __future__ import annotations

import csv
import io
import os
import re
import zipfile
from typing import Any

import arff as liac_arff
import numpy as np
import openpyxl
import pandas as pd
from scipy.io import arff as scipy_arff

HIDDEN_NA_TOKENS = {"?", "NA", "N/A", "na", "n/a", "null", "NULL", "None", "none", "nan", "NaN", ""}

ZIP_DATA_PRIORITY = [".csv", ".xlsx", ".arff", ".tsv", ".tab", ".data", ".dat", ".txt", ".json", ".jsonl"]
ZIP_IGNORE_EXTS = {".names", ".md", ".pdf", ".doc", ".docx", ".png", ".jpg", ".jpeg", ".gif", ".py", ".ipynb"}


def _decode_bytes(raw_bytes: bytes) -> tuple[str, str]:
    """Decode raw bytes trying UTF-8 BOM, UTF-8, CP1252, and Latin-1."""
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw_bytes.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace"), "utf-8-replace"


def _normalize_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Clean column headers, decode bytes cells, normalize hidden missing tokens, and drop empty rows."""
    warnings: list[str] = []
    df = df.copy()

    # Clean column names
    clean_cols: list[str] = []
    seen: dict[str, int] = {}
    for idx, col in enumerate(df.columns):
        name = str(col).strip()
        if not name or name.lower() == "nan":
            name = f"col_{idx + 1}"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 0
        clean_cols.append(name)
    df.columns = clean_cols

    # Decode bytes values and replace hidden missing markers
    hidden_na_count = 0
    for col in df.columns:
        if df[col].dtype == object or pd.api.types.is_string_dtype(df[col]):
            def _clean_cell(val: Any) -> Any:
                nonlocal hidden_na_count
                if val is None or (isinstance(val, float) and np.isnan(val)):
                    return np.nan
                if isinstance(val, (bytes, bytearray)):
                    val = val.decode("utf-8", errors="replace")
                if isinstance(val, str):
                    stripped = val.strip()
                    if stripped in HIDDEN_NA_TOKENS:
                        hidden_na_count += 1
                        return np.nan
                    return stripped
                return val

            df[col] = df[col].map(_clean_cell)

    if hidden_na_count > 0:
        warnings.append(
            f"{hidden_na_count} marqueur(s) manquant(s) textuel(s) ('?', 'NA', 'null', vide) converti(s) en NaN."
        )

    # Drop completely empty rows
    empty_rows = int(df.isna().all(axis=1).sum())
    if empty_rows > 0:
        df = df.dropna(how="all").reset_index(drop=True)
        warnings.append(f"{empty_rows} ligne(s) entièrement vide(s) ignorée(s) à l'import.")

    empty_cols = [c for c in df.columns if df[c].isna().all()]
    if empty_cols:
        warnings.append(
            f"Colonne(s) entièrement vide(s) détectée(s) : {', '.join(empty_cols)} (conservée(s) pour inspection)."
        )

    if df.shape[0] == 0 or df.shape[1] == 0:
        raise ValueError("Le fichier importé ne contient aucune donnée exploitable.")

    return df, warnings


def _looks_like_arff(text: str) -> bool:
    """Content-sniff ARFF headers (ignoring leading % comments) even if extension is .txt or .data."""
    non_comment = [
        ln.strip().lower()
        for ln in text.splitlines()
        if ln.strip() and not ln.lstrip().startswith("%")
    ][:150]
    has_rel = any(line.startswith("@relation") for line in non_comment)
    has_attr = any(line.startswith("@attribute") for line in non_comment)
    has_data = any(line.startswith("@data") for line in non_comment)
    return (has_rel and has_data) or (has_attr and has_data)


def _looks_like_json(text: str) -> bool:
    stripped = text.lstrip()
    return stripped.startswith("[") or stripped.startswith("{")


def _detect_delimiter(lines: list[str]) -> tuple[str, str]:
    """Detect delimiter reliably across sample non-empty lines, including whitespace-separated files."""
    sample_lines = [ln for ln in lines if ln.strip() and not ln.lstrip().startswith(("#", "%"))][:20]
    if not sample_lines:
        return ",", "virgule (,)"

    # 1. Measure consistent column counts (>1) for standard delimiters
    candidates = [(",", "virgule (,)"), (";", "point-virgule (;)"), ("\t", "TAB"), ("|", "pipe (|)")]
    best_delim = None
    best_score = -1.0

    for delim, label in candidates:
        counts = []
        for ln in sample_lines:
            try:
                row = next(csv.reader([ln], delimiter=delim))
                counts.append(len(row))
            except Exception:
                counts.append(len(ln.split(delim)))
        if counts and min(counts) > 1:
            # Prefer delimiters that give constant column width across lines
            consistency = 1.0 if len(set(counts)) == 1 else 0.5 / len(set(counts))
            score = consistency * 100.0 + float(np.median(counts))
            if score > best_score:
                best_score = score
                best_delim = (delim, label)

    if best_delim is not None:
        return best_delim

    # 2. Try csv.Sniffer as secondary check
    try:
        dialect = csv.Sniffer().sniff("\n".join(sample_lines), delimiters=",;\t|")
        label = {"\t": "TAB", ",": "virgule (,)", ";": "point-virgule (;)", "|": "pipe (|)"}.get(
            dialect.delimiter, dialect.delimiter
        )
        return dialect.delimiter, label
    except csv.Error:
        pass

    # 3. Check whitespace separation (common in .txt / .dat scientific datasets)
    ws_counts = [len(re.split(r"\s+", ln.strip())) for ln in sample_lines]
    if ws_counts and min(ws_counts) > 1:
        return r"\s+", "espaces / tabulation"

    return ",", "virgule (,)"


def _is_number_token(val: Any) -> bool:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return False
    s = str(val).strip().replace('"', "").replace("'", "").replace(",", ".")
    if not s or s in HIDDEN_NA_TOKENS:
        return False
    try:
        float(s)
        return True
    except ValueError:
        return False


def _detect_has_header(preview_df: pd.DataFrame) -> bool:
    """Heuristically determine whether row 0 is a header row or data (for headerless .data/.txt/.csv)."""
    if preview_df.shape[0] < 2:
        return True

    row0 = [preview_df.iloc[0, c] for c in range(preview_df.shape[1])]
    non_empty_r0 = [v for v in row0 if not pd.isna(v) and str(v).strip() != ""]
    if not non_empty_r0:
        return True

    # If >= 40% of row 0 cells parse as numbers, row 0 is almost certainly data (e.g. Iris: 4/5 = 80%)
    num_flags_r0 = [_is_number_token(v) for v in row0]
    if sum(num_flags_r0) / len(row0) >= 0.40:
        return False

    # If row 0 has duplicate labels, it's probably data values (e.g. yes,no,yes)
    str_r0 = [str(v).strip().lower() for v in non_empty_r0]
    if len(set(str_r0)) < len(str_r0):
        return False

    # If row 0 has at least 1 numeric value and matches the exact type signature of row 1 -> data
    row1 = [preview_df.iloc[1, c] for c in range(preview_df.shape[1])]
    num_flags_r1 = [_is_number_token(v) for v in row1]
    if any(num_flags_r0) and num_flags_r0 == num_flags_r1:
        return False

    return True


def _load_delimited_text(
    text: str,
    encoding: str,
    ext: str,
    has_header: str = "auto",
) -> tuple[pd.DataFrame, dict[str, Any]]:
    lines = text.splitlines()
    # Check if there are leading comment lines (# or %)
    has_hash_comments = any(ln.lstrip().startswith("#") for ln in lines[:30])
    delim, delim_label = _detect_delimiter(lines)

    read_kwargs: dict[str, Any] = {
        "sep": delim,
        "keep_default_na": True,
        "na_values": list(HIDDEN_NA_TOKENS),
        "skipinitialspace": True,
        "skip_blank_lines": True,
    }
    if delim == r"\s+":
        read_kwargs["engine"] = "python"
    if has_hash_comments:
        read_kwargs["comment"] = "#"

    detected_header = True
    if has_header == "no":
        detected_header = False
    elif has_header == "yes":
        detected_header = True
    else:
        preview = pd.read_csv(io.StringIO(text), header=None, nrows=10, **read_kwargs)
        detected_header = _detect_has_header(preview)

    if detected_header:
        df = pd.read_csv(io.StringIO(text), header=0, **read_kwargs)
    else:
        df = pd.read_csv(io.StringIO(text), header=None, **read_kwargs)
        df.columns = [f"col_{i + 1}" for i in range(df.shape[1])]

    df, warnings = _normalize_dataframe(df)
    if not detected_header:
        warnings.insert(
            0,
            f"Aucune ligne d'en-tête détectée : {df.shape[1]} colonnes nommées automatiquement (col_1..col_{df.shape[1]}). "
            "Vous pouvez les renommer ci-dessous.",
        )

    fmt_map = {".tsv": "TSV", ".tab": "TSV", ".data": "DATA", ".dat": "DAT", ".txt": "TXT", ".csv": "CSV"}
    fmt_label = fmt_map.get(ext, "TEXTE")

    return df, {
        "format": fmt_label,
        "encoding": encoding,
        "delimiter": delim_label,
        "has_header": detected_header,
        "warnings": warnings,
    }


def _load_excel(raw_bytes: bytes, has_header: str = "auto") -> tuple[pd.DataFrame, dict[str, Any]]:
    wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
    sheet_names = list(wb.sheetnames)
    wb.close()

    if len(sheet_names) != 1:
        raise ValueError(
            f"Ce fichier Excel contient {len(sheet_names)} feuilles ({', '.join(sheet_names)}). "
            "Conformément au cahier des charges, seuls les fichiers Excel à une seule feuille sont acceptés."
        )

    header_arg = None if has_header == "no" else 0
    if has_header == "auto":
        preview = pd.read_excel(io.BytesIO(raw_bytes), sheet_name=sheet_names[0], engine="openpyxl", header=None, nrows=10)
        if not _detect_has_header(preview):
            header_arg = None

    df = pd.read_excel(
        io.BytesIO(raw_bytes),
        sheet_name=sheet_names[0],
        engine="openpyxl",
        header=header_arg,
        na_values=list(HIDDEN_NA_TOKENS),
    )
    if header_arg is None:
        df.columns = [f"col_{i + 1}" for i in range(df.shape[1])]

    df, warnings = _normalize_dataframe(df)
    if header_arg is None:
        warnings.insert(0, f"Aucune ligne d'en-tête détectée dans Excel : colonnes nommées col_1..col_{df.shape[1]}.")

    return df, {
        "format": "XLSX",
        "sheet_name": sheet_names[0],
        "sheet_count": 1,
        "has_header": header_arg is not None,
        "warnings": warnings,
    }


def _load_arff(text: str, encoding: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    warnings: list[str] = []
    parser_used = "scipy.io.arff"

    try:
        data, meta = scipy_arff.loadarff(io.StringIO(text))
        df = pd.DataFrame(data)
        arff_meta = {
            "relation": getattr(meta, "name", None),
            "attributes": list(meta.names()) if hasattr(meta, "names") else list(df.columns),
        }
    except Exception:
        parser_used = "liac-arff"
        parsed = liac_arff.loads(text)
        cols = [attr[0] for attr in parsed["attributes"]]
        df = pd.DataFrame(parsed["data"], columns=cols)
        arff_meta = {
            "relation": parsed.get("relation"),
            "attributes": cols,
        }

    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].map(
                lambda v: v.decode("utf-8", errors="replace").strip() if isinstance(v, (bytes, bytearray)) else v
            )

    df, norm_warnings = _normalize_dataframe(df)
    warnings.extend(norm_warnings)

    return df, {
        "format": "ARFF",
        "encoding": encoding,
        "parser": parser_used,
        "relation": arff_meta.get("relation"),
        "has_header": True,
        "warnings": warnings,
    }


def _load_json(text: str, encoding: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    try:
        df = pd.read_json(io.StringIO(text))
    except ValueError:
        df = pd.read_json(io.StringIO(text), lines=True)

    df, warnings = _normalize_dataframe(df)
    return df, {
        "format": "JSON",
        "encoding": encoding,
        "has_header": True,
        "warnings": warnings,
    }


def _load_zip(raw_bytes: bytes, has_header: str = "auto") -> tuple[pd.DataFrame, dict[str, Any]]:
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        entries = []
        for info in zf.infolist():
            if info.is_dir() or info.file_size == 0:
                continue
            name = info.filename
            base = os.path.basename(name)
            if name.startswith("__MACOSX") or base.startswith("."):
                continue
            ext = os.path.splitext(base)[1].lower()
            if ext in ZIP_IGNORE_EXTS or base.lower() in ("index", "readme", "license"):
                continue
            entries.append((name, ext, info.file_size))

        if not entries:
            raise ValueError("L'archive ZIP ne contient aucun fichier de données exploitable (.csv, .xlsx, .arff, .data, .txt).")

        def _rank(item: tuple[str, str, int]) -> tuple[int, int]:
            _, ext, size = item
            prio = ZIP_DATA_PRIORITY.index(ext) if ext in ZIP_DATA_PRIORITY else len(ZIP_DATA_PRIORITY)
            # Prefer bezdek/main files equally by priority, then larger data file
            return (prio, -size)

        entries.sort(key=_rank)
        chosen_name, _, _ = entries[0]
        inner_bytes = zf.read(chosen_name)

    df, meta = load_dataset_from_bytes(os.path.basename(chosen_name), inner_bytes, has_header=has_header)
    meta.setdefault("warnings", []).insert(
        0, f"Fichier extrait automatiquement de l'archive ZIP : '{chosen_name}'."
    )
    meta["archive_source"] = True
    return df, meta


def load_dataset_from_bytes(
    filename: str,
    raw_bytes: bytes,
    has_header: str = "auto",
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Dispatch dataset loading by extension and content inspection."""
    if not filename:
        raise ValueError("Nom de fichier manquant.")
    if not raw_bytes:
        raise ValueError("Le fichier envoyé est vide (0 octet).")

    ext = os.path.splitext(filename)[1].lower()

    if ext == ".zip":
        df, meta = _load_zip(raw_bytes, has_header=has_header)
        meta["filename"] = os.path.basename(filename)
        return df, meta

    if ext in (".xlsx", ".xlsm"):
        df, meta = _load_excel(raw_bytes, has_header=has_header)
        meta["filename"] = os.path.basename(filename)
        return df, meta

    if ext == ".xls":
        raise ValueError(
            "Le format binaire hérité .xls n'est pas supporté. Enregistrez la feuille unique au format .xlsx ou .csv."
        )

    # Text-based formats (.csv, .arff, .txt, .data, .dat, .tsv, .json, etc.)
    text, encoding = _decode_bytes(raw_bytes)
    if "\x00" in text[:1024]:
        raise ValueError(
            f"Le fichier '{os.path.basename(filename)}' semble être un binaire non pris en charge."
        )

    if ext == ".arff" or _looks_like_arff(text):
        df, meta = _load_arff(text, encoding)
    elif ext in (".json", ".jsonl", ".ndjson") or _looks_like_json(text):
        df, meta = _load_json(text, encoding)
    else:
        df, meta = _load_delimited_text(text, encoding, ext=ext, has_header=has_header)

    meta["filename"] = os.path.basename(filename)
    return df, meta
