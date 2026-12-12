"""Exploratory Data Analysis (EDA) engine matching TP1 & tp mod sim.pdf."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

from .state import SessionState


def _json_safe(val: Any) -> Any:
    """Convert numpy/pandas scalars and NaNs into JSON-serializable Python primitives."""
    if val is None:
        return None
    if isinstance(val, (float, np.floating)):
        if np.isnan(val) or np.isinf(val):
            return None
        return float(val)
    if isinstance(val, (int, np.integer)):
        return int(val)
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    if pd.isna(val):
        return None
    return str(val) if not isinstance(val, str) else val


def _df_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        records.append({col: _json_safe(row[col]) for col in df.columns})
    return records


def _detect_numeric_in_text(series: pd.Series) -> tuple[bool, str | None]:
    """Detect columns stored as object/string that actually represent numbers (e.g. '"7420"', '12,5')."""
    non_null = series.dropna()
    if len(non_null) == 0:
        return False, None
    sample = non_null.astype(str).head(100)
    cleaned = (
        sample.str.replace('"', "", regex=False)
        .str.replace("'", "", regex=False)
        .str.replace(" ", "", regex=False)
        .str.replace(",", ".", regex=False)
    )
    numeric = pd.to_numeric(cleaned, errors="coerce")
    ratio = float(numeric.notna().mean())
    if ratio >= 0.85:
        has_quotes = bool(sample.str.contains(r'["\']').any())
        has_comma = bool(sample.str.contains(r"\d,\d").any())
        if has_quotes:
            return True, "Contient des guillemets autour de valeurs numériques"
        if has_comma:
            return True, "Contient des virgules décimales (format FR)"
        return True, "Stocké en texte malgré un contenu numérique"
    return False, None


def _active_df(state: SessionState) -> pd.DataFrame:
    if state.df is None:
        raise ValueError("Aucun jeu de données chargé.")
    return state.df


def get_overview(state: SessionState) -> dict[str, Any]:
    """Return shape, memory, column types, missing counts, duplicates, head(5), and trap diagnostics."""
    df = _active_df(state)
    n_rows, n_cols = df.shape
    mem_kb = float(df.memory_usage(deep=True).sum() / 1024.0)
    dup_mask = df.duplicated(keep="first")
    dup_count = int(dup_mask.sum())
    dup_indices = df.index[dup_mask].tolist()[:50]
    dup_preview = _df_to_records(df[df.duplicated(keep=False)].head(20))

    columns_info: list[dict[str, Any]] = []
    traps: list[dict[str, Any]] = []

    for col in df.columns:
        s = df[col]
        is_num = bool(pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s))
        na_count = int(s.isna().sum())
        na_pct = round(100.0 * na_count / max(n_rows, 1), 2)
        non_null = s.dropna()
        unique_count = int(non_null.nunique())
        top_freq_pct = 0.0
        if len(non_null) > 0:
            top_freq_pct = round(100.0 * float(non_null.value_counts().iloc[0]) / len(non_null), 2)

        sample_vals = [_json_safe(v) for v in non_null.head(3).tolist()]
        num_in_text, num_reason = (False, None)
        if not is_num:
            num_in_text, num_reason = _detect_numeric_in_text(s)
            if num_in_text:
                traps.append({
                    "kind": "numeric_as_text",
                    "severity": "warning",
                    "column": col,
                    "message": f"'{col}' est typé texte mais semble numérique ({num_reason}).",
                })

        is_id_like = bool(
            re.match(r"^(unnamed:\s*0|id|index)$", col.strip().lower())
            or (is_num and unique_count == n_rows and n_rows > 10 and s.is_monotonic_increasing)
        )
        if is_id_like:
            traps.append({
                "kind": "index_column",
                "severity": "info",
                "column": col,
                "message": f"'{col}' ressemble à une colonne d'index/ID (peut masquer des doublons).",
            })

        if na_pct >= 50.0:
            traps.append({
                "kind": "quasi_empty",
                "severity": "warning",
                "column": col,
                "message": f"'{col}' est quasi vide ({na_pct:.1f}% de valeurs manquantes).",
            })
        elif unique_count <= 1 or (top_freq_pct >= 95.0 and len(non_null) > 5):
            traps.append({
                "kind": "quasi_constant",
                "severity": "info",
                "column": col,
                "message": f"'{col}' est quasi constant ({top_freq_pct:.1f}% sur la valeur dominante).",
            })

        columns_info.append({
            "name": col,
            "dtype": str(s.dtype),
            "kind": "numeric" if is_num else "categorical",
            "missing_count": na_count,
            "missing_pct": na_pct,
            "unique_count": unique_count,
            "top_freq_pct": top_freq_pct,
            "sample_values": sample_vals,
            "numeric_in_text": num_in_text,
            "is_id_like": is_id_like,
        })

    if dup_count > 0:
        traps.append({
            "kind": "duplicates",
            "severity": "warning",
            "column": None,
            "message": f"{dup_count} ligne(s) dupliquée(s) détectée(s) dans le jeu actuel.",
        })

    return {
        "dataset_name": state.dataset_name,
        "dataset_format": state.dataset_format,
        "load_meta": state.load_meta,
        "shape": [int(n_rows), int(n_cols)],
        "memory_kb": round(mem_kb, 2),
        "total_missing": int(df.isna().sum().sum()),
        "duplicate_count": dup_count,
        "duplicate_indices": dup_indices,
        "duplicate_preview": dup_preview,
        "columns": columns_info,
        "head_5": _df_to_records(df.head(5)),
        "traps": traps,
    }


def get_rows(state: SessionState, page: int = 1, page_size: int = 25) -> dict[str, Any]:
    df = _active_df(state)
    total = len(df)
    page_size = max(5, min(page_size, 100))
    total_pages = max(1, (total + page_size - 1) // page_size)
    page = max(1, min(page, total_pages))
    start = (page - 1) * page_size
    end = start + page_size
    chunk = df.iloc[start:end]
    return {
        "columns": list(df.columns),
        "rows": _df_to_records(chunk),
        "page": page,
        "page_size": page_size,
        "total_rows": total,
        "total_pages": total_pages,
    }


def get_distributions(state: SessionState) -> dict[str, Any]:
    """Compute 5-number summary + histograms for numeric cols, frequencies + case anomalies for categoricals."""
    df = _active_df(state)
    num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])]
    cat_cols = [c for c in df.columns if c not in num_cols]

    numeric_summaries: list[dict[str, Any]] = []
    for col in num_cols:
        s = df[col].dropna().astype(float)
        if len(s) == 0:
            numeric_summaries.append({
                "column": col,
                "count": 0,
                "min": None, "q1": None, "median": None, "q3": None, "max": None,
                "mean": None, "std": None,
                "bins": [],
            })
            continue

        q1, med, q3 = np.percentile(s, [25, 50, 75])
        n_bins = min(20, max(5, int(np.sqrt(len(s)))))
        if float(s.min()) == float(s.max()):
            counts = [int(len(s))]
            edges = [float(s.min()), float(s.min()) + 1.0]
        else:
            counts_arr, edges_arr = np.histogram(s, bins=n_bins)
            counts = [int(x) for x in counts_arr]
            edges = [float(x) for x in edges_arr]

        bins = [
            {"x0": round(edges[i], 4), "x1": round(edges[i + 1], 4), "count": counts[i]}
            for i in range(len(counts))
        ]
        numeric_summaries.append({
            "column": col,
            "count": int(len(s)),
            "min": round(float(s.min()), 4),
            "q1": round(float(q1), 4),
            "median": round(float(med), 4),
            "q3": round(float(q3), 4),
            "max": round(float(s.max()), 4),
            "mean": round(float(s.mean()), 4),
            "std": round(float(s.std(ddof=1)) if len(s) > 1 else 0.0, 4),
            "bins": bins,
        })

    categorical_summaries: list[dict[str, Any]] = []
    for col in cat_cols:
        s = df[col].dropna().astype(str)
        vc = s.value_counts()
        total_valid = int(len(s))
        values = [
            {
                "label": str(k),
                "count": int(v),
                "pct": round(100.0 * int(v) / max(total_valid, 1), 2),
            }
            for k, v in vc.head(30).items()
        ]

        # Detect case / whitespace anomalies (e.g., FUrnished vs furnished)
        groups: dict[str, list[str]] = {}
        for raw_val in vc.index:
            norm = str(raw_val).strip().lower()
            groups.setdefault(norm, []).append(str(raw_val))
        case_anomalies = [
            {"normalized": norm, "variants": variants}
            for norm, variants in groups.items()
            if len(variants) > 1
        ]

        categorical_summaries.append({
            "column": col,
            "count": total_valid,
            "unique_count": int(vc.shape[0]),
            "missing_count": int(df[col].isna().sum()),
            "values": values,
            "case_anomalies": case_anomalies,
        })

    return {
        "numeric": numeric_summaries,
        "categorical": categorical_summaries,
    }


def get_correlation(state: SessionState, threshold: float = 0.90) -> dict[str, Any]:
    """Compute Pearson correlation matrix in decimal (-1..1) and percentage (-100..100)."""
    df = _active_df(state)
    num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])]
    if len(num_cols) < 2:
        return {
            "columns": num_cols,
            "matrix": [],
            "matrix_pct": [],
            "high_pairs": [],
            "message": "Moins de deux colonnes numériques disponibles pour calculer une corrélation.",
        }

    corr = df[num_cols].corr(method="pearson").fillna(0.0)
    matrix = [[round(float(corr.iloc[i, j]), 4) for j in range(len(num_cols))] for i in range(len(num_cols))]
    matrix_pct = [[round(float(corr.iloc[i, j]) * 100.0, 1) for j in range(len(num_cols))] for i in range(len(num_cols))]

    high_pairs: list[dict[str, Any]] = []
    for i in range(len(num_cols)):
        for j in range(i + 1, len(num_cols)):
            r = float(corr.iloc[i, j])
            if abs(r) >= threshold:
                high_pairs.append({
                    "col_a": num_cols[i],
                    "col_b": num_cols[j],
                    "r": round(r, 4),
                    "pct": round(r * 100.0, 1),
                })

    return {
        "columns": num_cols,
        "matrix": matrix,
        "matrix_pct": matrix_pct,
        "high_pairs": high_pairs,
        "threshold": threshold,
    }


def compute_boxplots_for_df(df: pd.DataFrame, columns: list[str] | None = None) -> list[dict[str, Any]]:
    """Compute IQR statistics, whiskers, and outlier points for numeric columns."""
    num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])]
    if columns is not None:
        num_cols = [c for c in columns if c in num_cols]

    results: list[dict[str, Any]] = []
    for col in num_cols:
        s = df[col].dropna().astype(float)
        if len(s) == 0:
            continue
        q1, median, q3 = [float(x) for x in np.percentile(s, [25, 50, 75])]
        iqr = q3 - q1
        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr

        inliers = s[(s >= lower_bound) & (s <= upper_bound)]
        outliers = s[(s < lower_bound) | (s > upper_bound)]
        whisker_low = float(inliers.min()) if len(inliers) > 0 else float(s.min())
        whisker_high = float(inliers.max()) if len(inliers) > 0 else float(s.max())

        # Sample up to 40 outlier points evenly for clean SVG rendering
        out_vals = outliers.sort_values().tolist()
        if len(out_vals) > 40:
            idx = np.linspace(0, len(out_vals) - 1, 40, dtype=int)
            out_vals = [out_vals[i] for i in idx]

        results.append({
            "column": col,
            "count": int(len(s)),
            "min": round(float(s.min()), 4),
            "q1": round(q1, 4),
            "median": round(median, 4),
            "q3": round(q3, 4),
            "max": round(float(s.max()), 4),
            "iqr": round(iqr, 4),
            "lower_bound": round(lower_bound, 4),
            "upper_bound": round(upper_bound, 4),
            "whisker_low": round(whisker_low, 4),
            "whisker_high": round(whisker_high, 4),
            "outlier_count": int(len(outliers)),
            "outlier_pct": round(100.0 * len(outliers) / max(len(s), 1), 2),
            "outlier_values": [round(float(v), 4) for v in out_vals],
        })
    return results


def get_boxplots(state: SessionState, source: str = "current") -> dict[str, Any]:
    if source == "train" and state.X_train is not None:
        return {"source": "train", "boxplots": compute_boxplots_for_df(state.X_train)}
    if source == "compare_outliers" and state.X_train is not None:
        before = (
            compute_boxplots_for_df(state.X_train_pre_outliers)
            if state.X_train_pre_outliers is not None
            else []
        )
        after = compute_boxplots_for_df(state.X_train)
        return {"source": "compare_outliers", "before": before, "after": after}
    df = _active_df(state)
    return {"source": "current", "boxplots": compute_boxplots_for_df(df)}
