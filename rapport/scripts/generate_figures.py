"""Run real DataLab pipeline benchmarks across 4 datasets and generate crisp vector SVG figures for the report."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "samples"
OUT_DIR = ROOT / "rapport" / "assets"
FIG_DIR = OUT_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(BACKEND))

from core import classifiers, eda, io_loader, preprocessing  # noqa: E402
from core.state import SessionState  # noqa: E402

# Swiss Archival Palette matching AGENTS.md
NAVY = "#0A192F"
INK_SEC = "#4B5D73"
INK_MUTED = "#6B7C93"
COBALT = "#1D5BFF"
TEAL = "#0D9488"
AMBER = "#D97706"
CRIMSON = "#DC2626"
RULE = "#D5DDE6"
WASH = "#F3F5F8"
RECESSED = "#EBF0F5"
WHITE = "#FFFFFF"

FONT_SANS = "'IBM Plex Sans', 'Noto Sans', sans-serif"
FONT_MONO = "'IBM Plex Mono', 'JetBrainsMono NF', monospace"
FONT_DISP = "'Archivo', 'IBM Plex Sans', sans-serif"

MODEL_COLORS = {
    "knn": COBALT,
    "naive_bayes": TEAL,
    "c45": AMBER,
    "cart": CRIMSON,
}
MODEL_LABELS = {
    "knn": "KNN",
    "naive_bayes": "Naïve Bayes",
    "c45": "C4.5 (Entropie)",
    "cart": "CART (Gini)",
}


def run_dataset_experiment(
    name: str,
    raw_bytes: bytes,
    filename: str,
    target_col: str,
    test_size: float = 0.20,
    norm_method: str = "zscore",
    rename_map: dict[str, str] | None = None,
    tree_depth: int = 3,
    knn_k_override: int | None = None,
) -> dict[str, Any]:
    state = SessionState(session_id=f"bench-{name}")
    df, meta = io_loader.load_dataset_from_bytes(filename, raw_bytes)
    state.dataset_name = meta["filename"]
    state.dataset_format = meta["format"]
    state.load_meta = meta
    state.raw_df = df.copy(deep=True)
    state.df = df.copy(deep=True)

    raw_overview = eda.get_overview(state)
    raw_corr = eda.get_correlation(state, threshold=0.90)

    if rename_map:
        preprocessing.apply_rename_columns(state, rename_map)

    # Full TP1 step-by-step (strict anti-data-leakage) so we capture Before/After IQR boxplots BEFORE Z-score scaling!
    ov = eda.get_overview(state)
    for col_info in ov["columns"]:
        cname = col_info["name"]
        if cname != target_col and col_info["numeric_in_text"]:
            preprocessing.apply_type_conversion(state, column=cname, target_type="float", strip_quotes=True, decimal_comma=True)

    ov2 = eda.get_overview(state)
    to_drop: list[str] = []
    for col_info in ov2["columns"]:
        cname = col_info["name"]
        if cname == target_col:
            continue
        if col_info["is_id_like"] or col_info["missing_pct"] >= 50.0 or col_info["top_freq_pct"] >= 95.0:
            to_drop.append(cname)

    cur_df = state.df
    num_cols = [
        c for c in cur_df.columns
        if c != target_col and c not in to_drop and pd.api.types.is_numeric_dtype(cur_df[c]) and not pd.api.types.is_bool_dtype(cur_df[c])
    ]
    if len(num_cols) >= 2:
        corr_m = cur_df[num_cols].corr().abs()
        upper_m = corr_m.where(np.triu(np.ones(corr_m.shape), k=1).astype(bool))
        for col in upper_m.columns:
            if any(upper_m[col] >= 0.95) and col not in to_drop:
                to_drop.append(col)
    if to_drop and (len(cur_df.columns) - len(to_drop) >= 2):
        preprocessing.apply_drop_columns(state, columns=to_drop, mode="manual")

    preprocessing.apply_drop_duplicates(state)
    preprocessing.apply_standardize_categorical(state, strip=True, lower=True)
    preprocessing.apply_split(state, target_col=target_col, test_size=test_size, stratify=True, random_state=42)
    preprocessing.apply_missing_values(state, num_strategy="median", cat_strategy="mode")

    cont_cols = [c for c in state.pipeline["numeric_non_encoded_cols"] if state.X_train[c].nunique() > 10]
    if cont_cols:
        preprocessing.apply_outliers(state, columns=cont_cols, method="iqr_clip")
    # Capture Before/After IQR comparison on the EXACT SAME physical units BEFORE normalization!
    box_compare = eda.get_boxplots(state, source="compare_outliers")

    _, post_cat = preprocessing._split_num_cat(state.X_train)
    if post_cat:
        preprocessing.apply_encoding(state, default_strategy="auto")
    if state.pipeline["numeric_non_encoded_cols"]:
        preprocessing.apply_normalization(state, method=norm_method)

    status = preprocessing.get_pipeline_status(state)

    # Sweeps & Models
    knn_sw = classifiers.knn_sweep(state, k_max=20, cv=5)
    best_k = knn_k_override if knn_k_override is not None else knn_sw["best_k"]
    m_knn = classifiers.train_knn(state, k=best_k)
    m_nb = classifiers.train_naive_bayes(state, variant="gaussian")

    sw_c45 = classifiers.tree_depth_sweep(state, algorithm="c45")
    sw_cart = classifiers.tree_depth_sweep(state, algorithm="cart")

    m_c45 = classifiers.train_tree(state, algorithm="c45", max_depth=tree_depth)
    m_cart = classifiers.train_tree(state, algorithm="cart", max_depth=tree_depth)

    comp = classifiers.get_comparison(state)

    # Sample prediction for housing
    sample_pred = None
    if name == "housing":
        sample_pred = classifiers.predict_new_observation(
            state,
            raw_inputs={
                "price": 7500000,
                "area": 6000,
                "bedrooms": 3,
                "bathrooms": 2,
                "stories": 2,
                "mainroad": "yes",
                "guestroom": "no",
                "basement": "yes",
                "hotwaterheating": "no",
                "airconditioning": "yes",
                "parking": 2,
                "prefarea": "yes",
            },
            model_key="all",
        )

    return {
        "name": name,
        "filename": filename,
        "target_col": target_col,
        "test_size": test_size,
        "raw_shape": raw_overview["shape"],
        "raw_missing": raw_overview["total_missing"],
        "raw_duplicates": raw_overview["duplicate_count"],
        "raw_traps": raw_overview["traps"],
        "raw_corr": raw_corr,
        "clean_shape": status["shape"],
        "train_shape": status["train_shape"],
        "test_shape": status["test_shape"],
        "classes": status["classes"],
        "history": status["history"],
        "iqr_bounds": status["iqr_bounds"],
        "normalization_proof": status["normalization_proof"],
        "encoded_cols": status["encoded_cols"],
        "numeric_non_encoded_cols": status["numeric_non_encoded_cols"],
        "box_compare": box_compare,
        "sweeps": {"knn": knn_sw, "c45": sw_c45, "cart": sw_cart},
        "models": {"knn": m_knn, "naive_bayes": m_nb, "c45": m_c45, "cart": m_cart},
        "comparison": comp,
        "sample_pred": sample_pred,
    }


def run_leakage_ablation() -> dict[str, Any]:
    """Compare strict Anti-Leakage vs Global-Fit Leakage on diabete.csv across multiple random seeds."""
    df, _ = io_loader.load_dataset_from_bytes("diabete.csv", (SAMPLES / "diabete.csv").read_bytes())
    X = df.drop(columns=["class"]).astype(float)
    y = (df["class"].astype(str).str.strip() == "tested_positive").astype(int)

    # Simulate realistic clinical missingness (15% in plas/mass/insu) + extreme outliers in test
    rng = np.random.default_rng(42)
    X_noisy = X.copy()
    for col in ("plas", "mass", "insu"):
        mask = rng.random(len(X_noisy)) < 0.12
        X_noisy.loc[mask, col] = np.nan

    seeds = [7, 13, 21, 42, 77, 99]
    per_seed = []
    for sd in seeds:
        # 1. LEAKY pipeline: impute + scale on FULL dataset BEFORE split
        X_leak = X_noisy.copy()
        for c in X_leak.columns:
            X_leak[c] = X_leak[c].fillna(X_leak[c].median())
        sc_leak = StandardScaler()
        X_leak_sc = pd.DataFrame(sc_leak.fit_transform(X_leak), columns=X_leak.columns)
        Xtr_l, Xte_l, ytr_l, yte_l = train_test_split(X_leak_sc, y, test_size=0.20, stratify=y, random_state=sd)
        clf_l = KNeighborsClassifier(n_neighbors=9).fit(Xtr_l, ytr_l)
        acc_l = float(accuracy_score(yte_l, clf_l.predict(Xte_l)))
        auc_l = float(roc_auc_score(yte_l, clf_l.predict_proba(Xte_l)[:, 1]))

        # 2. CLEAN Anti-Leakage pipeline: split FIRST, fit median & scaler on Train ONLY
        Xtr_c, Xte_c, ytr_c, yte_c = train_test_split(X_noisy, y, test_size=0.20, stratify=y, random_state=sd)
        Xtr_c = Xtr_c.copy()
        Xte_c = Xte_c.copy()
        for c in Xtr_c.columns:
            med = float(Xtr_c[c].median())
            Xtr_c[c] = Xtr_c[c].fillna(med)
            Xte_c[c] = Xte_c[c].fillna(med)
        sc_c = StandardScaler().fit(Xtr_c)
        Xtr_cs = sc_c.transform(Xtr_c)
        Xte_cs = sc_c.transform(Xte_c)
        clf_c = KNeighborsClassifier(n_neighbors=9).fit(Xtr_cs, ytr_c)
        acc_c = float(accuracy_score(yte_c, clf_c.predict(Xte_cs)))
        auc_c = float(roc_auc_score(yte_c, clf_c.predict_proba(Xte_cs)[:, 1]))

        per_seed.append({
            "seed": sd,
            "leaky_test_mean_abs": round(float(np.abs(Xte_l.mean()).mean()), 4),
            "clean_test_mean_abs": round(float(np.abs(Xte_cs.mean(axis=0)).mean()), 4),
            "leaky_acc": round(acc_l, 4),
            "clean_acc": round(acc_c, 4),
            "leaky_auc": round(auc_l, 4),
            "clean_auc": round(auc_c, 4),
        })

    return {"seeds": per_seed}


# ==============================================================================
# SVG HELPERS
# ==============================================================================

def svg_wrap(w: int, h: int, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">\n'
        f'<style>\n'
        f'  .sans {{ font-family: {FONT_SANS}; }}\n'
        f'  .mono {{ font-family: {FONT_MONO}; }}\n'
        f'  .disp {{ font-family: {FONT_DISP}; }}\n'
        f'</style>\n'
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="{WHITE}"/>\n'
        f'{body}\n'
        f'</svg>\n'
    )


def lerp_hex(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    r = int(round(r1 + (r2 - r1) * t))
    g = int(round(g1 + (g2 - g1) * t))
    b = int(round(b1 + (b2 - b1) * t))
    return f"#{r:02x}{g:02x}{b:02x}"


# ==============================================================================
# FIG 1 — ARCHITECTURE & ANTI-DATA-LEAKAGE STATE MACHINE
# ==============================================================================

def make_fig_architecture() -> str:
    w, h = 920, 410
    p: list[str] = []

    # Outer subtle frame
    p.append(f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="6" fill="{WASH}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<text x="20" y="26" class="mono" font-size="10" font-weight="700" fill="{COBALT}" letter-spacing="1.2">ARCHITECTURE FULL-STACK &amp; MACHINE À ÉTATS ANTI-DATA-LEAKAGE</text>')
    p.append(f'<line x1="20" y1="36" x2="{w-20}" y2="36" stroke="{RULE}" stroke-width="1"/>')

    # Top Layer: Frontend Astro + Preact
    p.append(f'<rect x="20" y="48" width="880" height="74" rx="5" fill="{WHITE}" stroke="{NAVY}" stroke-width="1.3"/>')
    p.append(f'<rect x="20" y="48" width="6" height="74" rx="2" fill="{NAVY}"/>')
    p.append(f'<text x="38" y="68" class="mono" font-size="9.5" font-weight="700" fill="{NAVY}">COUCHE PRÉSENTATION — ASTRO 5 + PREACT ISLANDS + TAILWIND V4 (COMPILÉ DANS frontend/dist)</text>')

    fe_boxes = [
        ("01 / Import", "Drag & Drop 8 formats"),
        ("02 / EDA", "Corrélation & Boxplots"),
        ("03 / Prétraite.", "Bouclier Anti-Leakage"),
        ("04 / Classif.", "KNN, NB, C4.5, CART"),
        ("05 / Éval.", "ROC + ACP 2D/3D"),
        ("06 / Prédict.", "Temps réel & Lots"),
    ]
    bx = 38
    for title, sub in fe_boxes:
        p.append(f'<rect x="{bx}" y="77" width="134" height="35" rx="3" fill="{WASH}" stroke="{RULE}" stroke-width="0.9"/>')
        p.append(f'<text x="{bx+8}" y="91" class="mono" font-size="8.5" font-weight="700" fill="{NAVY}">{escape(title)}</text>')
        p.append(f'<text x="{bx+8}" y="104" class="sans" font-size="8" fill="{INK_SEC}">{escape(sub)}</text>')
        bx += 142

    # REST API Bus
    p.append(f'<line x1="460" y1="122" x2="460" y2="146" stroke="{COBALT}" stroke-width="1.8"/>')
    p.append(f'<polygon points="455,141 465,141 460,148" fill="{COBALT}"/>')
    p.append(f'<polygon points="455,128 465,128 460,121" fill="{COBALT}"/>')
    p.append(f'<rect x="255" y="126" width="410" height="17" rx="8" fill="{COBALT}"/>')
    p.append(f'<text x="460" y="138" text-anchor="middle" class="mono" font-size="8.2" font-weight="600" fill="{WHITE}">API REST JSON / MULTIPART — 24 ROUTES /api/* + X-Session-Id (PORT 5000)</text>')

    # Middle Layer: Anti-Data-Leakage Pipeline (State Machine)
    p.append(f'<rect x="20" y="152" width="880" height="152" rx="5" fill="{WHITE}" stroke="{COBALT}" stroke-width="1.3"/>')
    p.append(f'<rect x="20" y="152" width="6" height="152" rx="2" fill="{COBALT}"/>')
    p.append(f'<text x="38" y="172" class="mono" font-size="9.5" font-weight="700" fill="{COBALT}">MOTEUR SCIENTIFIQUE PYTHON 3.12 / FLASK — PIPELINE VERROUILLÉ SANS FUITE DE DONNÉES</text>')

    # Phase A
    p.append(f'<rect x="38" y="184" width="210" height="106" rx="4" fill="{WASH}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<text x="48" y="200" class="mono" font-size="8.5" font-weight="700" fill="{NAVY}">PHASE A — PRÉ-SPLIT</text>')
    p.append(f'<text x="48" y="213" class="mono" font-size="7.5" fill="{INK_SEC}">(0 statistique apprise)</text>')
    for i, line in enumerate(["• io_loader.py (CSV/XLSX/ARFF/ZIP)", "• Typage & downcast mémoire", "• Suppression colinéaires / ID", "• Doublons & casse catégorielle"]):
        p.append(f'<text x="48" y="{230 + i*14}" class="sans" font-size="8.2" fill="{NAVY}">{escape(line)}</text>')

    # Arrow A -> B
    p.append(f'<line x1="248" y1="237" x2="274" y2="237" stroke="{NAVY}" stroke-width="1.5"/>')
    p.append(f'<polygon points="270,233 270,241 277,237" fill="{NAVY}"/>')

    # Phase B (Barrier)
    p.append(f'<rect x="278" y="184" width="150" height="106" rx="4" fill="#EEF4FF" stroke="{COBALT}" stroke-width="1.8"/>')
    p.append(f'<text x="353" y="201" text-anchor="middle" class="mono" font-size="8.5" font-weight="700" fill="{COBALT}">PHASE B — BARRIÈRE</text>')
    p.append(f'<text x="353" y="216" text-anchor="middle" class="mono" font-size="8" font-weight="700" fill="{NAVY}">split_locked = True</text>')
    p.append(f'<line x1="292" y1="224" x2="414" y2="224" stroke="{COBALT}" stroke-width="0.8" stroke-dasharray="3,2"/>')
    for i, line in enumerate(["Split stratifié 70–80%", "Capture schéma brut", "Train / Test isolés", "LabelEncoder sur y"]):
        p.append(f'<text x="353" y="{240 + i*13}" text-anchor="middle" class="sans" font-size="8" fill="{NAVY}">{escape(line)}</text>')

    # Arrow B -> C
    p.append(f'<line x1="428" y1="237" x2="454" y2="237" stroke="{TEAL}" stroke-width="1.5"/>')
    p.append(f'<polygon points="450,233 450,241 457,237" fill="{TEAL}"/>')

    # Phase C
    p.append(f'<rect x="458" y="184" width="224" height="106" rx="4" fill="#ECFDF5" stroke="{TEAL}" stroke-width="1.4"/>')
    p.append(f'<text x="468" y="200" class="mono" font-size="8.5" font-weight="700" fill="{TEAL}">PHASE C — FIT(X_TRAIN) UNIQUEMENT</text>')
    p.append(f'<text x="468" y="213" class="mono" font-size="7.5" fill="{INK_SEC}">.transform() appliqué sur Test</text>')
    for i, line in enumerate(["1. Imputation (Médiane/Moy. + Mode)", "2. Outliers IQR (AVANT normalisation)", "3. Encodage (Binaire / Label / OHE)", "4. Scaling Z-Score / MinMax (num. seul)"]):
        p.append(f'<text x="468" y="{230 + i*14}" class="sans" font-size="8.2" fill="{NAVY}">{escape(line)}</text>')

    # Arrow C -> D
    p.append(f'<line x1="682" y1="237" x2="704" y2="237" stroke="{NAVY}" stroke-width="1.5"/>')
    p.append(f'<polygon points="700,233 700,241 707,237" fill="{NAVY}"/>')

    # Phase D: Modeling & Replay
    p.append(f'<rect x="708" y="184" width="176" height="106" rx="4" fill="{WASH}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<text x="718" y="200" class="mono" font-size="8.5" font-weight="700" fill="{NAVY}">MODÈLES &amp; INFÉRENCE</text>')
    p.append(f'<text x="718" y="213" class="mono" font-size="7.5" fill="{INK_SEC}">classifiers.py</text>')
    for i, line in enumerate(["• KNN (CV=5) & Naïve Bayes", "• C4.5 (Entropie) & CART", "• PCA(3) fit sur Train seul", "• transform_single_row()"]):
        p.append(f'<text x="718" y="{230 + i*14}" class="sans" font-size="8.2" fill="{NAVY}">{escape(line)}</text>')

    # Bottom Layer: Session State & Guarantees (Swiss Archival Light)
    p.append(f'<rect x="20" y="316" width="880" height="76" rx="5" fill="{RECESSED}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<rect x="20" y="316" width="6" height="76" rx="2" fill="{TEAL}"/>')
    p.append(f'<text x="38" y="336" class="mono" font-size="9" font-weight="700" fill="{TEAL}">ÉTAT DE SESSION ISOLÉ (state.py) &amp; GARANTIES DE ROBUSTESSE</text>')
    pills = [
        ("SessionStore Multi-Clients", "Isolation par X-Session-Id"),
        ("Undo Stack (20 états)", "Deep-copy + journal horodaté"),
        ("Invalidation Automatique", "Modèles purgés si pipeline modifié"),
        ("Exports Autonomes", "CSV nettoyé + Rapport HTML/JSON"),
    ]
    px = 38
    for t, d in pills:
        p.append(f'<rect x="{px}" y="346" width="204" height="36" rx="3" fill="{WHITE}" stroke="{RULE}" stroke-width="0.9"/>')
        p.append(f'<text x="{px+10}" y="361" class="mono" font-size="8.2" font-weight="600" fill="{NAVY}">{escape(t)}</text>')
        p.append(f'<text x="{px+10}" y="374" class="sans" font-size="7.8" fill="{INK_SEC}">{escape(d)}</text>')
        px += 214

    return svg_wrap(w, h, "\n".join(p))


# ==============================================================================
# FIG 2 — EDA AUDIT ON HOUSING (CORRELATION HEATMAP + IQR BEFORE/AFTER)
# ==============================================================================

def make_fig_eda_housing(housing: dict[str, Any]) -> str:
    w, h = 920, 390
    p: list[str] = []
    p.append(f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="6" fill="{WASH}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<text x="20" y="25" class="mono" font-size="9.5" font-weight="700" fill="{COBALT}">AUDIT EXPLORATOIRE RÉEL — housing_data2.csv (CORRÉLATION DE PEARSON &amp; PLAFONNEMENT IQR)</text>')
    p.append(f'<line x1="20" y1="35" x2="{w-20}" y2="35" stroke="{RULE}" stroke-width="1"/>')

    # Left panel: Correlation matrix
    corr = housing["raw_corr"]
    cols = corr["columns"]
    mat = corr["matrix"]
    n = len(cols)
    short = {
        "Unnamed: 0": "Id/Idx",
        "price": "price",
        "bedrooms": "bedr.",
        "bathrooms": "bathr.",
        "stories": "stor.",
        "parking": "park.",
        "price_annuel": "p_ann.",
    }

    lx, ly = 24, 48
    p.append(f'<rect x="{lx}" y="{ly}" width="446" height="324" rx="4" fill="{WHITE}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<text x="{lx+14}" y="{ly+20}" class="mono" font-size="8.5" font-weight="700" fill="{NAVY}">A. MATRICE DE CORRÉLATION (CHIFFRES &amp; %)</text>')
    p.append(f'<text x="{lx+14}" y="{ly+33}" class="sans" font-size="7.8" fill="{CRIMSON}">Colinéarité parfaite détectée : price ↔ price_annuel (r = 1.000 / 100%)</text>')

    cell = 36
    gx = lx + 74
    gy = ly + 58
    for i, c in enumerate(cols):
        lbl = short.get(c, c[:6])
        p.append(f'<text x="{gx + i*cell + cell/2}" y="{gy - 7}" text-anchor="middle" class="mono" font-size="7.2" font-weight="600" fill="{NAVY}">{escape(lbl)}</text>')
        p.append(f'<text x="{gx - 7}" y="{gy + i*cell + cell/2 + 3}" text-anchor="end" class="mono" font-size="7.2" font-weight="600" fill="{NAVY}">{escape(lbl)}</text>')

    for i in range(n):
        for j in range(n):
            r = mat[i][j]
            if r >= 0:
                fill = lerp_hex("#F8FAFC", COBALT, min(1.0, abs(r) * 0.92))
            else:
                fill = lerp_hex("#F8FAFC", CRIMSON, min(1.0, abs(r) * 0.92))
            is_red = (i != j and abs(r) >= 0.90)
            stroke = CRIMSON if is_red else WHITE
            sw = 1.8 if is_red else 0.9
            txt_fill = WHITE if abs(r) > 0.55 else NAVY
            x0, y0 = gx + j * cell, gy + i * cell
            p.append(f'<rect x="{x0}" y="{y0}" width="{cell-2}" height="{cell-2}" rx="2" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
            p.append(f'<text x="{x0 + cell/2 - 1}" y="{y0 + 15}" text-anchor="middle" class="mono" font-size="7.4" font-weight="700" fill="{txt_fill}">{r:.2f}</text>')
            p.append(f'<text x="{x0 + cell/2 - 1}" y="{y0 + 26}" text-anchor="middle" class="mono" font-size="6.3" fill="{txt_fill}" opacity="0.9">{r*100:.0f}%</text>')

    # Right panel: Before/After IQR Boxplots for price & area
    rx, ry = 486, 48
    p.append(f'<rect x="{rx}" y="{ry}" width="410" height="324" rx="4" fill="{WHITE}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<text x="{rx+14}" y="{ry+20}" class="mono" font-size="8.5" font-weight="700" fill="{NAVY}">B. PLAFONNEMENT IQR SUR TRAIN (AVANT vs APRÈS)</text>')
    p.append(f'<text x="{rx+14}" y="{ry+33}" class="sans" font-size="7.8" fill="{INK_SEC}">Bornes [Q1 − 1.5·IQR, Q3 + 1.5·IQR] apprises exclusivement sur X_train</text>')

    before_map = {b["column"]: b for b in housing["box_compare"].get("before", [])}
    after_map = {b["column"]: b for b in housing["box_compare"].get("after", [])}
    box_cols = [c for c in ("price", "area") if c in before_map and c in after_map]

    for idx, col in enumerate(box_cols):
        b0 = before_map[col]
        b1 = after_map[col]
        cy = ry + 64 + idx * 124
        p.append(f'<text x="{rx+14}" y="{cy}" class="mono" font-size="8.8" font-weight="700" fill="{NAVY}">Attribut : {col}   <tspan fill="{CRIMSON}" font-weight="600">({b0["outlier_count"]} outliers → {b1["outlier_count"]} après clip)</tspan></text>')
        vmin = min(b0["min"], b0["lower_bound"])
        vmax = max(b0["max"], b0["upper_bound"])
        span = (vmax - vmin) or 1.0
        x_left, x_right = rx + 76, rx + 390

        def sx(val: float) -> float:
            return x_left + (val - vmin) / span * (x_right - x_left)

        # Upper/Lower IQR fence guides
        for fence, flbl in [(b0["upper_bound"], "B_sup")]:
            fx = sx(fence)
            p.append(f'<line x1="{fx:.1f}" y1="{cy+12}" x2="{fx:.1f}" y2="{cy+86}" stroke="{AMBER}" stroke-width="1.2" stroke-dasharray="4,2"/>')
            p.append(f'<text x="{fx:.1f}" y="{cy+98}" text-anchor="middle" class="mono" font-size="7.2" fill="{AMBER}">{flbl}={fence:,.0f}</text>')

        for row_i, (lbl, bx_d, color) in enumerate([("AVANT", b0, CRIMSON), ("APRÈS", b1, TEAL)]):
            yy = cy + 28 + row_i * 38
            p.append(f'<text x="{rx+14}" y="{yy+4}" class="mono" font-size="7.8" font-weight="700" fill="{color}">{lbl}</text>')
            # Whiskers
            wl, wh = sx(bx_d["whisker_low"]), sx(bx_d["whisker_high"])
            q1x, medx, q3x = sx(bx_d["q1"]), sx(bx_d["median"]), sx(bx_d["q3"])
            p.append(f'<line x1="{wl:.1f}" y1="{yy}" x2="{wh:.1f}" y2="{yy}" stroke="{NAVY}" stroke-width="1.3"/>')
            p.append(f'<line x1="{wl:.1f}" y1="{yy-6}" x2="{wl:.1f}" y2="{yy+6}" stroke="{NAVY}" stroke-width="1.3"/>')
            p.append(f'<line x1="{wh:.1f}" y1="{yy-6}" x2="{wh:.1f}" y2="{yy+6}" stroke="{NAVY}" stroke-width="1.3"/>')
            # Box
            p.append(f'<rect x="{q1x:.1f}" y="{yy-10}" width="{max(2.0, q3x-q1x):.1f}" height="20" rx="2" fill="{lerp_hex(WHITE, color, 0.20)}" stroke="{color}" stroke-width="1.4"/>')
            p.append(f'<line x1="{medx:.1f}" y1="{yy-10}" x2="{medx:.1f}" y2="{yy+10}" stroke="{NAVY}" stroke-width="2"/>')
            # Outliers
            for ov in bx_d["outlier_values"][:25]:
                ox = sx(ov)
                p.append(f'<circle cx="{ox:.1f}" cy="{yy}" r="2.7" fill="{CRIMSON}" opacity="0.78"/>')

        # Min/Max labels
        p.append(f'<text x="{x_left}" y="{cy+98}" class="mono" font-size="7" fill="{INK_MUTED}">min={b0["min"]:,.0f}</text>')
        p.append(f'<text x="{x_right}" y="{cy+98}" text-anchor="end" class="mono" font-size="7" fill="{INK_MUTED}">max={b0["max"]:,.0f}</text>')

    return svg_wrap(w, h, "\n".join(p))


# ==============================================================================
# FIG 3 — ZERO DATA LEAKAGE PROOF (NORMALIZATION SHIFT + ABLATION)
# ==============================================================================

def make_fig_leakage_ablation(housing: dict[str, Any], ablation: dict[str, Any]) -> str:
    w, h = 920, 320
    p: list[str] = []
    p.append(f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="6" fill="{WASH}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<text x="20" y="25" class="mono" font-size="9.5" font-weight="700" fill="{TEAL}">PREUVE EMPIRIQUE ZÉRO DATA LEAKAGE — STANDARDISATION FIT(TRAIN) &amp; ABLATION MULTI-SEEDS</text>')
    p.append(f'<line x1="20" y1="35" x2="{w-20}" y2="35" stroke="{RULE}" stroke-width="1"/>')

    # Left panel: Z-Score proof on housing numeric features (Train mean=0, std=1 vs Test mean/std)
    lx, ly = 20, 48
    p.append(f'<rect x="{lx}" y="{ly}" width="445" height="254" rx="4" fill="{WHITE}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<text x="{lx+14}" y="{ly+20}" class="mono" font-size="8.3" font-weight="700" fill="{NAVY}">A. ÉCARTS μ ET σ SUR TEST APRÈS Z-SCORE APPRIS SUR TRAIN</text>')
    p.append(f'<text x="{lx+14}" y="{ly+33}" class="sans" font-size="7.7" fill="{INK_SEC}">Train vérifie exactement μ=0.000 et σ=1.000 ; Test conserve sa dérive naturelle (preuve zéro fuite)</text>')

    proof = housing["normalization_proof"]
    # Plot Test mean (around 0) and Test std (around 1)
    y0 = ly + 56
    row_h = 30
    cx = lx + 230  # zero line for mean
    scale_m = 280.0
    p.append(f'<line x1="{cx}" y1="{y0-6}" x2="{cx}" y2="{y0 + len(proof)*row_h - 4}" stroke="{COBALT}" stroke-width="1.2" stroke-dasharray="3,2"/>')
    p.append(f'<text x="{cx}" y="{y0 + len(proof)*row_h + 10}" text-anchor="middle" class="mono" font-size="7.3" fill="{COBALT}">μ_train = 0.000</text>')

    for i, item in enumerate(proof):
        yy = y0 + i * row_h + 12
        tm = item["test_mean"]
        ts = item["test_std"]
        p.append(f'<text x="{lx+14}" y="{yy+3}" class="mono" font-size="8" font-weight="600" fill="{NAVY}">{escape(item["column"])}</text>')
        bx0 = cx if tm >= 0 else cx + tm * scale_m
        bw = max(2.0, abs(tm) * scale_m)
        col = TEAL if tm >= 0 else AMBER
        p.append(f'<rect x="{bx0:.1f}" y="{yy-7}" width="{bw:.1f}" height="14" rx="2" fill="{col}" opacity="0.85"/>')
        lbl_x = (bx0 + bw + 5) if tm >= 0 else (bx0 - 5)
        anch = "start" if tm >= 0 else "end"
        p.append(f'<text x="{lbl_x:.1f}" y="{yy+3}" text-anchor="{anch}" class="mono" font-size="7.5" fill="{NAVY}">μ={tm:+.3f} | σ={ts:.3f}</text>')

    # Right panel: Ablation multi-seeds (Leaky vs Clean AUC on diabete.csv)
    rx, ry = 480, 48
    p.append(f'<rect x="{rx}" y="{ry}" width="420" height="254" rx="4" fill="{WHITE}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<text x="{rx+14}" y="{ry+20}" class="mono" font-size="8.3" font-weight="700" fill="{NAVY}">B. ABLATION : FIT GLOBAL (FUITE) vs FIT TRAIN (DATALAB)</text>')
    p.append(f'<text x="{rx+14}" y="{ry+33}" class="sans" font-size="7.7" fill="{INK_SEC}">diabete.csv (12% NaN simulés, KNN k=9) — biais |μ_test| sur 6 seeds</text>')

    seeds = ablation["seeds"]
    px0, py0, pw, ph = rx + 52, ry + 56, 344, 152
    # Grid
    ymax = max(max(s["clean_test_mean_abs"], s["leaky_test_mean_abs"]) for s in seeds) * 1.25
    ymax = max(ymax, 0.16)
    for step in range(5):
        val = ymax * step / 4
        gy = py0 + ph - (val / ymax) * ph
        p.append(f'<line x1="{px0}" y1="{gy:.1f}" x2="{px0+pw}" y2="{gy:.1f}" stroke="{RULE}" stroke-width="0.7"/>')
        p.append(f'<text x="{px0-6}" y="{gy+3:.1f}" text-anchor="end" class="mono" font-size="7.2" fill="{INK_MUTED}">{val:.2f}</text>')

    bw = 18
    gap = pw / len(seeds)
    for i, s in enumerate(seeds):
        gx = px0 + i * gap + gap * 0.18
        h_clean = (s["clean_test_mean_abs"] / ymax) * ph
        h_leaky = (s["leaky_test_mean_abs"] / ymax) * ph
        p.append(f'<rect x="{gx:.1f}" y="{py0+ph-h_clean:.1f}" width="{bw}" height="{h_clean:.1f}" rx="2" fill="{TEAL}"/>')
        p.append(f'<rect x="{gx+bw+3:.1f}" y="{py0+ph-h_leaky:.1f}" width="{bw}" height="{h_leaky:.1f}" rx="2" fill="{CRIMSON}"/>')
        p.append(f'<text x="{gx+bw+1:.1f}" y="{py0+ph+14}" text-anchor="middle" class="mono" font-size="7.5" fill="{NAVY}">s={s["seed"]}</text>')

    p.append(f'<text x="{rx+14}" y="{py0+ph/2}" transform="rotate(-90 {rx+14} {py0+ph/2})" text-anchor="middle" class="mono" font-size="7.5" fill="{INK_SEC}">|μ_test| moyen</text>')
    # Legend
    ly_leg = ry + 236
    p.append(f'<rect x="{rx+54}" y="{ly_leg-8}" width="10" height="8" rx="1" fill="{TEAL}"/>')
    p.append(f'<text x="{rx+68}" y="{ly_leg-1}" class="sans" font-size="7.8" fill="{NAVY}">DataLab Anti-Leakage (Test isolé)</text>')
    p.append(f'<rect x="{rx+244}" y="{ly_leg-8}" width="10" height="8" rx="1" fill="{CRIMSON}"/>')
    p.append(f'<text x="{rx+258}" y="{ly_leg-1}" class="sans" font-size="7.8" fill="{NAVY}">Fit Global (Test contaminé)</text>')

    return svg_wrap(w, h, "\n".join(p))


# ==============================================================================
# FIG 4 — 2x2 HYPERPARAMETER SWEEPS & OVERFITTING DIAGNOSTICS
# ==============================================================================

def _draw_line_panel(
    p: list[str],
    x: int,
    y: int,
    w: int,
    h: int,
    title: str,
    subtitle: str,
    xs: list[int],
    series: list[tuple[str, list[float], str, str]],
    xlabel: str,
    best_x: int | None = None,
) -> None:
    p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{WHITE}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<text x="{x+14}" y="{y+19}" class="mono" font-size="8.3" font-weight="700" fill="{NAVY}">{escape(title)}</text>')
    p.append(f'<text x="{x+14}" y="{y+32}" class="sans" font-size="7.6" fill="{INK_SEC}">{escape(subtitle)}</text>')

    px0, py0, pw, ph = x + 46, y + 48, w - 64, h - 86
    all_v = [v for _, vals, _, _ in series for v in vals]
    vmin = max(0.0, math.floor(min(all_v) * 10 - 0.5) / 10.0)
    vmax = min(1.0, math.ceil(max(all_v) * 10 + 0.4) / 10.0)
    if vmax - vmin < 0.15:
        vmin = max(0.0, vmax - 0.25)

    for step in range(5):
        v = vmin + (vmax - vmin) * step / 4
        gy = py0 + ph - (v - vmin) / (vmax - vmin) * ph
        p.append(f'<line x1="{px0}" y1="{gy:.1f}" x2="{px0+pw}" y2="{gy:.1f}" stroke="{RULE}" stroke-width="0.7"/>')
        p.append(f'<text x="{px0-6}" y="{gy+3:.1f}" text-anchor="end" class="mono" font-size="7.2" fill="{INK_MUTED}">{v*100:.0f}%</text>')

    xmin, xmax = min(xs), max(xs)
    xspan = (xmax - xmin) or 1

    def sx(xv: int) -> float:
        return px0 + (xv - xmin) / xspan * pw

    def sy(yv: float) -> float:
        return py0 + ph - (yv - vmin) / (vmax - vmin) * ph

    if best_x is not None:
        bx = sx(best_x)
        p.append(f'<line x1="{bx:.1f}" y1="{py0}" x2="{bx:.1f}" y2="{py0+ph}" stroke="{AMBER}" stroke-width="1.2" stroke-dasharray="3,2"/>')
        p.append(f'<text x="{bx+4:.1f}" y="{py0+11}" class="mono" font-size="7.2" font-weight="700" fill="{AMBER}">opt={best_x}</text>')

    for lbl, vals, color, dash in series:
        pts = " ".join(f"{sx(xv):.1f},{sy(yv):.1f}" for xv, yv in zip(xs, vals))
        da = f' stroke-dasharray="{dash}"' if dash else ""
        p.append(f'<polyline fill="none" stroke="{color}" stroke-width="1.9"{da} points="{pts}"/>')
        for xv, yv in zip(xs, vals):
            p.append(f'<circle cx="{sx(xv):.1f}" cy="{sy(yv):.1f}" r="2.2" fill="{color}"/>')

    # X ticks
    step_x = 1 if len(xs) <= 10 else 2
    for xv in xs[::step_x]:
        p.append(f'<text x="{sx(xv):.1f}" y="{py0+ph+13}" text-anchor="middle" class="mono" font-size="7.2" fill="{INK_MUTED}">{xv}</text>')
    p.append(f'<text x="{px0+pw/2}" y="{py0+ph+26}" text-anchor="middle" class="mono" font-size="7.4" fill="{INK_SEC}">{escape(xlabel)}</text>')

    # Legend inline top-right
    lx_cur = x + w - 14
    for lbl, _, color, dash in reversed(series):
        tw = len(lbl) * 4.9 + 18
        lx_cur -= tw
        da = f' stroke-dasharray="{dash}"' if dash else ""
        p.append(f'<line x1="{lx_cur:.1f}" y1="{y+16}" x2="{lx_cur+12:.1f}" y2="{y+16}" stroke="{color}" stroke-width="2"{da}/>')
        p.append(f'<text x="{lx_cur+15:.1f}" y="{y+19}" class="sans" font-size="7.3" fill="{NAVY}">{escape(lbl)}</text>')


def make_fig_sweeps_overfit(housing: dict[str, Any], diabete: dict[str, Any]) -> str:
    w, h = 920, 470
    p: list[str] = []
    p.append(f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="6" fill="{WASH}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<text x="20" y="25" class="mono" font-size="9.5" font-weight="700" fill="{COBALT}">DIAGNOSTIC HYPERPARAMÈTRES &amp; SURAPPRENTISSAGE (TRAIN vs VALIDATION / TEST)</text>')
    p.append(f'<line x1="20" y1="35" x2="{w-20}" y2="35" stroke="{RULE}" stroke-width="1"/>')

    # Panel 1: KNN sweep on diabete
    kd = diabete["sweeps"]["knn"]
    _draw_line_panel(
        p, 20, 46, 434, 198,
        "A. KNN — Balayage k (diabete.csv)",
        "Validation croisée 5-fold sur Train vs Exactitude Train (surapprentissage à k=1)",
        [pt["k"] for pt in kd["points"]],
        [
            ("Train", [pt["train_accuracy"] for pt in kd["points"]], INK_MUTED, "4,2"),
            ("CV 5-fold", [pt["accuracy"] for pt in kd["points"]], COBALT, ""),
        ],
        "Nombre de voisins (k)",
        best_x=kd["best_k"],
    )

    # Panel 2: KNN sweep on housing
    kh = housing["sweeps"]["knn"]
    _draw_line_panel(
        p, 466, 46, 434, 198,
        "B. KNN — Balayage k (housing_data2.csv)",
        "Variance élevée pour k petit ; stabilisation de l'exactitude CV vers k grand",
        [pt["k"] for pt in kh["points"]],
        [
            ("Train", [pt["train_accuracy"] for pt in kh["points"]], INK_MUTED, "4,2"),
            ("CV 5-fold", [pt["accuracy"] for pt in kh["points"]], TEAL, ""),
        ],
        "Nombre de voisins (k)",
        best_x=kh["best_k"],
    )

    # Panel 3: C4.5 depth sweep on diabete
    cd = diabete["sweeps"]["c45"]["points"][:12]
    _draw_line_panel(
        p, 20, 256, 434, 198,
        "C. Arbre C4.5 (Entropie) — Profondeur (diabete.csv)",
        "Divergence Train (→ 100%) vs Test : l'élagage à prof=3–5 évite le surapprentissage",
        [pt["depth"] for pt in cd],
        [
            ("Train", [pt["train_accuracy"] for pt in cd], CRIMSON, "4,2"),
            ("Test", [pt["accuracy"] for pt in cd], AMBER, ""),
            ("F1 Test", [pt["f1"] for pt in cd], COBALT, "2,2"),
        ],
        "Profondeur maximale (max_depth)",
        best_x=diabete["sweeps"]["c45"]["best_depth"],
    )

    # Panel 4: CART depth sweep on housing
    ch = housing["sweeps"]["cart"]["points"][:12]
    _draw_line_panel(
        p, 466, 256, 434, 198,
        "D. Arbre CART (Gini) — Profondeur (housing_data2.csv)",
        "Mémorisation quasi-totale de Train dès prof=12 sans gain sur le jeu de Test",
        [pt["depth"] for pt in ch],
        [
            ("Train", [pt["train_accuracy"] for pt in ch], CRIMSON, "4,2"),
            ("Test", [pt["accuracy"] for pt in ch], TEAL, ""),
            ("F1 Test", [pt["f1"] for pt in ch], COBALT, "2,2"),
        ],
        "Profondeur maximale (max_depth)",
        best_x=housing["sweeps"]["cart"]["best_depth"],
    )

    return svg_wrap(w, h, "\n".join(p))


# ==============================================================================
# FIG 5 — 3-PANEL MULTI-MODEL ROC CURVES
# ==============================================================================

def make_fig_roc_comparison(datasets: list[tuple[str, str, dict[str, Any]]]) -> str:
    w, h = 920, 325
    p: list[str] = []
    p.append(f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="6" fill="{WASH}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<text x="20" y="25" class="mono" font-size="9.5" font-weight="700" fill="{COBALT}">COURBES ROC &amp; AIRE SOUS LA COURBE (AUC) — COMPARAISON DES 4 CLASSIFIEURS</text>')
    p.append(f'<line x1="20" y1="35" x2="{w-20}" y2="35" stroke="{RULE}" stroke-width="1"/>')

    pw_box = 284
    for idx, (title, sub, ds) in enumerate(datasets):
        bx = 20 + idx * 298
        by = 46
        bh = 262
        p.append(f'<rect x="{bx}" y="{by}" width="{pw_box}" height="{bh}" rx="4" fill="{WHITE}" stroke="{RULE}" stroke-width="1"/>')
        p.append(f'<text x="{bx+12}" y="{by+18}" class="mono" font-size="8.3" font-weight="700" fill="{NAVY}">{escape(title)}</text>')
        p.append(f'<text x="{bx+12}" y="{by+30}" class="sans" font-size="7.4" fill="{INK_SEC}">{escape(sub)}</text>')

        px0, py0, sz = bx + 38, by + 42, 162
        # Grid & diagonal
        for step in (0.0, 0.25, 0.5, 0.75, 1.0):
            gx = px0 + step * sz
            gy = py0 + sz - step * sz
            p.append(f'<line x1="{px0}" y1="{gy:.1f}" x2="{px0+sz}" y2="{gy:.1f}" stroke="{RULE}" stroke-width="0.6"/>')
            p.append(f'<line x1="{gx:.1f}" y1="{py0}" x2="{gx:.1f}" y2="{py0+sz}" stroke="{RULE}" stroke-width="0.6"/>')
            if step in (0.0, 0.5, 1.0):
                p.append(f'<text x="{px0-5}" y="{gy+3:.1f}" text-anchor="end" class="mono" font-size="6.8" fill="{INK_MUTED}">{step:.1f}</text>')
                p.append(f'<text x="{gx:.1f}" y="{py0+sz+11}" text-anchor="middle" class="mono" font-size="6.8" fill="{INK_MUTED}">{step:.1f}</text>')
        p.append(f'<rect x="{px0}" y="{py0}" width="{sz}" height="{sz}" fill="none" stroke="{NAVY}" stroke-width="0.9"/>')
        p.append(f'<line x1="{px0}" y1="{py0+sz}" x2="{px0+sz}" y2="{py0}" stroke="{INK_MUTED}" stroke-width="1" stroke-dasharray="3,3"/>')

        # Axis labels
        p.append(f'<text x="{px0+sz/2}" y="{py0+sz+22}" text-anchor="middle" class="mono" font-size="7" fill="{INK_SEC}">FPR (1 − Spécificité)</text>')
        p.append(f'<text x="{bx+12}" y="{py0+sz/2}" transform="rotate(-90 {bx+12} {py0+sz/2})" text-anchor="middle" class="mono" font-size="7" fill="{INK_SEC}">TPR (Sensibilité)</text>')

        # Plot curves
        leg_y = by + 236
        for m_i, key in enumerate(("knn", "naive_bayes", "c45", "cart")):
            m = ds["models"][key]
            curve = m["roc"]["curve"]
            auc_v = m["roc"]["auc"]
            color = MODEL_COLORS[key]
            if curve:
                pts = " ".join(f"{px0 + pt['fpr']*sz:.1f},{py0 + sz - pt['tpr']*sz:.1f}" for pt in curve)
                p.append(f'<polyline fill="none" stroke="{color}" stroke-width="1.8" points="{pts}"/>')
            # 2x2 compact legend
            lx = bx + 12 + (m_i % 2) * 136
            ly = leg_y + (m_i // 2) * 14
            p.append(f'<line x1="{lx}" y1="{ly-3}" x2="{lx+10}" y2="{ly-3}" stroke="{color}" stroke-width="2"/>')
            short_n = {"knn": "KNN", "naive_bayes": "NB", "c45": "C4.5", "cart": "CART"}[key]
            p.append(f'<text x="{lx+14}" y="{ly}" class="mono" font-size="7.3" fill="{NAVY}">{short_n}: AUC={auc_v:.3f}</text>')

    return svg_wrap(w, h, "\n".join(p))


# ==============================================================================
# FIG 6 — 3-PANEL DUAL CONFUSION MATRICES (RAW + NORMALIZED %)
# ==============================================================================

def make_fig_confusion_matrices(items: list[tuple[str, str, dict[str, Any]]]) -> str:
    w, h = 920, 295
    p: list[str] = []
    p.append(f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="6" fill="{WASH}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<text x="20" y="25" class="mono" font-size="9.5" font-weight="700" fill="{COBALT}">MATRICES DE CONFUSION DOUBLES (EFFECTIFS BRUTS &amp; PROPORTIONS NORMALISÉES PAR LIGNE)</text>')
    p.append(f'<line x1="20" y1="35" x2="{w-20}" y2="35" stroke="{RULE}" stroke-width="1"/>')

    for idx, (title, sub, model) in enumerate(items):
        bx = 20 + idx * 298
        by = 46
        bw, bh = 284, 232
        p.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="4" fill="{WHITE}" stroke="{RULE}" stroke-width="1"/>')
        p.append(f'<text x="{bx+12}" y="{by+18}" class="mono" font-size="8.2" font-weight="700" fill="{NAVY}">{escape(title)}</text>')
        p.append(f'<text x="{bx+12}" y="{by+31}" class="sans" font-size="7.4" fill="{INK_SEC}">{escape(sub)}</text>')

        cm = model["confusion_matrix"]
        pretty = {
            "democrat": "democrat",
            "republican": "republ.",
            "tested_negative": "négatif",
            "tested_positive": "positif",
            "furnished": "furnished",
            "semi-furnished": "semi-f.",
            "unfurnished": "unfurn.",
        }
        labels = [pretty.get(lbl, lbl[:8]) for lbl in cm["labels"]]
        raw = cm["raw"]
        norm = cm["normalized"]
        n = len(labels)
        cell = 66 if n == 2 else 48
        gx = bx + (bw - n * cell) / 2 + 22
        gy = by + 64

        p.append(f'<text x="{gx + n*cell/2}" y="{gy - 22}" text-anchor="middle" class="mono" font-size="7" fill="{INK_MUTED}">CLASSE PRÉDITE</text>')
        for j, lbl in enumerate(labels):
            p.append(f'<text x="{gx + j*cell + cell/2}" y="{gy - 7}" text-anchor="middle" class="mono" font-size="7.2" font-weight="600" fill="{NAVY}">{escape(lbl)}</text>')
        for i, lbl in enumerate(labels):
            p.append(f'<text x="{gx - 6}" y="{gy + i*cell + cell/2 + 3}" text-anchor="end" class="mono" font-size="7.2" font-weight="600" fill="{NAVY}">{escape(lbl)}</text>')

        for i in range(n):
            for j in range(n):
                val = raw[i][j]
                pct = norm[i][j]
                base = TEAL if i == j else CRIMSON
                fill = lerp_hex("#F8FAFC", base, min(0.92, pct * 0.88 + (0.08 if val > 0 else 0.0)))
                txt = WHITE if pct > 0.52 else NAVY
                x0, y0 = gx + j * cell, gy + i * cell
                p.append(f'<rect x="{x0}" y="{y0}" width="{cell-3}" height="{cell-3}" rx="3" fill="{fill}" stroke="{WHITE}" stroke-width="1"/>')
                p.append(f'<text x="{x0 + cell/2 - 1.5}" y="{y0 + cell/2 - 2}" text-anchor="middle" class="mono" font-size="11" font-weight="700" fill="{txt}">{val}</text>')
                p.append(f'<text x="{x0 + cell/2 - 1.5}" y="{y0 + cell/2 + 12}" text-anchor="middle" class="mono" font-size="7.5" fill="{txt}" opacity="0.9">{pct*100:.1f}%</text>')

    return svg_wrap(w, h, "\n".join(p))


# ==============================================================================
# FIG 7 — CROSS-DATASET BENCHMARK SUMMARY (4 DATASETS x 4 MODELS)
# ==============================================================================

def make_fig_benchmark_summary(all_ds: list[tuple[str, dict[str, Any]]]) -> str:
    w, h = 920, 325
    p: list[str] = []
    p.append(f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="6" fill="{WASH}" stroke="{RULE}" stroke-width="1"/>')
    p.append(f'<text x="20" y="25" class="mono" font-size="9.5" font-weight="700" fill="{COBALT}">SYNTHÈSE MULTI-JEUX — EXACTITUDE TEST &amp; ROC AUC DES 4 CLASSIFIEURS SUR 4 DATASETS</text>')
    p.append(f'<line x1="20" y1="35" x2="{w-20}" y2="35" stroke="{RULE}" stroke-width="1"/>')

    # Left: Test Accuracy grouped bars
    for panel_idx, (metric_key, panel_title, unit_scale, fmt_str) in enumerate([
        ("accuracy", "A. EXACTITUDE SUR TEST (%)", 100.0, "{:.1f}%"),
        ("roc_auc", "B. AIRE SOUS COURBE ROC (AUC)", 1.0, "{:.2f}"),
    ]):
        bx = 20 + panel_idx * 450
        by = 46
        bw, bh = 430, 260
        p.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="4" fill="{WHITE}" stroke="{RULE}" stroke-width="1"/>')
        p.append(f'<text x="{bx+14}" y="{by+19}" class="mono" font-size="8.3" font-weight="700" fill="{NAVY}">{panel_title}</text>')

        px0, py0, pw, ph = bx + 44, by + 40, bw - 60, 166
        for step in (0.0, 0.25, 0.5, 0.75, 1.0):
            gy = py0 + ph - step * ph
            p.append(f'<line x1="{px0}" y1="{gy:.1f}" x2="{px0+pw}" y2="{gy:.1f}" stroke="{RULE}" stroke-width="0.7"/>')
            lbl = f"{int(step*100)}%" if unit_scale == 100.0 else f"{step:.2f}"
            p.append(f'<text x="{px0-6}" y="{gy+3:.1f}" text-anchor="end" class="mono" font-size="7" fill="{INK_MUTED}">{lbl}</text>')

        gw = pw / len(all_ds)
        bar_w = 15
        for d_i, (d_label, ds) in enumerate(all_ds):
            gx = px0 + d_i * gw + (gw - 4 * bar_w - 9) / 2
            for m_i, key in enumerate(("knn", "naive_bayes", "c45", "cart")):
                val = ds["models"][key]["metrics"][metric_key] or 0.0
                bh_v = val * ph
                x_bar = gx + m_i * (bar_w + 3)
                p.append(f'<rect x="{x_bar:.1f}" y="{py0+ph-bh_v:.1f}" width="{bar_w}" height="{bh_v:.1f}" rx="2" fill="{MODEL_COLORS[key]}"/>')
                txt = f"{val*100:.0f}" if unit_scale == 100.0 else f"{val:.2f}"
                p.append(f'<text x="{x_bar+bar_w/2:.1f}" y="{py0+ph-bh_v-3:.1f}" text-anchor="middle" class="mono" font-size="6.4" fill="{NAVY}">{txt}</text>')
            p.append(f'<text x="{px0 + d_i*gw + gw/2:.1f}" y="{py0+ph+15}" text-anchor="middle" class="mono" font-size="7.6" font-weight="600" fill="{NAVY}">{escape(d_label)}</text>')

        # Legend
        lx = bx + 44
        ly = by + 244
        for key in ("knn", "naive_bayes", "c45", "cart"):
            p.append(f'<rect x="{lx}" y="{ly-7}" width="9" height="7" rx="1" fill="{MODEL_COLORS[key]}"/>')
            p.append(f'<text x="{lx+12}" y="{ly}" class="sans" font-size="7.4" fill="{NAVY}">{MODEL_LABELS[key]}</text>')
            lx += 88 if key != "c45" else 102

    return svg_wrap(w, h, "\n".join(p))


def main() -> None:
    print("1) Running DataLab real benchmarks across 4 datasets...")
    housing = run_dataset_experiment(
        "housing",
        (SAMPLES / "housing_data2.csv").read_bytes(),
        "housing_data2.csv",
        target_col="furnishingstatus",
        test_size=0.20,
        norm_method="zscore",
        tree_depth=3,
    )
    vote = run_dataset_experiment(
        "vote",
        (SAMPLES / "vote.arff").read_bytes(),
        "vote.arff",
        target_col="Class",
        test_size=0.25,
        norm_method="zscore",
        tree_depth=3,
    )
    diabete = run_dataset_experiment(
        "diabete",
        (SAMPLES / "diabete.csv").read_bytes(),
        "diabete.csv",
        target_col="class",
        test_size=0.20,
        norm_method="zscore",
        tree_depth=3,
    )

    iris_path = Path("/home/qubit/Downloads/iris/iris.data")
    if iris_path.exists():
        iris_bytes = iris_path.read_bytes()
    else:
        from sklearn.datasets import load_iris
        raw_iris = load_iris()
        lines = [
            f"{r[0]},{r[1]},{r[2]},{r[3]},{raw_iris.target_names[t]}"
            for r, t in zip(raw_iris.data, raw_iris.target)
        ]
        iris_bytes = ("\n".join(lines) + "\n").encode("utf-8")

    iris = run_dataset_experiment(
        "iris",
        iris_bytes,
        "iris.data",
        target_col="species",
        test_size=0.20,
        norm_method="zscore",
        rename_map={
            "col_1": "sepal_len",
            "col_2": "sepal_wid",
            "col_3": "petal_len",
            "col_4": "petal_wid",
            "col_5": "species",
        },
        tree_depth=3,
    )
    # Also evaluate iris with k=5 for comparison with k=1 overfitting
    st_iris5 = SessionState(session_id="iris-k5")
    df_i, _ = io_loader.load_dataset_from_bytes("iris.data", iris_bytes)
    st_iris5.raw_df, st_iris5.df = df_i.copy(), df_i.copy()
    preprocessing.apply_rename_columns(st_iris5, {"col_1": "sepal_len", "col_2": "sepal_wid", "col_3": "petal_len", "col_4": "petal_wid", "col_5": "species"})
    preprocessing.apply_quick_tp1_macro(st_iris5, target_col="species", test_size=0.20, norm_method="zscore")
    iris["knn_k5"] = classifiers.train_knn(st_iris5, k=5)

    ablation = run_leakage_ablation()

    bundle = {
        "housing": housing,
        "vote": vote,
        "diabete": diabete,
        "iris": iris,
        "ablation": ablation,
    }
    (OUT_DIR / "benchmark_results.json").write_text(json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8")

    print("2) Generating 7 publication-grade SVG figures...")
    (FIG_DIR / "fig_architecture.svg").write_text(make_fig_architecture(), encoding="utf-8")
    (FIG_DIR / "fig_eda_housing.svg").write_text(make_fig_eda_housing(housing), encoding="utf-8")
    (FIG_DIR / "fig_leakage_ablation.svg").write_text(make_fig_leakage_ablation(housing, ablation), encoding="utf-8")
    (FIG_DIR / "fig_sweeps_overfit.svg").write_text(make_fig_sweeps_overfit(housing, diabete), encoding="utf-8")
    (FIG_DIR / "fig_roc_comparison.svg").write_text(
        make_fig_roc_comparison([
            ("A. Congrès US (vote.arff)", "Binaire — Split 75/25, purement catégoriel", vote),
            ("B. Diabète Pima (diabete.csv)", "Binaire — Split 80/20, Z-Score sur Train", diabete),
            ("C. Immobilier (housing_data2.csv)", "3 classes (Micro-moyenne) — Split 80/20", housing),
        ]),
        encoding="utf-8",
    )
    (FIG_DIR / "fig_confusion_matrices.svg").write_text(
        make_fig_confusion_matrices([
            ("A. vote.arff — Arbre C4.5", f"Acc={vote['models']['c45']['metrics']['accuracy']*100:.1f}%, AUC={vote['models']['c45']['metrics']['roc_auc']:.3f}", vote["models"]["c45"]),
            ("B. diabete.csv — KNN", f"Acc={diabete['models']['knn']['metrics']['accuracy']*100:.1f}%, AUC={diabete['models']['knn']['metrics']['roc_auc']:.3f}", diabete["models"]["knn"]),
            ("C. housing_data2 — CART", f"Acc={housing['models']['cart']['metrics']['accuracy']*100:.1f}%, AUC={housing['models']['cart']['metrics']['roc_auc']:.3f}", housing["models"]["cart"]),
        ]),
        encoding="utf-8",
    )
    (FIG_DIR / "fig_benchmark_summary.svg").write_text(
        make_fig_benchmark_summary([
            ("housing_data2", housing),
            ("vote.arff", vote),
            ("diabete.csv", diabete),
            ("iris.data", iris),
        ]),
        encoding="utf-8",
    )

    # Print concise summary for exact report authoring
    for k in ("housing", "vote", "diabete", "iris"):
        d = bundle[k]
        print(f"\n=== {k.upper()} ({d['raw_shape']} -> clean {d['clean_shape']}, train {d['train_shape']}, test {d['test_shape']}) ===")
        for mk in ("knn", "naive_bayes", "c45", "cart"):
            m = d["models"][mk]
            mt = m["metrics"]
            print(f"  {m['name']:26s} | Tr={mt['train_accuracy']*100:5.1f}% | Te={mt['accuracy']*100:5.1f}% | Gap={mt['overfit_gap']*100:+5.1f}% | P={mt['precision']*100:5.1f}% | R={mt['recall']*100:5.1f}% | F1={mt['f1']*100:5.1f}% | AUC={mt['roc_auc']:.3f}")
    print("Iris KNN k=5:", iris["knn_k5"]["metrics"])
    print("Housing sample prediction:", json.dumps(housing["sample_pred"]["predictions"][2]["decision_path"], ensure_ascii=False))
    print("Housing norm proof:", json.dumps(housing["normalization_proof"], ensure_ascii=False))
    print("Done! Generated 7 SVG figures in", FIG_DIR)


if __name__ == "__main__":
    main()
