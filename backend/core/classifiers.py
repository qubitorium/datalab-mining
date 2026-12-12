"""Classification algorithms (KNN, Naive Bayes, Decision Tree C4.5 & CART), 2D/3D PCA projection, evaluation & batch prediction."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.decomposition import PCA
from sklearn.metrics import (
    accuracy_score,
    auc,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_curve,
)
from sklearn.model_selection import KFold, cross_val_score
from sklearn.naive_bayes import BernoulliNB, GaussianNB, MultinomialNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import label_binarize
from sklearn.tree import DecisionTreeClassifier

from . import io_loader
from .preprocessing import transform_single_row
from .state import SessionState


def validate_ready_for_training(state: SessionState) -> None:
    """Ensure the pipeline is split, imputed, and fully numeric before fitting models."""
    if state.df is None:
        raise ValueError("Aucun jeu de données importé (Étape 01).")
    if not state.split_locked or state.X_train is None or state.X_test is None:
        raise ValueError(
            "La séparation Train / Test n'est pas encore verrouillée (Étape 03 — Phase B)."
        )
    if state.X_train.isna().sum().sum() > 0 or state.X_test.isna().sum().sum() > 0:
        raise ValueError(
            "Des valeurs manquantes (NaN) subsistent dans Train ou Test. "
            "Appliquez le traitement des valeurs manquantes à l'Étape 03."
        )
    non_num = [
        c for c in state.X_train.columns
        if not pd.api.types.is_numeric_dtype(state.X_train[c])
    ]
    if non_num:
        raise ValueError(
            f"Attribut(s) catégoriel(s) non encodé(s) : {', '.join(non_num)}. "
            "Appliquez l'encodage à l'Étape 03 avant de lancer la classification."
        )


def _downsample_roc(fpr: np.ndarray, tpr: np.ndarray, max_points: int = 120) -> list[dict[str, float]]:
    if len(fpr) > max_points:
        idx = np.unique(np.linspace(0, len(fpr) - 1, max_points, dtype=int))
        fpr = fpr[idx]
        tpr = tpr[idx]
    out: list[dict[str, float]] = []
    for f, t in zip(fpr, tpr):
        fv = float(f) if np.isfinite(f) else 0.0
        tv = float(t) if np.isfinite(t) else 0.0
        out.append({"fpr": round(fv, 4), "tpr": round(tv, 4)})
    return out


def evaluate_classifier(
    model: Any,
    X_train: pd.DataFrame,
    y_train: pd.Series,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    class_names: list[str],
) -> dict[str, Any]:
    """Compute full classification metrics (Train & Test), raw/normalized confusion matrix, and ROC/AUC."""
    y_pred = model.predict(X_test)
    y_train_pred = model.predict(X_train)
    labels_idx = list(range(len(class_names)))

    acc = float(accuracy_score(y_test, y_pred))
    prec = float(precision_score(y_test, y_pred, average="weighted", zero_division=0))
    rec = float(recall_score(y_test, y_pred, average="weighted", zero_division=0))
    f1 = float(f1_score(y_test, y_pred, average="weighted", zero_division=0))

    train_acc = float(accuracy_score(y_train, y_train_pred))
    train_f1 = float(f1_score(y_train, y_train_pred, average="weighted", zero_division=0))
    overfit_gap = float(train_acc - acc)

    cm_raw = confusion_matrix(y_test, y_pred, labels=labels_idx)
    row_sums = cm_raw.sum(axis=1, keepdims=True)
    cm_norm = np.divide(cm_raw, row_sums, out=np.zeros_like(cm_raw, dtype=float), where=row_sums != 0)

    rep = classification_report(
        y_test, y_pred, labels=labels_idx, target_names=class_names, output_dict=True, zero_division=0
    )
    per_class = [
        {
            "class": cls_name,
            "precision": round(float(rep[cls_name]["precision"]), 4),
            "recall": round(float(rep[cls_name]["recall"]), 4),
            "f1": round(float(rep[cls_name]["f1-score"]), 4),
            "support": int(rep[cls_name]["support"]),
        }
        for cls_name in class_names
        if cls_name in rep
    ]

    roc_data: dict[str, Any] = {"auc": None, "mode": None, "curve": [], "per_class": []}
    if hasattr(model, "predict_proba"):
        y_score = model.predict_proba(X_test)
        if y_score.shape[1] == 2 and len(class_names) == 2 and len(np.unique(y_test)) == 2:
            fpr, tpr, _ = roc_curve(y_test, y_score[:, 1])
            roc_auc = float(auc(fpr, tpr))
            if np.isfinite(roc_auc):
                roc_data = {
                    "auc": round(roc_auc, 4),
                    "mode": "binary",
                    "curve": _downsample_roc(fpr, tpr),
                    "per_class": [],
                }
        elif y_score.shape[1] >= 2:
            y_bin = label_binarize(y_test, classes=labels_idx)
            if y_bin.shape[1] == y_score.shape[1] and 0 < y_bin.sum() < y_bin.size:
                fpr, tpr, _ = roc_curve(y_bin.ravel(), y_score.ravel())
                roc_auc = float(auc(fpr, tpr))
                per_class_roc = []
                for idx, cname in enumerate(class_names):
                    if 0 < y_bin[:, idx].sum() < len(y_bin):
                        f_c, t_c, _ = roc_curve(y_bin[:, idx], y_score[:, idx])
                        c_auc = float(auc(f_c, t_c))
                        if np.isfinite(c_auc):
                            per_class_roc.append({
                                "class": cname,
                                "auc": round(c_auc, 4),
                                "curve": _downsample_roc(f_c, t_c, max_points=60),
                            })
                if np.isfinite(roc_auc):
                    roc_data = {
                        "auc": round(roc_auc, 4),
                        "mode": "micro_average",
                        "curve": _downsample_roc(fpr, tpr),
                        "per_class": per_class_roc,
                    }

    return {
        "metrics": {
            "accuracy": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "roc_auc": roc_data["auc"],
            "train_accuracy": round(train_acc, 4),
            "train_f1": round(train_f1, 4),
            "overfit_gap": round(overfit_gap, 4),
        },
        "per_class": per_class,
        "confusion_matrix": {
            "labels": class_names,
            "raw": cm_raw.tolist(),
            "normalized": [[round(float(v), 4) for v in row] for row in cm_norm],
        },
        "roc": roc_data,
    }


# ==============================================================================
# 1. KNN
# ==============================================================================


def knn_sweep(
    state: SessionState,
    k_max: int = 20,
    cv: int = 5,
    metric: str = "euclidean",
    weights: str = "uniform",
) -> dict[str, Any]:
    """Run cross-validated accuracy sweep over k on X_train ONLY (plus Train accuracy for overfit diagnostic)."""
    validate_ready_for_training(state)
    X_tr, y_tr = state.X_train, state.y_train
    class_names = [str(c) for c in state.pipeline["target_encoder"].classes_]

    min_class_count = int(y_tr.value_counts().min())
    if min_class_count < 2:
        safe_cv = max(2, min(cv, len(X_tr)))
        cv_splitter: Any = KFold(n_splits=safe_cv, shuffle=True, random_state=state.random_state)
    else:
        safe_cv = max(2, min(cv, min_class_count))
        cv_splitter = safe_cv
    fold_train_size = int(len(X_tr) * (safe_cv - 1) / safe_cv)
    safe_k_max = max(1, min(k_max, fold_train_size - 1))

    points: list[dict[str, Any]] = []
    for k in range(1, safe_k_max + 1):
        clf = KNeighborsClassifier(n_neighbors=k, metric=metric, weights=weights)
        scores = cross_val_score(clf, X_tr, y_tr, cv=cv_splitter, scoring="accuracy")
        clf.fit(X_tr, y_tr)
        train_acc = float(accuracy_score(y_tr, clf.predict(X_tr)))
        points.append({
            "k": k,
            "accuracy": round(float(scores.mean()), 4),
            "train_accuracy": round(train_acc, 4),
            "std": round(float(scores.std()), 4),
        })

    is_binary = len(class_names) == 2
    best_acc = max(p["accuracy"] for p in points)
    candidates = [p for p in points if p["accuracy"] == best_acc]
    if is_binary:
        odd_candidates = [p for p in candidates if p["k"] % 2 == 1]
        best_point = odd_candidates[0] if odd_candidates else candidates[0]
    else:
        best_point = candidates[0]

    res = {
        "cv": safe_cv,
        "metric": metric,
        "weights": weights,
        "is_binary": is_binary,
        "odd_k_hint": (
            "Classification binaire (2 classes) : un k impair est recommandé pour éviter les égalités de vote."
            if is_binary
            else f"Classification à {len(class_names)} classes : pas d'obligation stricte de parité sur k."
        ),
        "best_k": best_point["k"],
        "best_accuracy": best_point["accuracy"],
        "points": points,
    }
    state.last_sweeps["knn"] = res
    return res


def train_knn(
    state: SessionState,
    k: int = 5,
    metric: str = "euclidean",
    weights: str = "uniform",
) -> dict[str, Any]:
    validate_ready_for_training(state)
    X_tr, X_te = state.X_train, state.X_test
    y_tr, y_te = state.y_train, state.y_test
    class_names = [str(c) for c in state.pipeline["target_encoder"].classes_]

    if k < 1 or k > len(X_tr):
        raise ValueError(f"k doit être compris entre 1 et {len(X_tr)}.")

    warnings: list[str] = []
    if not state.pipeline.get("normalization_applied") and len(state.pipeline.get("numeric_non_encoded_cols", [])) > 1:
        warnings.append(
            "Rappel TP1 : les attributs numériques ne sont pas normalisés. "
            "KNN étant basé sur les distances, la normalisation améliore généralement la cohérence."
        )

    model = KNeighborsClassifier(n_neighbors=k, metric=metric, weights=weights)
    model.fit(X_tr, y_tr)
    eval_res = evaluate_classifier(model, X_tr, y_tr, X_te, y_te, class_names)

    payload = {
        "key": "knn",
        "name": f"KNN (k={k})",
        "algorithm": "KNN",
        "params": {"k": k, "metric": metric, "weights": weights},
        "warnings": warnings,
        **eval_res,
    }
    state.trained_models["knn"] = {"model": model, "summary": payload}
    return payload


# ==============================================================================
# 2. NAIVE BAYES
# ==============================================================================


def train_naive_bayes(state: SessionState, variant: str = "gaussian") -> dict[str, Any]:
    validate_ready_for_training(state)
    X_tr, X_te = state.X_train, state.X_test
    y_tr, y_te = state.y_train, state.y_test
    class_names = [str(c) for c in state.pipeline["target_encoder"].classes_]

    warnings: list[str] = []
    X_te_eval = X_te
    if variant == "gaussian":
        model = GaussianNB()
        label = "Naïve Bayes (GaussianNB)"
    elif variant == "multinomial":
        if float(X_tr.min().min()) < 0:
            raise ValueError(
                "MultinomialNB exige des valeurs positives (>= 0) dans l'ensemble d'entraînement. "
                "Or vos données Train contiennent des valeurs négatives (souvent après une normalisation Z-Score). "
                "Utilisez GaussianNB ou la normalisation Min-Max."
            )
        if float(X_te.min().min()) < 0:
            X_te_eval = X_te.clip(lower=0.0)
            warnings.append(
                "Quelques valeurs Test hors-plage Min-Max (< 0) ont été bornées à 0 pour l'évaluation MultinomialNB."
            )
        model = MultinomialNB()
        label = "Naïve Bayes (MultinomialNB)"
    elif variant == "bernoulli":
        model = BernoulliNB()
        label = "Naïve Bayes (BernoulliNB)"
    else:
        raise ValueError(f"Variante Naïve Bayes inconnue : '{variant}'.")

    model.fit(X_tr, y_tr)
    eval_res = evaluate_classifier(model, X_tr, y_tr, X_te_eval, y_te, class_names)

    payload = {
        "key": "naive_bayes",
        "name": label,
        "algorithm": "Naïve Bayes",
        "params": {"variant": variant},
        "warnings": warnings,
        **eval_res,
    }
    state.trained_models["naive_bayes"] = {"model": model, "summary": payload}
    return payload


# ==============================================================================
# 3. DECISION TREES — C4.5 (entropy) & CART (gini)
# ==============================================================================


def _node_class_counts(tree: Any, node_id: int) -> list[int]:
    """Convert sklearn tree.value (proportions in sklearn>=1.4 or counts in older versions) to integer counts."""
    raw = tree.value[node_id][0]
    n_samples = int(tree.n_node_samples[node_id])
    total = float(np.sum(raw))
    if n_samples > 0 and total <= 1.0 + 1e-6:
        return [int(round(float(x) * n_samples)) for x in raw]
    return [int(round(float(x))) for x in raw]


def _serialize_tree(
    tree_clf: DecisionTreeClassifier,
    feature_names: list[str],
    class_names: list[str],
    criterion_label: str,
) -> dict[str, Any]:
    """Serialize a fitted sklearn DecisionTreeClassifier into a clean JSON tree for SVG rendering."""
    tree = tree_clf.tree_

    def _build_node(node_id: int) -> dict[str, Any]:
        is_leaf = bool(tree.children_left[node_id] == tree.children_right[node_id])
        counts = _node_class_counts(tree, node_id)
        pred_idx = int(np.argmax(counts))
        pred_class = class_names[pred_idx] if pred_idx < len(class_names) else str(pred_idx)
        node: dict[str, Any] = {
            "id": int(node_id),
            "is_leaf": is_leaf,
            "samples": int(tree.n_node_samples[node_id]),
            "impurity": round(float(tree.impurity[node_id]), 4),
            "criterion": criterion_label,
            "counts": counts,
            "predicted_class": pred_class,
        }
        if not is_leaf:
            feat_idx = int(tree.feature[node_id])
            node["feature"] = feature_names[feat_idx] if feat_idx < len(feature_names) else f"f_{feat_idx}"
            node["threshold"] = round(float(tree.threshold[node_id]), 4)
            node["left"] = _build_node(int(tree.children_left[node_id]))
            node["right"] = _build_node(int(tree.children_right[node_id]))
        return node

    return _build_node(0)


def tree_depth_sweep(state: SessionState, algorithm: str = "c45") -> dict[str, Any]:
    """Evaluate Train & Test metrics across tree depths 1..max_possible_depth (matching tp3.ipynb)."""
    validate_ready_for_training(state)
    X_tr, X_te = state.X_train, state.X_test
    y_tr, y_te = state.y_train, state.y_test

    criterion = "entropy" if algorithm == "c45" else "gini"
    full_tree = DecisionTreeClassifier(criterion=criterion, random_state=state.random_state)
    full_tree.fit(X_tr, y_tr)
    max_possible_depth = max(1, int(full_tree.get_depth()))
    sweep_limit = min(max_possible_depth, 20)

    points: list[dict[str, Any]] = []
    for depth in range(1, sweep_limit + 1):
        clf = DecisionTreeClassifier(criterion=criterion, max_depth=depth, random_state=state.random_state)
        clf.fit(X_tr, y_tr)
        y_pred = clf.predict(X_te)
        y_tr_pred = clf.predict(X_tr)
        points.append({
            "depth": depth,
            "accuracy": round(float(accuracy_score(y_te, y_pred)), 4),
            "train_accuracy": round(float(accuracy_score(y_tr, y_tr_pred)), 4),
            "precision": round(float(precision_score(y_te, y_pred, average="weighted", zero_division=0)), 4),
            "recall": round(float(recall_score(y_te, y_pred, average="weighted", zero_division=0)), 4),
            "f1": round(float(f1_score(y_te, y_pred, average="weighted", zero_division=0)), 4),
        })

    best_point = max(points, key=lambda p: p["accuracy"])
    res = {
        "algorithm": algorithm,
        "criterion": criterion,
        "max_possible_depth": max_possible_depth,
        "best_depth": best_point["depth"],
        "best_accuracy": best_point["accuracy"],
        "points": points,
    }
    state.last_sweeps[algorithm] = res
    return res


def train_tree(
    state: SessionState,
    algorithm: str = "c45",
    max_depth: int = 3,
    min_samples_split: int = 2,
) -> dict[str, Any]:
    validate_ready_for_training(state)
    X_tr, X_te = state.X_train, state.X_test
    y_tr, y_te = state.y_train, state.y_test
    class_names = [str(c) for c in state.pipeline["target_encoder"].classes_]

    if algorithm not in ("c45", "cart"):
        raise ValueError("Algorithme d'arbre invalide (attendu : 'c45' ou 'cart').")

    criterion = "entropy" if algorithm == "c45" else "gini"
    algo_title = "C4.5" if algorithm == "c45" else "CART"

    depth_param = None if max_depth <= 0 else int(max_depth)
    model = DecisionTreeClassifier(
        criterion=criterion,
        max_depth=depth_param,
        min_samples_split=max(2, int(min_samples_split)),
        random_state=state.random_state,
    )
    model.fit(X_tr, y_tr)
    eval_res = evaluate_classifier(model, X_tr, y_tr, X_te, y_te, class_names)

    feature_names = list(X_tr.columns)
    tree_json = _serialize_tree(model, feature_names, class_names, criterion)
    importances = sorted(
        [
            {"feature": col, "importance": round(float(imp), 4)}
            for col, imp in zip(feature_names, model.feature_importances_)
            if imp > 0
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )

    payload = {
        "key": algorithm,
        "name": f"Arbre {algo_title} (prof={model.get_depth()})",
        "algorithm": algo_title,
        "params": {
            "criterion": criterion,
            "max_depth": int(model.get_depth()),
            "n_leaves": int(model.get_n_leaves()),
            "min_samples_split": max(2, int(min_samples_split)),
        },
        "tree": tree_json,
        "feature_importances": importances,
        "warnings": [],
        **eval_res,
    }
    state.trained_models[algorithm] = {"model": model, "summary": payload}
    return payload


def get_comparison(state: SessionState) -> dict[str, Any]:
    """Return comparative metrics across all trained models."""
    items = []
    for key in ("knn", "naive_bayes", "c45", "cart"):
        if key in state.trained_models:
            s = state.trained_models[key]["summary"]
            items.append({
                "key": key,
                "name": s["name"],
                "algorithm": s["algorithm"],
                **s["metrics"],
            })
    best_key = max(items, key=lambda x: x["accuracy"])["key"] if items else None
    return {"models": items, "best_key": best_key}


# ==============================================================================
# 4. 2D DECISION BOUNDARIES & 3D PCA LATENT PROJECTION (Fit on Train ONLY)
# ==============================================================================


def compute_pca_projection(
    state: SessionState,
    model_key: str,
    grid_res: int = 56,
) -> dict[str, Any]:
    """Fit PCA(3) strictly on X_train, project Train/Test, and compute 2D decision boundary grid."""
    validate_ready_for_training(state)
    if model_key not in state.trained_models:
        raise ValueError(f"Le modèle '{model_key}' n'est pas entraîné.")

    X_tr = state.X_train.astype(float)
    X_te = state.X_test.astype(float)
    y_tr = state.y_train
    y_te = state.y_test
    class_names = [str(c) for c in state.pipeline["target_encoder"].classes_]
    clf = state.trained_models[model_key]["model"]

    n_features = X_tr.shape[1]
    n_comp = min(3, n_features, len(X_tr))
    if n_comp < 2:
        raise ValueError("La projection 2D/3D nécessite au moins 2 attributs numériques après encodage.")

    pca3 = PCA(n_components=n_comp, random_state=state.random_state)
    Z_tr_raw = pca3.fit_transform(X_tr.to_numpy())
    Z_te_raw = pca3.transform(X_te.to_numpy())

    # Pad to 3D if only 2 features exist
    def _pad3(arr: np.ndarray) -> np.ndarray:
        if arr.shape[1] == 3:
            return arr
        return np.hstack([arr, np.zeros((arr.shape[0], 1))])

    Z_tr = _pad3(Z_tr_raw)
    Z_te = _pad3(Z_te_raw)

    evr = [
        round(float(v * 100.0), 2) if np.isfinite(v) else 0.0
        for v in pca3.explained_variance_ratio_
    ]
    while len(evr) < 3:
        evr.append(0.0)

    # Predictions on actual Test set in full feature space
    y_te_pred = clf.predict(X_te)
    if hasattr(clf, "predict_proba"):
        te_probs = np.max(clf.predict_proba(X_te), axis=1)
    else:
        te_probs = np.ones(len(X_te))

    # Build 2D decision boundary grid over PC1 x PC2
    all_x = np.concatenate([Z_tr[:, 0], Z_te[:, 0]])
    all_y = np.concatenate([Z_tr[:, 1], Z_te[:, 1]])
    x_span = float(all_x.max() - all_x.min()) or 1.0
    y_span = float(all_y.max() - all_y.min()) or 1.0
    x_min, x_max = float(all_x.min() - 0.12 * x_span), float(all_x.max() + 0.12 * x_span)
    y_min, y_max = float(all_y.min() - 0.12 * y_span), float(all_y.max() + 0.12 * y_span)

    grid_res = max(24, min(grid_res, 80))
    xs = np.linspace(x_min, x_max, grid_res)
    ys = np.linspace(y_min, y_max, grid_res)
    xx, yy = np.meshgrid(xs, ys)
    grid_2d = np.c_[xx.ravel(), yy.ravel()]

    # Project 2D mesh back to full feature space using the EXACT SAME pca3 basis (PC3=0)
    # so eigenvector signs always match the plotted points, or use a non-negative 2D twin for MultinomialNB.
    grid_for_inv = np.c_[grid_2d, np.zeros(len(grid_2d))] if n_comp == 3 else grid_2d
    grid_high_dim = pca3.inverse_transform(grid_for_inv)

    use_twin = isinstance(clf, MultinomialNB) and float(grid_high_dim.min()) < 0
    if not use_twin:
        grid_df = pd.DataFrame(grid_high_dim, columns=X_tr.columns)
        grid_preds = clf.predict(grid_df)
        grid_confs = np.max(clf.predict_proba(grid_df), axis=1) if hasattr(clf, "predict_proba") else np.ones(len(grid_df))
    else:
        twin = clone(clf)
        origin_shift = np.array([x_min, y_min], dtype=float)
        twin_X_pos = np.maximum(0.0, Z_tr[:, :2] - origin_shift)
        grid_pos = np.maximum(0.0, grid_2d - origin_shift)
        twin.fit(twin_X_pos, y_tr)
        grid_preds = twin.predict(grid_pos)
        grid_confs = (
            np.max(twin.predict_proba(grid_pos), axis=1)
            if hasattr(twin, "predict_proba")
            else np.ones(len(grid_pos))
        )

    points_test = []
    for i in range(len(Z_te)):
        t_idx = int(y_te.iloc[i])
        p_idx = int(y_te_pred[i])
        points_test.append({
            "x": round(float(Z_te[i, 0]), 4),
            "y": round(float(Z_te[i, 1]), 4),
            "z": round(float(Z_te[i, 2]), 4),
            "true_idx": t_idx,
            "pred_idx": p_idx,
            "true_label": class_names[t_idx],
            "pred_label": class_names[p_idx],
            "correct": bool(t_idx == p_idx),
            "confidence": round(float(te_probs[i]), 3),
        })

    # Sample Train points cleanly (up to 300) for clean rendering
    tr_indices = np.arange(len(Z_tr))
    if len(tr_indices) > 300:
        tr_indices = np.linspace(0, len(Z_tr) - 1, 300, dtype=int)
    points_train = []
    for idx in tr_indices:
        t_idx = int(y_tr.iloc[idx])
        points_train.append({
            "x": round(float(Z_tr[idx, 0]), 4),
            "y": round(float(Z_tr[idx, 1]), 4),
            "z": round(float(Z_tr[idx, 2]), 4),
            "true_idx": t_idx,
            "true_label": class_names[t_idx],
        })

    return {
        "model_key": model_key,
        "model_name": state.trained_models[model_key]["summary"]["name"],
        "classes": class_names,
        "explained_variance": evr,
        "grid": {
            "res": grid_res,
            "x_min": round(x_min, 4),
            "x_max": round(x_max, 4),
            "y_min": round(y_min, 4),
            "y_max": round(y_max, 4),
            "cells": [int(v) for v in grid_preds],
            "confidences": [round(float(c), 3) for c in grid_confs],
        },
        "points_test": points_test,
        "points_train": points_train,
    }


# ==============================================================================
# 5. PREDICTION (SINGLE & BATCH)
# ==============================================================================


def extract_decision_path(
    model: DecisionTreeClassifier,
    X_row: pd.DataFrame,
    feature_names: list[str],
    class_names: list[str],
) -> list[dict[str, Any]]:
    """Extract human-readable decision rules traversed for a single sample."""
    tree = model.tree_
    node_indicator = model.decision_path(X_row)
    node_indices = node_indicator.indices[node_indicator.indptr[0]:node_indicator.indptr[1]]
    values = X_row.iloc[0].to_dict()

    steps: list[dict[str, Any]] = []
    for nid in node_indices:
        if tree.children_left[nid] == tree.children_right[nid]:
            counts = _node_class_counts(tree, nid)
            pred_idx = int(np.argmax(counts))
            steps.append({
                "is_leaf": True,
                "samples": int(tree.n_node_samples[nid]),
                "predicted_class": class_names[pred_idx],
                "counts": counts,
            })
        else:
            feat_idx = int(tree.feature[nid])
            fname = feature_names[feat_idx]
            thresh = float(tree.threshold[nid])
            val = float(values[fname])
            direction = "<=" if val <= thresh else ">"
            steps.append({
                "is_leaf": False,
                "feature": fname,
                "value": round(val, 4),
                "operator": direction,
                "threshold": round(thresh, 4),
                "samples": int(tree.n_node_samples[nid]),
            })
    return steps


def predict_new_observation(
    state: SessionState,
    raw_inputs: dict[str, Any],
    model_key: str = "all",
) -> dict[str, Any]:
    """Transform raw user inputs via the Train-fitted pipeline and run prediction(s)."""
    if not state.trained_models:
        raise ValueError("Aucun modèle entraîné. Entraînez au moins un modèle à l'Étape 04.")

    X_row, warnings = transform_single_row(state, raw_inputs)
    te = state.pipeline["target_encoder"]
    class_names = [str(c) for c in te.classes_]
    feature_names = list(X_row.columns)

    keys_to_run = (
        [k for k in ("knn", "naive_bayes", "c45", "cart") if k in state.trained_models]
        if model_key == "all"
        else [model_key]
    )

    predictions: list[dict[str, Any]] = []
    for key in keys_to_run:
        if key not in state.trained_models:
            raise ValueError(f"Le modèle '{key}' n'a pas encore été entraîné.")
        bundle = state.trained_models[key]
        clf = bundle["model"]
        summary = bundle["summary"]
        X_in = X_row.clip(lower=0.0) if isinstance(clf, MultinomialNB) else X_row
        pred_idx = int(clf.predict(X_in)[0])
        pred_label = str(te.inverse_transform([pred_idx])[0])

        probs: list[dict[str, Any]] = []
        if hasattr(clf, "predict_proba"):
            raw_probs = clf.predict_proba(X_in)[0]
            for idx, cname in enumerate(class_names):
                p = float(raw_probs[idx]) if idx < len(raw_probs) else 0.0
                probs.append({"class": cname, "probability": round(p, 4)})
            probs.sort(key=lambda x: x["probability"], reverse=True)

        decision_path = None
        if key in ("c45", "cart"):
            decision_path = extract_decision_path(clf, X_row, feature_names, class_names)

        predictions.append({
            "key": key,
            "name": summary["name"],
            "algorithm": summary["algorithm"],
            "predicted_class": pred_label,
            "probabilities": probs,
            "decision_path": decision_path,
            "model_accuracy": summary["metrics"]["accuracy"],
        })

    return {
        "predictions": predictions,
        "transformed_row": {col: round(float(X_row.iloc[0][col]), 4) for col in X_row.columns},
        "warnings": warnings,
    }


def predict_batch_file(
    state: SessionState,
    filename: str,
    raw_bytes: bytes,
    model_key: str,
) -> dict[str, Any]:
    """Run batch predictions over an uploaded file using the Train-fitted preprocessing pipeline."""
    if model_key not in state.trained_models:
        raise ValueError(f"Le modèle '{model_key}' n'est pas entraîné.")

    df_raw, load_meta = io_loader.load_dataset_from_bytes(filename, raw_bytes)
    if len(df_raw) > 5000:
        df_raw = df_raw.head(5000)

    # Drop target column if present in the batch file
    df_in = df_raw.drop(columns=[state.target_col]) if state.target_col and state.target_col in df_raw.columns else df_raw.copy()

    bundle = state.trained_models[model_key]
    clf = bundle["model"]
    te = state.pipeline["target_encoder"]

    transformed_rows: list[pd.DataFrame] = []
    row_warnings: list[str] = []
    for _, row in df_in.iterrows():
        raw_dict = {col: (None if pd.isna(row[col]) else row[col]) for col in df_in.columns}
        xr, w = transform_single_row(state, raw_dict)
        transformed_rows.append(xr)
        if w and len(row_warnings) < 5:
            row_warnings.extend(w)

    X_batch = pd.concat(transformed_rows, ignore_index=True)
    X_batch_in = X_batch.clip(lower=0.0) if isinstance(clf, MultinomialNB) else X_batch
    pred_indices = clf.predict(X_batch_in)
    pred_labels = te.inverse_transform(pred_indices)

    if hasattr(clf, "predict_proba"):
        confs = np.max(clf.predict_proba(X_batch_in), axis=1)
    else:
        confs = np.ones(len(X_batch))

    out_df = df_raw.copy()
    out_df["prediction_datalab"] = pred_labels
    out_df["confiance"] = [round(float(c), 4) for c in confs]

    vc = pd.Series(pred_labels).value_counts()
    class_counts = [{"class": str(k), "count": int(v)} for k, v in vc.items()]

    preview_rows = []
    for _, r in out_df.head(50).iterrows():
        preview_rows.append({
            str(c): (None if pd.isna(r[c]) else (float(r[c]) if isinstance(r[c], (np.floating,)) else (int(r[c]) if isinstance(r[c], (np.integer,)) else str(r[c]))))
            for c in out_df.columns
        })

    return {
        "model_name": bundle["summary"]["name"],
        "total_rows": int(len(out_df)),
        "columns": [str(c) for c in out_df.columns],
        "preview": preview_rows,
        "class_counts": class_counts,
        "csv_text": out_df.to_csv(index=False),
        "warnings": list(dict.fromkeys((load_meta.get("warnings") or []) + row_warnings))[:6],
    }
