"""Flask REST API & static frontend server for DataLab."""

from __future__ import annotations

import html as html_lib
import os
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, request, send_from_directory
from flask_cors import CORS

from core import classifiers, eda, io_loader, preprocessing
from core.state import SessionStore

BASE_DIR = Path(__file__).resolve().parent
SAMPLES_DIR = BASE_DIR / "samples"
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"

SAMPLE_CATALOG = [
    {
        "id": "housing_csv",
        "filename": "housing_data2.csv",
        "format": "CSV",
        "title": "Immobilier (TP1 / TP2 / TP3)",
        "description": "Dataset du cours avec guillemets, price_annuel colinéaire, doublons cachés et casse mixte.",
        "recommended_target": "furnishingstatus",
    },
    {
        "id": "housing_xlsx",
        "filename": "housing_data2.xlsx",
        "format": "XLSX",
        "title": "Immobilier (Excel Mono-feuille)",
        "description": "Version Excel à une seule feuille du jeu immobilier pour validation .xlsx.",
        "recommended_target": "furnishingstatus",
    },
    {
        "id": "vote_arff",
        "filename": "vote.arff",
        "format": "ARFF",
        "title": "Congrès US — Vote (ARFF)",
        "description": "Dataset catégoriel avec valeurs manquantes '?' et cible binaire democrat/republican.",
        "recommended_target": "Class",
    },
    {
        "id": "diabete_csv",
        "filename": "diabete.csv",
        "format": "CSV",
        "title": "Diabète Pima (CSV)",
        "description": "Attributs cliniques purement numériques avec cible binaire.",
        "recommended_target": "class",
    },
]

store = SessionStore()


def create_app() -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    def _sid() -> str:
        return request.headers.get("X-Session-Id") or request.args.get("session_id") or "default"

    def _json_error(msg: str, status: int = 400, code: str = "VALIDATION_ERROR") -> tuple[Response, int]:
        return jsonify({"error": msg, "code": code}), status

    @app.errorhandler(ValueError)
    def handle_value_error(err: ValueError):
        return _json_error(str(err), 400, "VALIDATION_ERROR")

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        return _json_error(f"Erreur interne du serveur : {err}", 500, "INTERNAL_ERROR")

    # ------------------------------------------------------------------
    # Health & Samples
    # ------------------------------------------------------------------
    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "datalab-flask"})

    @app.get("/api/samples")
    def list_samples():
        available = []
        for item in SAMPLE_CATALOG:
            fpath = SAMPLES_DIR / item["filename"]
            if fpath.exists():
                available.append({**item, "size_kb": round(fpath.stat().st_size / 1024.0, 1)})
        return jsonify({"samples": available})

    # ------------------------------------------------------------------
    # 01 — Dataset Import
    # ------------------------------------------------------------------
    @app.post("/api/dataset/upload")
    def upload_dataset():
        if "file" not in request.files:
            return _json_error("Aucun fichier envoyé dans la requête (champ 'file' attendu).")
        f = request.files["file"]
        if not f.filename:
            return _json_error("Nom de fichier vide.")
        raw_bytes = f.read()
        has_header = request.form.get("has_header", "auto")
        df, meta = io_loader.load_dataset_from_bytes(f.filename, raw_bytes, has_header=has_header)

        state = store.reset_session(_sid())
        state.dataset_name = meta["filename"]
        state.dataset_format = meta["format"]
        state.load_meta = meta
        state.raw_df = df.copy(deep=True)
        state.df = df.copy(deep=True)

        return jsonify({
            "message": f"Jeu de données '{meta['filename']}' ({meta['format']}) chargé : {df.shape[0]} lignes × {df.shape[1]} colonnes.",
            "overview": eda.get_overview(state),
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/dataset/load-sample")
    def load_sample():
        body = request.get_json(silent=True) or {}
        sample_id = body.get("sample_id")
        match = next((s for s in SAMPLE_CATALOG if s["id"] == sample_id), None)
        if not match:
            return _json_error(f"Jeu d'essai '{sample_id}' inconnu.")
        fpath = SAMPLES_DIR / match["filename"]
        if not fpath.exists():
            return _json_error(f"Fichier d'essai introuvable : {match['filename']}.")

        df, meta = io_loader.load_dataset_from_bytes(match["filename"], fpath.read_bytes())
        state = store.reset_session(_sid())
        state.dataset_name = meta["filename"]
        state.dataset_format = meta["format"]
        state.load_meta = {**meta, "recommended_target": match.get("recommended_target")}
        state.raw_df = df.copy(deep=True)
        state.df = df.copy(deep=True)

        return jsonify({
            "message": f"Jeu d'essai '{meta['filename']}' chargé ({df.shape[0]} × {df.shape[1]}).",
            "overview": eda.get_overview(state),
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.get("/api/pipeline/status")
    def pipeline_status():
        state = store.get(_sid())
        return jsonify(preprocessing.get_pipeline_status(state))

    # ------------------------------------------------------------------
    # 02 — Exploratory Data Analysis
    # ------------------------------------------------------------------
    @app.get("/api/eda/overview")
    def eda_overview():
        state = store.get(_sid())
        return jsonify(eda.get_overview(state))

    @app.get("/api/eda/rows")
    def eda_rows():
        state = store.get(_sid())
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 25))
        return jsonify(eda.get_rows(state, page=page, page_size=page_size))

    @app.get("/api/eda/distributions")
    def eda_distributions():
        state = store.get(_sid())
        return jsonify(eda.get_distributions(state))

    @app.get("/api/eda/correlation")
    def eda_correlation():
        state = store.get(_sid())
        threshold = float(request.args.get("threshold", 0.90))
        return jsonify(eda.get_correlation(state, threshold=threshold))

    @app.get("/api/eda/boxplots")
    def eda_boxplots():
        state = store.get(_sid())
        source = request.args.get("source", "current")
        return jsonify(eda.get_boxplots(state, source=source))

    # ------------------------------------------------------------------
    # 03 — Preprocessing (TP1 + Anti-Data-Leakage)
    # ------------------------------------------------------------------
    @app.post("/api/preprocess/rename-columns")
    def preprocess_rename_columns():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        res = preprocessing.apply_rename_columns(state, mapping=body.get("mapping", {}))
        return jsonify({
            **res,
            "overview": eda.get_overview(state),
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/preprocess/types")
    def preprocess_types():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        res = preprocessing.apply_type_conversion(
            state,
            column=body.get("column"),
            target_type=body.get("target_type", "auto"),
            strip_quotes=bool(body.get("strip_quotes", True)),
            decimal_comma=bool(body.get("decimal_comma", True)),
        )
        return jsonify({
            **res,
            "overview": eda.get_overview(state),
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/preprocess/drop-columns")
    def preprocess_drop_columns():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        res = preprocessing.apply_drop_columns(
            state,
            columns=body.get("columns"),
            mode=body.get("mode", "manual"),
            threshold=float(body.get("threshold", 0.90)),
        )
        return jsonify({
            **res,
            "overview": eda.get_overview(state),
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/preprocess/duplicates")
    def preprocess_duplicates():
        state = store.get(_sid())
        res = preprocessing.apply_drop_duplicates(state)
        return jsonify({
            **res,
            "overview": eda.get_overview(state),
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/preprocess/standardize-cat")
    def preprocess_standardize_cat():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        res = preprocessing.apply_standardize_categorical(
            state,
            columns=body.get("columns"),
            strip=bool(body.get("strip", True)),
            lower=bool(body.get("lower", True)),
            replacements=body.get("replacements"),
        )
        return jsonify({
            **res,
            "overview": eda.get_overview(state),
            "distributions": eda.get_distributions(state),
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/preprocess/split")
    def preprocess_split():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        target_col = body.get("target_col")
        if not target_col:
            return _json_error("Sélectionnez une variable cible (y) avant la séparation.")
        res = preprocessing.apply_split(
            state,
            target_col=target_col,
            test_size=float(body.get("test_size", 0.20)),
            stratify=bool(body.get("stratify", True)),
            random_state=int(body.get("random_state", 42)),
        )
        return jsonify({
            **res,
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/preprocess/missing")
    def preprocess_missing():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        res = preprocessing.apply_missing_values(
            state,
            num_strategy=body.get("num_strategy", "median"),
            cat_strategy=body.get("cat_strategy", "mode"),
        )
        return jsonify({
            **res,
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/preprocess/outliers")
    def preprocess_outliers():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        res = preprocessing.apply_outliers(
            state,
            columns=body.get("columns"),
            method=body.get("method", "iqr_clip"),
        )
        return jsonify({
            **res,
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/preprocess/encode")
    def preprocess_encode():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        res = preprocessing.apply_encoding(
            state,
            strategy_by_col=body.get("strategy_by_col"),
            default_strategy=body.get("default_strategy", "auto"),
        )
        return jsonify({
            **res,
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/preprocess/normalize")
    def preprocess_normalize():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        res = preprocessing.apply_normalization(
            state,
            method=body.get("method", "zscore"),
            columns=body.get("columns"),
            include_encoded=bool(body.get("include_encoded", False)),
        )
        return jsonify({
            **res,
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/preprocess/quick-macro")
    def preprocess_quick_macro():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        target_col = body.get("target_col")
        if not target_col:
            return _json_error("Sélectionnez une variable cible avant d'exécuter la macro TP1.")
        res = preprocessing.apply_quick_tp1_macro(
            state,
            target_col=target_col,
            test_size=float(body.get("test_size", 0.20)),
            norm_method=body.get("norm_method", "zscore"),
            stratify=bool(body.get("stratify", True)),
            random_state=int(body.get("random_state", 42)),
        )
        return jsonify({
            **res,
            "overview": eda.get_overview(state),
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/preprocess/undo")
    def preprocess_undo():
        state = store.get(_sid())
        ok = state.restore_last()
        if not ok:
            return _json_error("Aucune opération à annuler.")
        return jsonify({
            "message": "Dernière opération annulée.",
            "overview": eda.get_overview(state),
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/preprocess/reset")
    def preprocess_reset():
        state = store.get(_sid())
        if state.raw_df is None:
            return _json_error("Aucun jeu de données chargé.")
        state.reset_pipeline_state()
        return jsonify({
            "message": "Pipeline réinitialisé à l'état brut d'import.",
            "overview": eda.get_overview(state),
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.get("/api/preprocess/export")
    def preprocess_export():
        state = store.get(_sid())
        filename, csv_text = preprocessing.export_cleaned_csv(state)
        return Response(
            csv_text,
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    # ------------------------------------------------------------------
    # 04 & 05 — Classification & Evaluation
    # ------------------------------------------------------------------
    @app.post("/api/models/knn/sweep")
    def model_knn_sweep():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        res = classifiers.knn_sweep(
            state,
            k_max=int(body.get("k_max", 20)),
            cv=int(body.get("cv", 5)),
            metric=body.get("metric", "euclidean"),
            weights=body.get("weights", "uniform"),
        )
        return jsonify(res)

    @app.post("/api/models/knn/train")
    def model_knn_train():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        res = classifiers.train_knn(
            state,
            k=int(body.get("k", 5)),
            metric=body.get("metric", "euclidean"),
            weights=body.get("weights", "uniform"),
        )
        return jsonify({
            "model": res,
            "comparison": classifiers.get_comparison(state),
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/models/naive-bayes/train")
    def model_nb_train():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        res = classifiers.train_naive_bayes(state, variant=body.get("variant", "gaussian"))
        return jsonify({
            "model": res,
            "comparison": classifiers.get_comparison(state),
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.post("/api/models/tree/sweep")
    def model_tree_sweep():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        res = classifiers.tree_depth_sweep(state, algorithm=body.get("algorithm", "c45"))
        return jsonify(res)

    @app.post("/api/models/tree/train")
    def model_tree_train():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        res = classifiers.train_tree(
            state,
            algorithm=body.get("algorithm", "c45"),
            max_depth=int(body.get("max_depth", 3)),
            min_samples_split=int(body.get("min_samples_split", 2)),
        )
        return jsonify({
            "model": res,
            "comparison": classifiers.get_comparison(state),
            "status": preprocessing.get_pipeline_status(state),
        })

    @app.get("/api/models/comparison")
    def models_comparison():
        state = store.get(_sid())
        trained = {k: v["summary"] for k, v in state.trained_models.items()}
        return jsonify({
            "comparison": classifiers.get_comparison(state),
            "models": trained,
            "sweeps": state.last_sweeps,
        })

    @app.post("/api/models/projection")
    def models_projection():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        model_key = body.get("model_key")
        if not model_key:
            keys = list(state.trained_models.keys())
            if not keys:
                return _json_error("Aucun modèle entraîné.")
            model_key = keys[0]
        res = classifiers.compute_pca_projection(
            state,
            model_key=model_key,
            grid_res=int(body.get("grid_res", 56)),
        )
        return jsonify(res)

    @app.get("/api/report/export")
    def export_report():
        state = store.get(_sid())
        if state.df is None:
            return _json_error("Aucun jeu de données chargé pour générer un compte-rendu.")
        fmt = request.args.get("format", "json")
        comp = classifiers.get_comparison(state)
        st = preprocessing.get_pipeline_status(state)
        payload = {
            "dataset": st["dataset_name"],
            "format": st["dataset_format"],
            "target": st["target_col"],
            "split": f"{int(round((1 - st['test_size']) * 100))}% / {int(round(st['test_size'] * 100))}%",
            "history": st["history"],
            "normalization_proof": st["normalization_proof"],
            "comparison": comp,
            "models": {k: v["summary"] for k, v in state.trained_models.items()},
        }
        if fmt != "html":
            return jsonify(payload)

        esc = html_lib.escape
        # Standalone printable Swiss-editorial HTML report
        rows_hist = "".join(
            f"<tr><td>#{h['id']}</td><td>{esc(str(h['phase']))}</td><td>{esc(str(h['detail']))}</td></tr>"
            for h in st["history"]
        )
        rows_mod = "".join(
            f"<tr><td><strong>{esc(str(m['name']))}</strong></td>"
            f"<td>{m['train_accuracy']*100:.1f}%</td>"
            f"<td>{m['accuracy']*100:.1f}%</td>"
            f"<td>{m['precision']*100:.1f}%</td>"
            f"<td>{m['recall']*100:.1f}%</td>"
            f"<td>{m['f1']*100:.1f}%</td>"
            f"<td>{m['roc_auc']:.3f}</td></tr>"
            if m.get("roc_auc") is not None else
            f"<tr><td><strong>{esc(str(m['name']))}</strong></td><td>{m['train_accuracy']*100:.1f}%</td>"
            f"<td>{m['accuracy']*100:.1f}%</td><td>{m['precision']*100:.1f}%</td>"
            f"<td>{m['recall']*100:.1f}%</td><td>{m['f1']*100:.1f}%</td><td>—</td></tr>"
            for m in comp["models"]
        )
        html = f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><title>DataLab — Compte-rendu d'expérience</title>
<style>
body{{font-family:system-ui,-apple-system,sans-serif;color:#0A192F;max-width:960px;margin:40px auto;padding:0 24px;line-height:1.5;}}
h1{{font-size:28px;margin:0 0 6px;letter-spacing:-0.02em;}}
.meta{{font-family:ui-monospace,monospace;font-size:12px;color:#4B5D73;border-bottom:2px solid #0A192F;padding-bottom:16px;margin-bottom:24px;}}
h2{{font-size:16px;text-transform:uppercase;letter-spacing:0.06em;margin:28px 0 10px;border-bottom:1px solid #D5DDE6;padding-bottom:6px;}}
table{{width:100%;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums;}}
th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid #D5DDE6;}}
th{{background:#F3F5F8;font-size:11px;text-transform:uppercase;color:#4B5D73;}}
@media print{{.no-print{{display:none;}}}}
</style></head><body>
<div class="no-print" style="margin-bottom:20px;"><button onclick="window.print()" style="padding:8px 16px;background:#1D5BFF;color:#fff;border:none;border-radius:4px;cursor:pointer;">Imprimer / Enregistrer en PDF</button></div>
<h1>DataLab — Compte-rendu d'expérience</h1>
<div class="meta">Dataset : {esc(str(st['dataset_name']))} ({esc(str(st['dataset_format']))}) | Cible : {esc(str(st['target_col']))} | Split : {esc(str(payload['split']))} | Train : {st['train_shape']} | Test : {st['test_shape']}</div>
<h2>01 / Journal du pipeline anti-data-leakage</h2>
<table><thead><tr><th>#</th><th>Phase</th><th>Opération appliquée</th></tr></thead><tbody>{rows_hist}</tbody></table>
<h2>02 / Résultats comparatifs des modèles (Train vs Test)</h2>
<table><thead><tr><th>Modèle</th><th>Exact. Train</th><th>Exact. Test</th><th>Précision</th><th>Rappel</th><th>F1-Score</th><th>ROC AUC</th></tr></thead><tbody>{rows_mod}</tbody></table>
</body></html>"""
        return Response(html, mimetype="text/html; charset=utf-8")

    # ------------------------------------------------------------------
    # 06 — Prediction
    # ------------------------------------------------------------------
    @app.get("/api/predict/schema")
    def predict_schema():
        state = store.get(_sid())
        if not state.split_locked:
            return _json_error("Effectuez d'abord la séparation Train / Test et l'entraînement.")
        return jsonify({
            "target_col": state.target_col,
            "classes": [str(c) for c in state.pipeline["target_encoder"].classes_],
            "features": state.original_feature_schema,
            "trained_models": [
                {"key": k, "name": v["summary"]["name"], "algorithm": v["summary"]["algorithm"]}
                for k, v in state.trained_models.items()
            ],
        })

    @app.post("/api/predict")
    def predict():
        state = store.get(_sid())
        body = request.get_json(silent=True) or {}
        res = classifiers.predict_new_observation(
            state,
            raw_inputs=body.get("inputs", {}),
            model_key=body.get("model_key", "all"),
        )
        return jsonify(res)

    @app.post("/api/predict/batch")
    def predict_batch():
        state = store.get(_sid())
        if "file" not in request.files:
            return _json_error("Aucun fichier envoyé (champ 'file' attendu).")
        f = request.files["file"]
        if not f.filename:
            return _json_error("Nom de fichier vide.")
        model_key = request.form.get("model_key")
        if not model_key:
            keys = list(state.trained_models.keys())
            if not keys:
                return _json_error("Aucun modèle entraîné.")
            model_key = keys[0]
        res = classifiers.predict_batch_file(state, f.filename, f.read(), model_key)
        return jsonify(res)

    # ------------------------------------------------------------------
    # Static Frontend Serving (Astro dist/)
    # ------------------------------------------------------------------
    @app.get("/")
    def serve_index():
        if (FRONTEND_DIST / "index.html").exists():
            return send_from_directory(FRONTEND_DIST, "index.html")
        return jsonify({
            "service": "DataLab Flask API",
            "frontend_built": False,
            "hint": "Lancez 'cd frontend && npm run build' ou utilisez le serveur Astro en mode dev.",
        })

    @app.get("/studio")
    @app.get("/studio/")
    def serve_studio():
        studio_html = FRONTEND_DIST / "studio" / "index.html"
        if studio_html.exists():
            return send_from_directory(FRONTEND_DIST / "studio", "index.html")
        alt_html = FRONTEND_DIST / "studio.html"
        if alt_html.exists():
            return send_from_directory(FRONTEND_DIST, "studio.html")
        return serve_index()

    @app.get("/<path:subpath>")
    def serve_static(subpath: str):
        if subpath.startswith("api/"):
            return _json_error("Route API introuvable.", 404, "NOT_FOUND")
        target = FRONTEND_DIST / subpath
        if target.is_file():
            return send_from_directory(FRONTEND_DIST, subpath)
        index_sub = target / "index.html"
        if index_sub.is_file():
            return send_from_directory(target, "index.html")
        return _json_error("Ressource introuvable.", 404, "NOT_FOUND")

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=False)
