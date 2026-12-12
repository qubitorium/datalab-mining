"""TP1 Data Preprocessing engine with strict Anti-Data-Leakage guarantees."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, MinMaxScaler, OneHotEncoder, OrdinalEncoder, StandardScaler

from .eda import compute_boxplots_for_df
from .state import SessionState


def _require_df(state: SessionState) -> pd.DataFrame:
    if state.df is None:
        raise ValueError("Aucun jeu de données chargé.")
    return state.df


def _require_pre_split(state: SessionState) -> pd.DataFrame:
    df = _require_df(state)
    if state.split_locked:
        raise ValueError(
            "La séparation Train/Test est déjà verrouillée. Pour modifier la structure globale "
            "(types, colonnes, doublons), cliquez d'abord sur « Annuler / Réinitialiser »."
        )
    return df


def _require_post_split(state: SessionState) -> None:
    if not state.split_locked or state.X_train is None or state.X_test is None:
        raise ValueError(
            "Bouclier Anti-Data-Leakage : vous devez d'abord effectuer la séparation Train / Test "
            "avant d'imputer, traiter les outliers, encoder ou normaliser."
        )


def _invalidate_models(state: SessionState) -> None:
    state.trained_models.clear()
    state.last_sweeps.clear()


def _split_num_cat(df: pd.DataFrame) -> tuple[list[str], list[str]]:
    num_cols = [
        c for c in df.columns
        if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])
    ]
    cat_cols = [c for c in df.columns if c not in num_cols]
    return num_cols, cat_cols


# ==============================================================================
# PHASE A — PRE-SPLIT STRUCTURAL CLEANING (No statistics learned across rows)
# ==============================================================================


def apply_rename_columns(state: SessionState, mapping: dict[str, str]) -> dict[str, Any]:
    """Rename columns in pre-split dataframe (ideal for headerless .data/.txt datasets)."""
    df = _require_pre_split(state)
    if not mapping or not isinstance(mapping, dict):
        raise ValueError("Aucun renommage spécifié.")

    clean_map: dict[str, str] = {}
    for old_name, new_name in mapping.items():
        if old_name in df.columns:
            cleaned = str(new_name).strip()
            if not cleaned:
                raise ValueError(f"Le nouveau nom de la colonne '{old_name}' ne peut pas être vide.")
            if cleaned != old_name:
                clean_map[old_name] = cleaned

    if not clean_map:
        return {"message": "Aucun nom de colonne modifié.", "renamed": {}}

    # Check resulting uniqueness
    resulting = [clean_map.get(c, c) for c in df.columns]
    if len(set(resulting)) != len(resulting):
        raise ValueError("Les nouveaux noms de colonnes doivent être tous distincts.")

    shape_before = df.shape
    new_df = df.rename(columns=clean_map)
    state.push_undo(
        "pre_split",
        "rename_columns",
        f"Renommage de {len(clean_map)} colonne(s)",
        shape_before,
        new_df.shape,
    )
    state.df = new_df
    _invalidate_models(state)
    return {
        "message": f"{len(clean_map)} colonne(s) renommée(s) avec succès.",
        "renamed": clean_map,
    }


def apply_type_conversion(
    state: SessionState,
    column: str | None = None,
    target_type: str = "auto",
    strip_quotes: bool = True,
    decimal_comma: bool = True,
) -> dict[str, Any]:
    """Convert column types or optimize memory allocation across numeric columns."""
    df = _require_pre_split(state)
    shape_before = df.shape
    mem_before = float(df.memory_usage(deep=True).sum() / 1024.0)

    if target_type == "downcast_all":
        state.push_undo("pre_split", "downcast_all", "Optimisation mémoire des types numériques", shape_before, shape_before)
        new_df = df.copy()
        converted: list[str] = []
        for col in new_df.columns:
            if pd.api.types.is_float_dtype(new_df[col]):
                s = new_df[col].dropna()
                if len(s) > 0 and (s % 1 == 0).all() and new_df[col].isna().sum() == 0:
                    new_df[col] = pd.to_numeric(new_df[col], downcast="integer")
                    converted.append(f"{col}->int")
                else:
                    new_df[col] = pd.to_numeric(new_df[col], downcast="float")
                    converted.append(f"{col}->float32")
            elif pd.api.types.is_integer_dtype(new_df[col]):
                new_df[col] = pd.to_numeric(new_df[col], downcast="integer")
                converted.append(f"{col}->int_compact")
        state.df = new_df
        state.pre_split_ops.append({"op": "downcast_all"})
        _invalidate_models(state)
        mem_after = float(new_df.memory_usage(deep=True).sum() / 1024.0)
        return {
            "message": f"Types optimisés ({len(converted)} colonne(s)). Mémoire : {mem_before:.1f} Ko -> {mem_after:.1f} Ko.",
            "memory_before_kb": round(mem_before, 2),
            "memory_after_kb": round(mem_after, 2),
        }

    if not column or column not in df.columns:
        raise ValueError(f"Colonne '{column}' introuvable.")

    new_df = df.copy()
    s = new_df[column]

    if target_type in ("int", "float", "numeric"):
        if not pd.api.types.is_numeric_dtype(s):
            s_clean = s.astype(str).where(s.notna(), other=np.nan)
            if strip_quotes:
                s_clean = s_clean.str.replace('"', "", regex=False).str.replace("'", "", regex=False).str.strip()
            if decimal_comma:
                s_clean = s_clean.str.replace(" ", "", regex=False).str.replace(",", ".", regex=False)
            parsed = pd.to_numeric(s_clean, errors="coerce")
        else:
            parsed = s

        if parsed.isna().sum() > s.isna().sum():
            newly_nan = int(parsed.isna().sum() - s.isna().sum())
            # Allow conversion but warn clearly
            warn = f"{newly_nan} valeur(s) non convertible(s) ont été transformées en NaN."
        else:
            warn = None

        if target_type == "int":
            if parsed.isna().any():
                # Use pandas nullable Int64 if NaNs exist so we don't crash!
                new_df[column] = parsed.round(0).astype("Int64")
            else:
                new_df[column] = parsed.round(0).astype(int)
        else:
            new_df[column] = parsed.astype(float)
    elif target_type in ("str", "category"):
        new_df[column] = s.map(lambda v: np.nan if pd.isna(v) else str(v).strip())
    else:
        raise ValueError(f"Type cible invalide : '{target_type}'.")

    state.push_undo(
        "pre_split",
        "type_conversion",
        f"Conversion de '{column}' vers {target_type}",
        shape_before,
        new_df.shape,
    )
    state.df = new_df
    state.pre_split_ops.append({
        "op": "type_conversion",
        "column": column,
        "target_type": target_type,
        "strip_quotes": strip_quotes,
        "decimal_comma": decimal_comma,
    })
    _invalidate_models(state)
    mem_after = float(new_df.memory_usage(deep=True).sum() / 1024.0)
    return {
        "message": f"Colonne '{column}' convertie en {str(new_df[column].dtype)}.",
        "warning": warn if target_type in ("int", "float", "numeric") else None,
        "memory_before_kb": round(mem_before, 2),
        "memory_after_kb": round(mem_after, 2),
    }


def apply_drop_columns(
    state: SessionState,
    columns: list[str] | None = None,
    mode: str = "manual",
    threshold: float = 0.90,
) -> dict[str, Any]:
    """Drop manually selected or automatically detected non-significant columns."""
    df = _require_pre_split(state)
    shape_before = df.shape
    to_drop: list[str] = []

    if mode == "manual":
        if not columns:
            raise ValueError("Sélectionnez au moins une colonne à supprimer.")
        to_drop = [c for c in columns if c in df.columns]
    elif mode == "quasi_empty":
        pct = threshold if threshold <= 1.0 else threshold / 100.0
        to_drop = [c for c in df.columns if float(df[c].isna().mean()) >= pct]
    elif mode == "quasi_constant":
        pct = threshold if threshold <= 1.0 else threshold / 100.0
        for c in df.columns:
            nn = df[c].dropna()
            if len(nn) == 0 or nn.nunique() <= 1 or float(nn.value_counts().iloc[0] / len(nn)) >= pct:
                to_drop.append(c)
    elif mode == "high_corr":
        num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])]
        if len(num_cols) >= 2:
            corr = df[num_cols].corr().abs()
            upper = corr.where(np.triu(np.ones(corr.shape), k=1).astype(bool))
            to_drop = [col for col in upper.columns if any(upper[col] >= threshold)]
    else:
        raise ValueError(f"Mode de suppression inconnu : '{mode}'.")

    if not to_drop:
        return {"message": "Aucune colonne ne correspond à ce critère de suppression.", "dropped": []}
    if len(df.columns) - len(to_drop) < 2:
        raise ValueError("Impossible de supprimer autant de colonnes : il faut conserver au moins 2 colonnes (attribut + cible).")

    new_df = df.drop(columns=to_drop)
    state.push_undo(
        "pre_split",
        "drop_columns",
        f"Suppression de {len(to_drop)} colonne(s) : {', '.join(to_drop)}",
        shape_before,
        new_df.shape,
    )
    state.df = new_df
    state.pre_split_ops.append({"op": "drop_columns", "columns": to_drop})
    _invalidate_models(state)
    return {
        "message": f"{len(to_drop)} colonne(s) supprimée(s) : {', '.join(to_drop)}.",
        "dropped": to_drop,
        "shape": list(new_df.shape),
    }


def apply_drop_duplicates(state: SessionState) -> dict[str, Any]:
    """Remove exact duplicate rows."""
    df = _require_pre_split(state)
    shape_before = df.shape
    dup_count = int(df.duplicated().sum())
    if dup_count == 0:
        return {"message": "Aucun doublon détecté dans le jeu actuel.", "removed": 0}

    new_df = df.drop_duplicates().reset_index(drop=True)
    state.push_undo(
        "pre_split",
        "drop_duplicates",
        f"Suppression de {dup_count} doublon(s) exact(s)",
        shape_before,
        new_df.shape,
    )
    state.df = new_df
    _invalidate_models(state)
    return {
        "message": f"{dup_count} ligne(s) dupliquée(s) supprimée(s). Lignes restantes : {len(new_df)}.",
        "removed": dup_count,
        "shape": list(new_df.shape),
    }


def apply_standardize_categorical(
    state: SessionState,
    columns: list[str] | None = None,
    strip: bool = True,
    lower: bool = True,
    replacements: dict[str, dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Standardize categorical strings (strip/lower) and apply manual typo merges."""
    df = _require_pre_split(state)
    shape_before = df.shape
    _, cat_cols = _split_num_cat(df)
    target_cols = [c for c in (columns or cat_cols) if c in cat_cols]

    if not target_cols and not replacements:
        return {"message": "Aucune colonne catégorielle à standardiser.", "columns": []}

    new_df = df.copy()
    for c in target_cols:
        def _std(v: Any) -> Any:
            if pd.isna(v):
                return np.nan
            s = str(v)
            if strip:
                s = s.strip()
            if lower:
                s = s.lower()
            return s

        new_df[c] = new_df[c].map(_std)

    if replacements:
        for col, mapping in replacements.items():
            if col in new_df.columns and isinstance(mapping, dict):
                new_df[col] = new_df[col].replace(mapping)

    state.push_undo(
        "pre_split",
        "standardize_categorical",
        f"Standardisation catégorielle ({len(target_cols)} colonne(s))",
        shape_before,
        new_df.shape,
    )
    state.df = new_df
    state.pre_split_ops.append({
        "op": "standardize_categorical",
        "columns": target_cols,
        "strip": strip,
        "lower": lower,
        "replacements": replacements or {},
    })
    _invalidate_models(state)
    return {
        "message": f"Standardisation appliquée sur {len(target_cols)} colonne(s) catégorielle(s).",
        "columns": target_cols,
    }


# ==============================================================================
# PHASE B — TRAIN / TEST SPLIT (Anti-Data-Leakage Boundary)
# ==============================================================================


def apply_split(
    state: SessionState,
    target_col: str,
    test_size: float = 0.20,
    stratify: bool = True,
    random_state: int = 42,
) -> dict[str, Any]:
    """Lock target and split dataset into Train and Test before any learned preprocessing."""
    df = _require_pre_split(state)
    if target_col not in df.columns:
        raise ValueError(f"Colonne cible '{target_col}' introuvable.")
    if test_size < 0.05 or test_size > 0.50:
        raise ValueError("La proportion de test doit être comprise entre 5% et 50% (recommandé : 20% à 30%).")

    shape_before = df.shape
    warnings: list[str] = []

    # Drop rows with missing target
    missing_y = int(df[target_col].isna().sum())
    work_df = df.dropna(subset=[target_col]).copy()
    if missing_y > 0:
        warnings.append(f"{missing_y} ligne(s) sans valeur cible '{target_col}' supprimée(s) avant séparation.")

    if len(work_df) < 10:
        raise ValueError("Trop peu de lignes exploitables après suppression des valeurs cibles manquantes.")

    # Normalize target string spacing if categorical
    y_raw = work_df[target_col]
    if not pd.api.types.is_numeric_dtype(y_raw):
        y_raw = y_raw.astype(str).str.strip()

    n_classes = int(y_raw.nunique())
    if n_classes < 2:
        raise ValueError(f"La variable cible '{target_col}' doit contenir au moins 2 classes distinctes (trouvé : {n_classes}).")
    if n_classes > 25:
        raise ValueError(
            f"La variable '{target_col}' possède {n_classes} valeurs distinctes. "
            "Il semble s'agir d'une variable continue (régression) et non d'une classe pour la classification."
        )

    target_encoder = LabelEncoder()
    y_encoded = pd.Series(target_encoder.fit_transform(y_raw), index=work_df.index, name=target_col)
    X = work_df.drop(columns=[target_col])

    # Guard against rare classes or tiny test splits breaking stratify=y
    class_counts = y_encoded.value_counts()
    use_stratify = stratify
    n_test_est = int(round(len(work_df) * test_size))
    n_train_est = len(work_df) - n_test_est
    if use_stratify and (int(class_counts.min()) < 2 or n_test_est < n_classes or n_train_est < n_classes):
        use_stratify = False
        warnings.append(
            "Stratification désactivée automatiquement : taille d'échantillon ou effectif de classe insuffisant."
        )

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y_encoded,
        test_size=test_size,
        random_state=random_state,
        stratify=y_encoded if use_stratify else None,
    )

    # Capture original human-readable feature schema BEFORE any encoding or scaling
    schema: list[dict[str, Any]] = []
    for col in X_train.columns:
        s = X_train[col]
        is_num = bool(pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s))
        if is_num:
            nn = s.dropna().astype(float)
            is_int_like = bool(len(nn) > 0 and (nn % 1 == 0).all())
            schema.append({
                "name": col,
                "kind": "numeric",
                "is_int": is_int_like,
                "min": round(float(nn.min()), 4) if len(nn) else 0.0,
                "max": round(float(nn.max()), 4) if len(nn) else 100.0,
                "median": round(float(nn.median()), 4) if len(nn) else 0.0,
            })
        else:
            cats = sorted(s.dropna().astype(str).unique().tolist())
            mode_val = str(s.dropna().astype(str).mode().iloc[0]) if len(s.dropna()) else (cats[0] if cats else "")
            schema.append({
                "name": col,
                "kind": "categorical",
                "options": cats,
                "default": mode_val,
            })

    state.push_undo(
        "split",
        "train_test_split",
        f"Séparation Train {int(round((1 - test_size) * 100))}% / Test {int(round(test_size * 100))}% (cible : {target_col})",
        shape_before,
        (len(X_train), X_train.shape[1]),
    )
    state.split_locked = True
    state.target_col = target_col
    state.test_size = test_size
    state.stratify = use_stratify
    state.random_state = random_state
    state.X_train = X_train.copy()
    state.X_test = X_test.copy()
    state.y_train = y_train.copy()
    state.y_test = y_test.copy()
    state.X_train_pre_outliers = None
    state.original_feature_schema = schema
    state.pipeline = {
        "imputers": {},
        "missing_applied": False,
        "iqr_bounds": {},
        "outliers_applied": False,
        "encoded_cols": [],
        "numeric_non_encoded_cols": [c for c in X_train.columns if pd.api.types.is_numeric_dtype(X_train[c]) and not pd.api.types.is_bool_dtype(X_train[c])],
        "encoders": {},
        "encoding_applied": False,
        "scaler": None,
        "normalization_applied": False,
        "normalization_proof": [],
        "target_encoder": target_encoder,
        "final_feature_columns": list(X_train.columns),
    }
    _invalidate_models(state)

    class_dist = {
        str(target_encoder.inverse_transform([int(k)])[0]): {
            "train": int((y_train == k).sum()),
            "test": int((y_test == k).sum()),
        }
        for k in sorted(y_encoded.unique())
    }

    return {
        "message": f"Séparation verrouillée : {len(X_train)} lignes Train / {len(X_test)} lignes Test.",
        "train_shape": list(X_train.shape),
        "test_shape": list(X_test.shape),
        "classes": [str(c) for c in target_encoder.classes_],
        "class_distribution": class_dist,
        "warnings": warnings,
    }


# ==============================================================================
# PHASE C — POST-SPLIT TRANSFORMS (Strictly FIT on X_train ONLY)
# ==============================================================================


def apply_missing_values(
    state: SessionState,
    num_strategy: str = "median",
    cat_strategy: str = "mode",
) -> dict[str, Any]:
    """Impute or drop missing values using parameters learned exclusively on X_train."""
    _require_post_split(state)
    X_tr = state.X_train.copy()
    X_te = state.X_test.copy()
    y_tr = state.y_train.copy()
    y_te = state.y_test.copy()
    shape_before = X_tr.shape

    num_cols, cat_cols = _split_num_cat(X_tr)
    imputers: dict[str, Any] = {}
    warnings: list[str] = []

    if num_strategy == "drop" or cat_strategy == "drop":
        cols_to_drop_rows = []
        if num_strategy == "drop":
            cols_to_drop_rows.extend(num_cols)
        if cat_strategy == "drop":
            cols_to_drop_rows.extend(cat_cols)
        if cols_to_drop_rows:
            keep_tr = ~X_tr[cols_to_drop_rows].isna().any(axis=1)
            keep_te = ~X_te[cols_to_drop_rows].isna().any(axis=1)
            removed_tr = int((~keep_tr).sum())
            removed_te = int((~keep_te).sum())
            X_tr = X_tr.loc[keep_tr]
            y_tr = y_tr.loc[keep_tr]
            X_te = X_te.loc[keep_te]
            y_te = y_te.loc[keep_te]
            if removed_tr + removed_te > 0:
                warnings.append(
                    f"Suppression de lignes : {removed_tr} ligne(s) Train et {removed_te} ligne(s) Test retirées."
                )

    for c in num_cols:
        if num_strategy == "drop":
            continue
        col_s = X_tr[c].astype(float)
        if col_s.dropna().empty:
            fill_val = 0.0
            warnings.append(f"'{c}' est entièrement vide dans Train : imputé à 0.")
        elif num_strategy == "mean":
            fill_val = float(col_s.mean())
        else:
            fill_val = float(col_s.median())
        imputers[c] = {"kind": "numeric", "strategy": num_strategy, "value": fill_val}
        # Convert nullable Int64 cleanly if filling floats
        if str(X_tr[c].dtype) == "Int64":
            X_tr[c] = X_tr[c].astype(float)
            X_te[c] = X_te[c].astype(float)
        X_tr[c] = X_tr[c].fillna(fill_val)
        X_te[c] = X_te[c].fillna(fill_val)

    for c in cat_cols:
        if cat_strategy == "drop":
            continue
        mode_series = X_tr[c].dropna().mode()
        fill_val = str(mode_series.iloc[0]) if len(mode_series) > 0 else "inconnu"
        imputers[c] = {"kind": "categorical", "strategy": "mode", "value": fill_val}
        X_tr[c] = X_tr[c].fillna(fill_val)
        X_te[c] = X_te[c].fillna(fill_val)

    state.push_undo(
        "post_split",
        "missing_values",
        f"Valeurs manquantes (Num: {num_strategy}, Cat: {cat_strategy}) calculées sur Train",
        shape_before,
        X_tr.shape,
    )
    state.X_train = X_tr
    state.X_test = X_te
    state.y_train = y_tr
    state.y_test = y_te
    state.pipeline["imputers"] = imputers
    state.pipeline["missing_applied"] = True
    _invalidate_models(state)

    return {
        "message": f"Valeurs manquantes traitées. NaN restants — Train : {int(X_tr.isna().sum().sum())}, Test : {int(X_te.isna().sum().sum())}.",
        "imputers": imputers,
        "train_nan_after": int(X_tr.isna().sum().sum()),
        "test_nan_after": int(X_te.isna().sum().sum()),
        "warnings": warnings,
    }


def apply_outliers(
    state: SessionState,
    columns: list[str] | None = None,
    method: str = "iqr_clip",
) -> dict[str, Any]:
    """Handle numeric outliers BEFORE normalization using IQR bounds learned strictly on X_train."""
    _require_post_split(state)
    if state.pipeline.get("normalization_applied"):
        raise ValueError(
            "Les outliers doivent impérativement être traités AVANT la normalisation. "
            "Annulez la normalisation ou réinitialisez si vous souhaitez modifier les outliers."
        )

    X_tr = state.X_train.copy()
    X_te = state.X_test.copy()
    y_tr = state.y_train.copy()
    shape_before = X_tr.shape

    eligible = [c for c in state.pipeline.get("numeric_non_encoded_cols", []) if c in X_tr.columns]
    if not eligible:
        eligible, _ = _split_num_cat(X_tr)
    target_cols = [c for c in (columns or eligible) if c in eligible]

    if not target_cols and method != "keep":
        raise ValueError("Aucune colonne numérique sélectionnée pour le traitement des outliers.")

    state.X_train_pre_outliers = X_tr.copy()
    before_boxes = compute_boxplots_for_df(X_tr, target_cols)

    bounds_dict: dict[str, Any] = {}
    warnings: list[str] = []

    if method == "keep":
        msg = "Valeurs extrêmes conservées (aucune modification appliquée)."
    elif method == "iqr_clip":
        for c in target_cols:
            s = X_tr[c].dropna().astype(float)
            if len(s) == 0:
                continue
            q1, q3 = float(s.quantile(0.25)), float(s.quantile(0.75))
            iqr = q3 - q1
            lower = q1 - 1.5 * iqr
            upper = q3 + 1.5 * iqr
            bounds_dict[c] = {
                "q1": round(q1, 4),
                "q3": round(q3, 4),
                "iqr": round(iqr, 4),
                "lower": round(lower, 4),
                "upper": round(upper, 4),
                "action": "iqr_clip",
            }
            X_tr[c] = X_tr[c].astype(float).clip(lower=lower, upper=upper)
            X_te[c] = X_te[c].astype(float).clip(lower=lower, upper=upper)
        msg = f"Plafonnement IQR (fit sur Train) appliqué sur {len(bounds_dict)} colonne(s)."
    elif method == "drop":
        mask = pd.Series(True, index=X_tr.index)
        for c in target_cols:
            s = X_tr[c].dropna().astype(float)
            if len(s) == 0:
                continue
            q1, q3 = float(s.quantile(0.25)), float(s.quantile(0.75))
            iqr = q3 - q1
            lower = q1 - 1.5 * iqr
            upper = q3 + 1.5 * iqr
            bounds_dict[c] = {"q1": round(q1, 4), "q3": round(q3, 4), "iqr": round(iqr, 4), "lower": round(lower, 4), "upper": round(upper, 4), "action": "drop"}
            col_ok = X_tr[c].isna() | ((X_tr[c].astype(float) >= lower) & (X_tr[c].astype(float) <= upper))
            mask &= col_ok
        removed = int((~mask).sum())
        if removed >= len(X_tr) - 5:
            raise ValueError("Supprimer tous ces outliers viderait le jeu d'entraînement. Préférez le plafonnement IQR (clipping).")
        X_tr = X_tr.loc[mask]
        y_tr = y_tr.loc[mask]
        if removed > 0:
            warnings.append(f"{removed} ligne(s) supprimée(s) du Train (perte de données : {100.0 * removed / max(shape_before[0], 1):.1f}%).")
        msg = f"Suppression des outliers sur Train : {removed} ligne(s) retirée(s)."
    else:
        raise ValueError(f"Méthode outliers inconnue : '{method}'.")

    state.push_undo(
        "post_split",
        "outliers",
        msg,
        shape_before,
        X_tr.shape,
    )
    state.X_train = X_tr
    state.X_test = X_te
    state.y_train = y_tr
    state.pipeline["iqr_bounds"] = bounds_dict
    state.pipeline["outliers_applied"] = True
    _invalidate_models(state)

    after_boxes = compute_boxplots_for_df(X_tr, target_cols)
    return {
        "message": msg,
        "bounds": bounds_dict,
        "before_boxplots": before_boxes,
        "after_boxplots": after_boxes,
        "warnings": warnings,
    }


def apply_encoding(
    state: SessionState,
    strategy_by_col: dict[str, str] | None = None,
    default_strategy: str = "auto",
) -> dict[str, Any]:
    """Encode categorical attributes (fit on X_train ONLY) and track encoded columns so scaling skips them."""
    _require_post_split(state)
    X_tr = state.X_train.copy()
    X_te = state.X_test.copy()
    shape_before = X_tr.shape

    if X_tr.isna().sum().sum() > 0 or X_te.isna().sum().sum() > 0:
        raise ValueError(
            "Traitez d'abord les valeurs manquantes avant d'encoder les attributs catégoriels."
        )

    _, cat_cols = _split_num_cat(X_tr)
    if not cat_cols:
        return {"message": "Aucun attribut catégoriel restant à encoder.", "encoded_cols": state.pipeline["encoded_cols"]}

    strategy_by_col = strategy_by_col or {}
    encoders: dict[str, Any] = dict(state.pipeline.get("encoders", {}))
    encoded_cols: list[str] = list(state.pipeline.get("encoded_cols", []))
    warnings: list[str] = []

    for col in cat_cols:
        strat = strategy_by_col.get(col, default_strategy)
        tr_vals = X_tr[col].astype(str).str.strip()
        te_vals = X_te[col].astype(str).str.strip()
        uniq_lower = set(tr_vals.str.lower().unique())

        if strat == "auto":
            if uniq_lower <= {"yes", "no"} or uniq_lower <= {"oui", "non"} or uniq_lower <= {"true", "false"} or uniq_lower <= {"y", "n"}:
                strat = "binary_yes_no"
            elif len(uniq_lower) == 2:
                strat = "label"
            else:
                strat = "onehot"

        if strat == "binary_yes_no":
            pos_tokens = {"yes", "oui", "true", "y", "1"}
            X_tr[col] = tr_vals.str.lower().isin(pos_tokens).astype(int)
            X_te[col] = te_vals.str.lower().isin(pos_tokens).astype(int)
            encoders[col] = {"method": "binary_yes_no", "positive_tokens": sorted(pos_tokens)}
            if col not in encoded_cols:
                encoded_cols.append(col)
        elif strat == "label":
            oe = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1, dtype=int)
            X_tr[col] = oe.fit_transform(tr_vals.to_frame()).ravel().astype(int)
            X_te[col] = oe.transform(te_vals.to_frame()).ravel().astype(int)
            encoders[col] = {"method": "label", "encoder": oe, "categories": [str(x) for x in oe.categories_[0]]}
            if col not in encoded_cols:
                encoded_cols.append(col)
        elif strat == "onehot":
            ohe = OneHotEncoder(sparse_output=False, handle_unknown="ignore", dtype=int)
            tr_arr = ohe.fit_transform(tr_vals.to_frame())
            te_arr = ohe.transform(te_vals.to_frame())
            new_names = [f"{col}_{cat}" for cat in ohe.categories_[0]]

            insert_idx = list(X_tr.columns).index(col)
            X_tr = X_tr.drop(columns=[col])
            X_te = X_te.drop(columns=[col])
            for offset, cname in enumerate(new_names):
                X_tr.insert(insert_idx + offset, cname, tr_arr[:, offset].astype(int))
                X_te.insert(insert_idx + offset, cname, te_arr[:, offset].astype(int))
                if cname not in encoded_cols:
                    encoded_cols.append(cname)

            encoders[col] = {"method": "onehot", "encoder": ohe, "output_columns": new_names}
        else:
            raise ValueError(f"Stratégie d'encodage inconnue pour '{col}' : '{strat}'.")

    # Recompute numeric_non_encoded_cols strictly excluding encoded_cols
    num_all, _ = _split_num_cat(X_tr)
    numeric_non_encoded = [c for c in num_all if c not in encoded_cols]

    state.push_undo(
        "post_split",
        "encoding",
        f"Encodage de {len(cat_cols)} attribut(s) catégoriel(s) (fit sur Train)",
        shape_before,
        X_tr.shape,
    )
    state.X_train = X_tr
    state.X_test = X_te
    state.pipeline["encoders"] = encoders
    state.pipeline["encoded_cols"] = encoded_cols
    state.pipeline["numeric_non_encoded_cols"] = numeric_non_encoded
    state.pipeline["encoding_applied"] = True
    state.pipeline["final_feature_columns"] = list(X_tr.columns)
    _invalidate_models(state)

    return {
        "message": f"{len(cat_cols)} colonne(s) encodée(s). Colonnes résultantes : {X_tr.shape[1]}.",
        "encoded_cols": encoded_cols,
        "numeric_non_encoded_cols": numeric_non_encoded,
        "final_columns": list(X_tr.columns),
        "warnings": warnings,
    }


def apply_normalization(
    state: SessionState,
    method: str = "zscore",
    columns: list[str] | None = None,
    include_encoded: bool = False,
) -> dict[str, Any]:
    """Scale ONLY non-encoded numeric columns (by default), fit strictly on X_train."""
    _require_post_split(state)
    if state.pipeline.get("normalization_applied"):
        raise ValueError(
            "La normalisation a déjà été appliquée sur ce pipeline. "
            "Cliquez sur « Annuler » pour changer de méthode (Z-Score / Min-Max) sans double mise à l'échelle."
        )
    X_tr = state.X_train.copy()
    X_te = state.X_test.copy()
    shape_before = X_tr.shape

    if X_tr.isna().sum().sum() > 0 or X_te.isna().sum().sum() > 0:
        raise ValueError("Traitez d'abord les valeurs manquantes avant la normalisation.")

    num_all, cat_cols = _split_num_cat(X_tr)
    if cat_cols:
        raise ValueError(
            f"Colonnes catégorielles non encodées restantes ({', '.join(cat_cols)}). "
            "Encodez-les d'abord avant de normaliser."
        )

    encoded_set = set(state.pipeline.get("encoded_cols", []))
    default_cols = num_all if include_encoded else [c for c in num_all if c not in encoded_set]
    target_cols = [c for c in (columns or default_cols) if c in num_all]

    if not target_cols:
        raise ValueError(
            "Aucune colonne numérique non encodée disponible pour la normalisation "
            "(ex : un dataset purement catégoriel comme vote.arff ne nécessite pas de normalisation)."
        )

    warnings: list[str] = []
    if method == "minmax":
        # Warn if unclipped outliers remain (tp mod sim.pdf rule!)
        boxes = compute_boxplots_for_df(X_tr, target_cols)
        outlier_cols = [b["column"] for b in boxes if b["outlier_count"] > 0]
        if outlier_cols:
            warnings.append(
                f"Attention : Min-Max est sensible aux outliers détectés dans {', '.join(outlier_cols)}. "
                "Envisagez Z-Score ou le plafonnement IQR préalable."
            )
        scaler = MinMaxScaler()
    elif method == "zscore":
        scaler = StandardScaler()
    else:
        raise ValueError(f"Méthode de normalisation inconnue : '{method}'.")

    scaler.fit(X_tr[target_cols])
    X_tr[target_cols] = scaler.transform(X_tr[target_cols])
    X_te[target_cols] = scaler.transform(X_te[target_cols])

    proof: list[dict[str, Any]] = []
    for c in target_cols:
        proof.append({
            "column": c,
            "train_mean": round(float(X_tr[c].mean()), 4),
            "train_std": round(float(X_tr[c].std(ddof=0)), 4),
            "test_mean": round(float(X_te[c].mean()), 4),
            "test_std": round(float(X_te[c].std(ddof=0)), 4),
            "train_min": round(float(X_tr[c].min()), 4),
            "train_max": round(float(X_tr[c].max()), 4),
            "test_min": round(float(X_te[c].min()), 4),
            "test_max": round(float(X_te[c].max()), 4),
        })

    state.push_undo(
        "post_split",
        "normalization",
        f"Normalisation {method.upper()} (fit sur Train) sur {len(target_cols)} colonne(s) numérique(s)",
        shape_before,
        X_tr.shape,
    )
    state.X_train = X_tr
    state.X_test = X_te
    state.pipeline["scaler"] = {"method": method, "fitted": scaler, "columns": target_cols}
    state.pipeline["normalization_applied"] = True
    state.pipeline["normalization_proof"] = proof
    state.pipeline["final_feature_columns"] = list(X_tr.columns)
    _invalidate_models(state)

    return {
        "message": f"Normalisation {method.upper()} appliquée sur {len(target_cols)} attribut(s) numérique(s) (hors encodages).",
        "scaled_columns": target_cols,
        "skipped_encoded": sorted(encoded_set),
        "proof": proof,
        "warnings": warnings,
    }


def export_cleaned_csv(state: SessionState) -> tuple[str, str]:
    """Export the cleaned dataset (recombined Train+Test with decoded target if split, or current df)."""
    df = _require_df(state)
    base_name = (state.dataset_name or "dataset").rsplit(".", 1)[0]
    if state.split_locked and state.X_train is not None and state.X_test is not None:
        te: LabelEncoder = state.pipeline["target_encoder"]
        y_tr_lbl = pd.Series(te.inverse_transform(state.y_train), index=state.X_train.index, name=state.target_col)
        y_te_lbl = pd.Series(te.inverse_transform(state.y_test), index=state.X_test.index, name=state.target_col)
        clean_df = pd.concat(
            [pd.concat([state.X_train, y_tr_lbl], axis=1), pd.concat([state.X_test, y_te_lbl], axis=1)]
        ).sort_index()
        return f"{base_name}_clean.csv", clean_df.to_csv(index=False)
    return f"{base_name}_clean.csv", df.to_csv(index=False)


def transform_single_row(state: SessionState, raw_inputs: dict[str, Any]) -> tuple[pd.DataFrame, list[str]]:
    """Replay the exact Train-fitted preprocessing pipeline on a single raw user observation."""
    _require_post_split(state)
    warnings: list[str] = []
    row_dict: dict[str, Any] = {}

    # 1. Build initial raw feature row from original_feature_schema
    for feat in state.original_feature_schema:
        col = feat["name"]
        val = raw_inputs.get(col)
        if val is None or (isinstance(val, str) and val.strip() == ""):
            if col in state.pipeline.get("imputers", {}):
                val = state.pipeline["imputers"][col]["value"]
                warnings.append(f"'{col}' vide : remplacé par la valeur apprise sur Train ({val}).")
            elif feat["kind"] == "numeric":
                val = feat["median"]
            else:
                val = feat["default"]

        if feat["kind"] == "numeric":
            if isinstance(val, str):
                val = val.replace('"', "").replace("'", "").replace(",", ".").strip()
            try:
                row_dict[col] = float(val)
            except (ValueError, TypeError) as exc:
                raise ValueError(f"Valeur numérique invalide pour '{col}' : '{val}'.") from exc
        else:
            s_val = str(val).strip()
            for op in state.pre_split_ops:
                if op.get("op") == "standardize_categorical":
                    if not op.get("columns") or col in op.get("columns", []):
                        if op.get("strip"):
                            s_val = s_val.strip()
                        if op.get("lower"):
                            s_val = s_val.lower()
                    reps = (op.get("replacements") or {}).get(col)
                    if isinstance(reps, dict) and s_val in reps:
                        s_val = str(reps[s_val])
            row_dict[col] = s_val

    df_row = pd.DataFrame([row_dict])

    # 2. Apply IQR bounds clipping learned on Train
    for col, b in state.pipeline.get("iqr_bounds", {}).items():
        if col in df_row.columns and b.get("action") == "iqr_clip":
            orig = float(df_row.loc[0, col])
            clipped = float(np.clip(orig, b["lower"], b["upper"]))
            if clipped != orig:
                warnings.append(f"'{col}' ({orig}) plafonné aux bornes IQR apprises ({clipped:.2f}).")
            df_row[col] = clipped

    # 3. Apply encoders learned on Train
    for col, spec in state.pipeline.get("encoders", {}).items():
        if col not in df_row.columns:
            continue
        method = spec["method"]
        val_str = str(df_row.loc[0, col]).strip()
        if method == "binary_yes_no":
            df_row[col] = int(val_str.lower() in set(spec["positive_tokens"]))
        elif method == "label":
            oe: OrdinalEncoder = spec["encoder"]
            encoded = int(oe.transform([[val_str]])[0][0])
            if encoded == -1:
                warnings.append(f"Catégorie inconnue '{val_str}' pour '{col}' (encodée à -1).")
            df_row[col] = encoded
        elif method == "onehot":
            ohe: OneHotEncoder = spec["encoder"]
            arr = ohe.transform([[val_str]])
            insert_idx = list(df_row.columns).index(col)
            df_row = df_row.drop(columns=[col])
            for offset, cname in enumerate(spec["output_columns"]):
                df_row.insert(insert_idx + offset, cname, int(arr[0, offset]))

    # 4. Verify all columns are now numeric
    for col in df_row.columns:
        if not pd.api.types.is_numeric_dtype(df_row[col]):
            raise ValueError(
                f"La colonne '{col}' n'est pas encodée. Appliquez l'encodage catégoriel à l'étape 03."
            )

    # 5. Apply scaler learned on Train
    scaler_spec = state.pipeline.get("scaler")
    if scaler_spec:
        cols_to_scale = [c for c in scaler_spec["columns"] if c in df_row.columns]
        if cols_to_scale:
            df_row[cols_to_scale] = scaler_spec["fitted"].transform(df_row[cols_to_scale])

    # Align exact column order with trained models
    expected_cols = state.pipeline.get("final_feature_columns") or list(state.X_train.columns)
    df_row = df_row.reindex(columns=expected_cols, fill_value=0)
    return df_row, warnings


def get_pipeline_status(state: SessionState) -> dict[str, Any]:
    """Return full live pipeline telemetry for the workbench status bar and Step 03."""
    num_cols, cat_cols = _split_num_cat(state.df) if state.df is not None else ([], [])
    train_nan = int(state.X_train.isna().sum().sum()) if state.X_train is not None else 0
    test_nan = int(state.X_test.isna().sum().sum()) if state.X_test is not None else 0
    post_num, post_cat = _split_num_cat(state.X_train) if state.X_train is not None else ([], [])

    ready_for_models = bool(
        state.split_locked
        and state.X_train is not None
        and train_nan == 0
        and test_nan == 0
        and len(post_cat) == 0
    )

    return {
        "dataset_loaded": state.df is not None,
        "dataset_name": state.dataset_name,
        "dataset_format": state.dataset_format,
        "shape": list(state.df.shape) if state.df is not None else None,
        "split_locked": state.split_locked,
        "target_col": state.target_col,
        "test_size": state.test_size,
        "stratify": state.stratify,
        "random_state": state.random_state,
        "train_shape": list(state.X_train.shape) if state.X_train is not None else None,
        "test_shape": list(state.X_test.shape) if state.X_test is not None else None,
        "pre_split_numeric": num_cols,
        "pre_split_categorical": cat_cols,
        "post_split_numeric": post_num,
        "post_split_categorical": post_cat,
        "train_nan": train_nan,
        "test_nan": test_nan,
        "missing_applied": state.pipeline["missing_applied"],
        "outliers_applied": state.pipeline["outliers_applied"],
        "encoding_applied": state.pipeline["encoding_applied"],
        "normalization_applied": state.pipeline["normalization_applied"],
        "encoded_cols": state.pipeline["encoded_cols"],
        "numeric_non_encoded_cols": state.pipeline["numeric_non_encoded_cols"],
        "normalization_proof": state.pipeline["normalization_proof"],
        "scaler_method": state.pipeline["scaler"]["method"] if state.pipeline["scaler"] else None,
        "iqr_bounds": state.pipeline["iqr_bounds"],
        "imputers": state.pipeline["imputers"],
        "ready_for_models": ready_for_models,
        "can_undo": len(state.undo_stack) > 0,
        "history": state.history,
        "trained_model_keys": list(state.trained_models.keys()),
        "classes": [str(c) for c in state.pipeline["target_encoder"].classes_] if state.pipeline["target_encoder"] else [],
    }


def apply_quick_tp1_macro(
    state: SessionState,
    target_col: str,
    test_size: float = 0.20,
    norm_method: str = "zscore",
    stratify: bool = True,
    random_state: int = 42,
) -> dict[str, Any]:
    """Execute the full anti-data-leakage TP1 preprocessing sequence in one step (fully logged)."""
    from .eda import get_overview

    df = _require_pre_split(state)
    if target_col not in df.columns:
        raise ValueError(f"Variable cible '{target_col}' introuvable.")

    # 1. Auto-convert numeric-in-text traps (excluding target)
    ov = get_overview(state)
    for col_info in ov["columns"]:
        cname = col_info["name"]
        if cname != target_col and col_info["numeric_in_text"]:
            apply_type_conversion(state, column=cname, target_type="float", strip_quotes=True, decimal_comma=True)

    # 2. Drop ID-like / quasi-empty / quasi-constant / collinear columns (never drop target_col)
    ov2 = get_overview(state)
    to_drop: list[str] = []
    for col_info in ov2["columns"]:
        cname = col_info["name"]
        if cname == target_col:
            continue
        if col_info["is_id_like"] or col_info["missing_pct"] >= 50.0 or col_info["top_freq_pct"] >= 95.0:
            to_drop.append(cname)

    # Check high correlation >= 0.95
    cur_df = _require_df(state)
    num_cols = [
        c for c in cur_df.columns
        if c != target_col and c not in to_drop and pd.api.types.is_numeric_dtype(cur_df[c]) and not pd.api.types.is_bool_dtype(cur_df[c])
    ]
    if len(num_cols) >= 2:
        corr = cur_df[num_cols].corr().abs()
        upper = corr.where(np.triu(np.ones(corr.shape), k=1).astype(bool))
        for col in upper.columns:
            if any(upper[col] >= 0.95) and col not in to_drop:
                to_drop.append(col)

    if to_drop and (len(cur_df.columns) - len(to_drop) >= 2):
        apply_drop_columns(state, columns=to_drop, mode="manual")

    # 3. Drop exact duplicates
    apply_drop_duplicates(state)

    # 4. Standardize categorical strings
    apply_standardize_categorical(state, strip=True, lower=True)

    # 5. Lock Train/Test split
    apply_split(state, target_col=target_col, test_size=test_size, stratify=stratify, random_state=random_state)

    # 6. Impute missing values (fit on Train)
    apply_missing_values(state, num_strategy="median", cat_strategy="mode")

    # 7. Clip continuous numeric outliers (nunique > 10 on Train) BEFORE normalization
    cont_cols = [
        c for c in state.pipeline["numeric_non_encoded_cols"]
        if state.X_train[c].nunique() > 10
    ]
    if cont_cols:
        apply_outliers(state, columns=cont_cols, method="iqr_clip")

    # 8. Encode categorical features (fit on Train)
    _, post_cat = _split_num_cat(state.X_train)
    if post_cat:
        apply_encoding(state, default_strategy="auto")

    # 9. Normalize non-encoded numeric columns (fit on Train)
    if state.pipeline["numeric_non_encoded_cols"]:
        apply_normalization(state, method=norm_method)

    return {
        "message": f"Macro TP1 complète exécutée sans fuite de données ({len(state.history)} étapes journalisées).",
        "steps_count": len(state.history),
    }
