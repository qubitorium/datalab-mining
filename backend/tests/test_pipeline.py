"""Automated verification tests for DataLab Flask backend & ML pipeline."""

from __future__ import annotations

import io
from pathlib import Path

import openpyxl
import pytest

from app import create_app

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


@pytest.fixture()
def client():
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def test_import_formats_and_multisheet_rejection(client):
    # 1. CSV sample
    res = client.post("/api/dataset/load-sample", json={"sample_id": "housing_csv"})
    assert res.status_code == 200
    ov = res.get_json()["overview"]
    assert ov["shape"] == [549, 15]
    # Trap detection: area numeric in text + Unnamed: 0 index-like
    trap_cols = {t["column"]: t["kind"] for t in ov["traps"] if t["column"]}
    assert trap_cols.get("area") == "numeric_as_text"
    assert trap_cols.get("Unnamed: 0") == "index_column"

    # 2. Single-sheet XLSX upload
    xlsx_bytes = (SAMPLES / "housing_data2.xlsx").read_bytes()
    res = client.post(
        "/api/dataset/upload",
        data={"file": (io.BytesIO(xlsx_bytes), "housing_data2.xlsx")},
        content_type="multipart/form-data",
    )
    assert res.status_code == 200
    assert res.get_json()["overview"]["dataset_format"] == "XLSX"

    # 3. Multi-sheet XLSX MUST be rejected
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Feuille1"
    ws1.append(["a", "b"])
    ws1.append([1, 2])
    ws2 = wb.create_sheet("Feuille2")
    ws2.append(["x", "y"])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    res = client.post(
        "/api/dataset/upload",
        data={"file": (buf, "multi.xlsx")},
        content_type="multipart/form-data",
    )
    assert res.status_code == 400
    assert "2 feuilles" in res.get_json()["error"]

    # 4. ARFF sample
    res = client.post("/api/dataset/load-sample", json={"sample_id": "vote_arff"})
    assert res.status_code == 200
    ov_arff = res.get_json()["overview"]
    assert ov_arff["dataset_format"] == "ARFF"
    assert ov_arff["shape"][1] == 17
    assert ov_arff["total_missing"] > 0  # '?' parsed into NaN


def test_full_housing_pipeline_anti_leakage_and_models(client):
    sid = {"X-Session-Id": "test-housing"}
    assert client.post("/api/dataset/load-sample", json={"sample_id": "housing_csv"}, headers=sid).status_code == 200

    # Check EDA correlation (price vs price_annuel == 1.0 / 100%)
    corr = client.get("/api/eda/correlation", headers=sid).get_json()
    high = corr["high_pairs"]
    assert any({p["col_a"], p["col_b"]} == {"price", "price_annuel"} and p["pct"] == 100.0 for p in high)

    # Check categorical case anomaly (FUrnished vs furnished)
    dists = client.get("/api/eda/distributions", headers=sid).get_json()
    furn = next(c for c in dists["categorical"] if c["column"] == "furnishingstatus")
    assert len(furn["case_anomalies"]) == 1

    # Pre-split 1: Convert area from quoted string to int
    r = client.post("/api/preprocess/types", json={"column": "area", "target_type": "int"}, headers=sid)
    assert r.status_code == 200

    # Pre-split 2: Drop Unnamed: 0 and price_annuel
    r = client.post("/api/preprocess/drop-columns", json={"columns": ["Unnamed: 0", "price_annuel"], "mode": "manual"}, headers=sid)
    assert r.status_code == 200

    # Pre-split 3: Drop duplicates (3 duplicates appear once Unnamed: 0 is gone)
    r = client.post("/api/preprocess/duplicates", headers=sid)
    assert r.status_code == 200
    assert r.get_json()["removed"] == 3

    # Pre-split 4: Standardize categorical strings
    r = client.post("/api/preprocess/standardize-cat", json={}, headers=sid)
    assert r.status_code == 200

    # Anti-leakage guard: cannot impute before split
    r = client.post("/api/preprocess/missing", json={"num_strategy": "median"}, headers=sid)
    assert r.status_code == 400
    assert "Anti-Data-Leakage" in r.get_json()["error"]

    # Split 80/20 on furnishingstatus
    r = client.post("/api/preprocess/split", json={"target_col": "furnishingstatus", "test_size": 0.2}, headers=sid)
    assert r.status_code == 200
    assert len(r.get_json()["classes"]) == 3

    # Missing values (median + mode fit on train)
    r = client.post("/api/preprocess/missing", json={"num_strategy": "median", "cat_strategy": "mode"}, headers=sid)
    assert r.status_code == 200
    assert r.get_json()["train_nan_after"] == 0
    assert r.get_json()["test_nan_after"] == 0

    # Outliers (IQR clip on continuous cols price, area BEFORE normalization)
    r = client.post("/api/preprocess/outliers", json={"columns": ["price", "area"], "method": "iqr_clip"}, headers=sid)
    assert r.status_code == 200
    assert len(r.get_json()["after_boxplots"]) == 2

    # Encode categoricals (yes/no -> 1/0)
    r = client.post("/api/preprocess/encode", json={"default_strategy": "auto"}, headers=sid)
    assert r.status_code == 200
    enc_data = r.get_json()
    assert "mainroad" in enc_data["encoded_cols"]
    assert "price" in enc_data["numeric_non_encoded_cols"]

    # Normalize Z-score ONLY on non-encoded numeric columns
    r = client.post("/api/preprocess/normalize", json={"method": "zscore"}, headers=sid)
    assert r.status_code == 200
    norm_data = r.get_json()
    assert "mainroad" in norm_data["skipped_encoded"]
    assert "mainroad" not in norm_data["scaled_columns"]
    # Mathematical proof of zero leakage: Train mean ~ 0.0, std ~ 1.0
    price_proof = next(p for p in norm_data["proof"] if p["column"] == "price")
    assert abs(price_proof["train_mean"]) < 1e-3
    assert abs(price_proof["train_std"] - 1.0) < 1e-3

    # Guard: cannot treat outliers AFTER normalization
    r = client.post("/api/preprocess/outliers", json={"columns": ["price"], "method": "iqr_clip"}, headers=sid)
    assert r.status_code == 400

    # Train all 4 models
    sweep_knn = client.post("/api/models/knn/sweep", json={"k_max": 15, "cv": 5}, headers=sid)
    assert sweep_knn.status_code == 200
    best_k = sweep_knn.get_json()["best_k"]

    assert client.post("/api/models/knn/train", json={"k": best_k}, headers=sid).status_code == 200
    assert client.post("/api/models/naive-bayes/train", json={"variant": "gaussian"}, headers=sid).status_code == 200

    sweep_c45 = client.post("/api/models/tree/sweep", json={"algorithm": "c45"}, headers=sid)
    assert sweep_c45.status_code == 200
    r_c45 = client.post("/api/models/tree/train", json={"algorithm": "c45", "max_depth": 3}, headers=sid)
    assert r_c45.status_code == 200
    c45_tree = r_c45.get_json()["model"]["tree"]
    assert c45_tree["feature"] is not None
    assert sum(c45_tree["counts"]) == c45_tree["samples"]
    assert c45_tree["samples"] > 0

    r_cart = client.post("/api/models/tree/train", json={"algorithm": "cart", "max_depth": 3}, headers=sid)
    assert r_cart.status_code == 200

    comp = client.get("/api/models/comparison", headers=sid).get_json()
    assert len(comp["comparison"]["models"]) == 4

    # Live prediction using human-readable raw inputs
    pred_res = client.post(
        "/api/predict",
        json={
            "model_key": "all",
            "inputs": {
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
        },
        headers=sid,
    )
    assert pred_res.status_code == 200
    preds = pred_res.get_json()["predictions"]
    assert len(preds) == 4
    c45_pred = next(p for p in preds if p["key"] == "c45")
    assert len(c45_pred["decision_path"]) >= 2
    assert c45_pred["decision_path"][-1]["predicted_class"] == c45_pred["predicted_class"]


def test_arff_vote_end_to_end(client):
    sid = {"X-Session-Id": "test-arff"}
    assert client.post("/api/dataset/load-sample", json={"sample_id": "vote_arff"}, headers=sid).status_code == 200
    assert client.post("/api/preprocess/split", json={"target_col": "Class", "test_size": 0.25}, headers=sid).status_code == 200
    assert client.post("/api/preprocess/missing", json={"num_strategy": "median", "cat_strategy": "mode"}, headers=sid).status_code == 200
    assert client.post("/api/preprocess/encode", json={"default_strategy": "auto"}, headers=sid).status_code == 200

    # Purely categorical dataset: normalization should cleanly explain no numeric non-encoded cols
    norm = client.post("/api/preprocess/normalize", json={"method": "zscore"}, headers=sid)
    assert norm.status_code == 400

    sweep = client.post("/api/models/knn/sweep", json={"k_max": 10}, headers=sid)
    assert sweep.status_code == 200
    assert sweep.get_json()["is_binary"] is True

    assert client.post("/api/models/knn/train", json={"k": 5}, headers=sid).status_code == 200
    assert client.post("/api/models/tree/train", json={"algorithm": "cart", "max_depth": 3}, headers=sid).status_code == 200
    comp = client.get("/api/models/comparison", headers=sid).get_json()
    assert len(comp["comparison"]["models"]) == 2
    assert comp["comparison"]["models"][0]["accuracy"] > 0.85


def test_universal_formats_iris_txt_zip_json_and_rename(client):
    sid = {"X-Session-Id": "test-universal"}

    # 1. Real UCI iris.data (headerless) if available on disk
    iris_path = Path("/home/qubit/Downloads/iris/iris.data")
    if iris_path.exists():
        res = client.post(
            "/api/dataset/upload",
            data={"file": (io.BytesIO(iris_path.read_bytes()), "iris.data")},
            content_type="multipart/form-data",
            headers=sid,
        )
        assert res.status_code == 200
        ov = res.get_json()["overview"]
        assert ov["shape"] == [150, 5]
        assert ov["load_meta"]["has_header"] is False
        assert [c["name"] for c in ov["columns"]] == ["col_1", "col_2", "col_3", "col_4", "col_5"]

    # 2. Real iris.zip archive if available on disk
    iris_zip = Path("/home/qubit/Downloads/iris.zip")
    if iris_zip.exists():
        res = client.post(
            "/api/dataset/upload",
            data={"file": (io.BytesIO(iris_zip.read_bytes()), "iris.zip")},
            content_type="multipart/form-data",
            headers=sid,
        )
        assert res.status_code == 200
        ov = res.get_json()["overview"]
        assert ov["shape"] == [150, 5]
        assert ov["load_meta"]["archive_source"] is True

    # 3. Headerless .txt (whitespace-separated + # comment lines) + rename + full ML
    txt_content = (
        "# UCI style iris txt\n"
        "5.1 3.5 1.4 0.2 Iris-setosa\n"
        "4.9 3.0 1.4 0.2 Iris-setosa\n"
        "4.7 3.2 1.3 0.2 Iris-setosa\n"
        "7.0 3.2 4.7 1.4 Iris-versicolor\n"
        "6.4 3.2 4.5 1.5 Iris-versicolor\n"
        "6.9 3.1 4.9 1.5 Iris-versicolor\n"
        "6.3 3.3 6.0 2.5 Iris-virginica\n"
        "5.8 2.7 5.1 1.9 Iris-virginica\n"
        "7.1 3.0 5.9 2.1 Iris-virginica\n"
        "5.0 3.6 1.4 0.2 Iris-setosa\n"
        "6.5 2.8 4.6 1.5 Iris-versicolor\n"
        "6.7 3.0 5.2 2.3 Iris-virginica\n"
    ).encode("utf-8")
    res = client.post(
        "/api/dataset/upload",
        data={"file": (io.BytesIO(txt_content), "iris_ws.txt")},
        content_type="multipart/form-data",
        headers=sid,
    )
    assert res.status_code == 200
    ov = res.get_json()["overview"]
    assert ov["shape"] == [12, 5]
    assert ov["load_meta"]["has_header"] is False

    # Rename columns
    r_ren = client.post(
        "/api/preprocess/rename-columns",
        json={
            "mapping": {
                "col_1": "sepal_len",
                "col_2": "sepal_wid",
                "col_3": "petal_len",
                "col_4": "petal_wid",
                "col_5": "species",
            }
        },
        headers=sid,
    )
    assert r_ren.status_code == 200
    assert [c["name"] for c in r_ren.get_json()["overview"]["columns"]] == [
        "sepal_len", "sepal_wid", "petal_len", "petal_wid", "species"
    ]

    # 4. ARFF content disguised as .txt
    arff_bytes = (SAMPLES / "vote.arff").read_bytes()
    r_arff_txt = client.post(
        "/api/dataset/upload",
        data={"file": (io.BytesIO(arff_bytes), "vote_renamed.txt")},
        content_type="multipart/form-data",
        headers=sid,
    )
    assert r_arff_txt.status_code == 200
    assert r_arff_txt.get_json()["overview"]["dataset_format"] == "ARFF"

    # 5. JSON dataset
    json_bytes = b'[{"a": 1, "b": "x", "y": "c1"}, {"a": 2, "b": "y", "y": "c2"}]'
    r_json = client.post(
        "/api/dataset/upload",
        data={"file": (io.BytesIO(json_bytes), "mini.json")},
        content_type="multipart/form-data",
        headers=sid,
    )
    assert r_json.status_code == 200
    assert r_json.get_json()["overview"]["shape"] == [2, 3]


def test_pro_upgrades_macro_projection_batch_and_report(client):
    sid = {"X-Session-Id": "test-pro"}
    assert client.post("/api/dataset/load-sample", json={"sample_id": "housing_csv"}, headers=sid).status_code == 200

    # 1. Quick TP1 Macro
    r_macro = client.post(
        "/api/preprocess/quick-macro",
        json={"target_col": "furnishingstatus", "test_size": 0.2, "norm_method": "zscore"},
        headers=sid,
    )
    assert r_macro.status_code == 200
    st = r_macro.get_json()["status"]
    assert st["ready_for_models"] is True
    assert st["split_locked"] is True

    # 2. Train C4.5 + check train_accuracy & overfit_gap
    r_c45 = client.post("/api/models/tree/train", json={"algorithm": "c45", "max_depth": 3}, headers=sid)
    assert r_c45.status_code == 200
    metrics = r_c45.get_json()["model"]["metrics"]
    assert "train_accuracy" in metrics
    assert "overfit_gap" in metrics

    # 3. 2D Decision Boundary & 3D PCA Projection
    r_proj = client.post("/api/models/projection", json={"model_key": "c45", "grid_res": 32}, headers=sid)
    assert r_proj.status_code == 200
    proj = r_proj.get_json()
    assert len(proj["explained_variance"]) == 3
    assert len(proj["grid"]["cells"]) == 32 * 32
    assert len(proj["points_test"]) > 0
    assert "z" in proj["points_test"][0]

    # 4. Batch Prediction using CSV upload
    batch_csv = (
        "price,area,bedrooms,bathrooms,stories,mainroad,guestroom,basement,hotwaterheating,airconditioning,parking,prefarea\n"
        "7500000,6000,3,2,2,yes,no,yes,no,yes,2,yes\n"
        "3500000,3000,2,1,1,no,no,no,no,no,0,no\n"
    ).encode("utf-8")
    r_batch = client.post(
        "/api/predict/batch",
        data={"model_key": "c45", "file": (io.BytesIO(batch_csv), "batch.csv")},
        content_type="multipart/form-data",
        headers=sid,
    )
    assert r_batch.status_code == 200
    b_data = r_batch.get_json()
    assert b_data["total_rows"] == 2
    assert "prediction_datalab" in b_data["columns"]

    # 5. HTML & JSON Report export
    r_html = client.get("/api/report/export?format=html", headers=sid)
    assert r_html.status_code == 200
    assert "Compte-rendu" in r_html.get_data(as_text=True)

    # 6. Export cleaned CSV via query param session_id (used by browser anchor link)
    r_csv = client.get("/api/preprocess/export?session_id=test-pro")
    assert r_csv.status_code == 200
    assert "furnishingstatus" in r_csv.get_data(as_text=True)


def test_edge_cases_multinomial_projection_double_norm_and_diabete(client):
    sid = {"X-Session-Id": "test-edge"}
    assert client.post("/api/dataset/load-sample", json={"sample_id": "diabete_csv"}, headers=sid).status_code == 200
    r_macro = client.post(
        "/api/preprocess/quick-macro",
        json={"target_col": "class", "test_size": 0.2, "norm_method": "minmax", "stratify": True, "random_state": 42},
        headers=sid,
    )
    assert r_macro.status_code == 200

    # Guard against double normalization
    r_dup_norm = client.post("/api/preprocess/normalize", json={"method": "zscore"}, headers=sid)
    assert r_dup_norm.status_code == 400
    assert "déjà été appliquée" in r_dup_norm.get_json()["error"]

    # Train MultinomialNB on Min-Max scaled data and compute 2D/3D PCA projection (no negative value crash)
    r_mnb = client.post("/api/models/naive-bayes/train", json={"variant": "multinomial"}, headers=sid)
    assert r_mnb.status_code == 200
    r_proj = client.post("/api/models/projection", json={"model_key": "naive_bayes", "grid_res": 30}, headers=sid)
    assert r_proj.status_code == 200
    proj = r_proj.get_json()
    assert len(proj["grid"]["cells"]) == 30 * 30
    assert len(proj["points_test"]) > 0


