import io

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import train_test_split

from backend.app.schemas import TrainingConfig
from datasets.catalog import sample
from ml_engine.data import decode, encode, load_frame
from ml_engine.education import kmeans, knn, linear_gradient_descent, logistic_regression
from ml_engine.estimators import ALGORITHMS, TRANSDUCTIVE
from ml_engine.evaluation import supervised
from ml_engine.preprocessing import TrainingSMOTE
from ml_engine.training import train


def test_ingestion_formats_and_invalid_schema():
    frame = pd.DataFrame({"study hours": [1, 2], "group": ["a", "b"]})
    binary = io.BytesIO()
    frame.to_excel(binary, engine="openpyxl", index=False)
    assert len(load_frame("test.xlsx", binary.getvalue(), 3, 2)) == 2
    assert len(load_frame("test.json", frame.to_json(orient="records").encode(), 3, 2)) == 2
    assert decode(encode(frame)).equals(frame)
    with pytest.raises(ValueError, match="unique"):
        load_frame("test.csv", b"a,a\n1,2", 10, 4)
    with pytest.raises(ValueError, match="scalar"):
        load_frame("test.json", b'[{"x":{"nested":true}}]', 10, 4)
    with pytest.raises(ValueError, match="rows"):
        load_frame("test.csv", b"a\n1\n2\n3\n", 2, 2)


def test_fitted_scaler_excludes_test_outliers():
    frame = pd.DataFrame({"x": np.arange(100, dtype=float), "target": np.arange(100) * 2})
    train_rows, test_rows = train_test_split(np.arange(len(frame)), random_state=42, test_size=.2)
    frame.loc[test_rows, "x"] = 100_000
    config = TrainingConfig(dataset_version_id="test", task="regression", target="target", algorithm="ridge")
    pipe, report = train(frame, config)
    scaled = pipe.named_steps["columns"].named_transformers_["numeric"].named_steps["scale"]
    assert scaled.mean_[0] == pytest.approx(frame.loc[train_rows, "x"].mean())
    assert report["splits"] == {"train": 60, "validation": 20, "test": 20}


def test_multiclass_probability_curves_use_held_out_rows_and_aligned_classes():
    frame = load_frame("iris.csv", sample("iris")[-1], 300, 10).drop_duplicates()
    config = TrainingConfig(dataset_version_id="test", target="target", algorithm="logistic")
    model, evaluation = train(frame, config)
    _, test = train_test_split(frame, test_size=.2, random_state=42, stratify=frame["target"])
    scores = model.predict_proba(test)
    curves = evaluation["detail"]["probability_curves"]
    assert [entry["label"] for entry in curves] == model.classes_.tolist()
    for index, curve in enumerate(curves):
        present = test["target"] == curve["label"]
        assert curve["roc_auc"] == pytest.approx(roc_auc_score(present, scores[:, index]))
        assert curve["average_precision"] == pytest.approx(average_precision_score(present, scores[:, index]))
        assert curve["roc"][0] == {"x": 0, "y": 0}
        assert curve["roc"][-1] == {"x": 1, "y": 1}
        assert curve["pr"][-1] == {"x": 0, "y": 1}
    assert evaluation["metrics"]["pr_auc"] == pytest.approx(np.mean([entry["average_precision"] for entry in curves]))

    incomplete = test[test["target"] != "setosa"]
    metrics, detail = supervised("classification", model, incomplete, incomplete["target"])
    assert "roc_auc" not in metrics and "pr_auc" not in metrics
    assert {curve["label"] for curve in detail["probability_curves"]} == {"versicolor", "virginica"}


def test_smote_is_fold_local_reproducible_and_skipped_at_inference(monkeypatch):
    frame = pd.DataFrame({"x": np.arange(100, dtype=float), "target": ["a"] * 80 + ["b"] * 20})
    config = TrainingConfig(dataset_version_id="test", target="target", algorithm="logistic", scaler="none", smote=True)
    fitval, test = train_test_split(frame, test_size=.2, random_state=42, stratify=frame["target"])
    subtrain, validation = train_test_split(fitval, test_size=.25, random_state=42, stratify=fitval["target"])
    observed = []
    resample = TrainingSMOTE.fit_resample

    def record(self, matrix, labels):
        output, balanced = resample(self, matrix, labels)
        observed.append(set(matrix[:, 0]))
        counts = np.unique(balanced, return_counts=True)[1]
        assert len(set(counts)) == 1
        return output, balanced

    monkeypatch.setattr(TrainingSMOTE, "fit_resample", record)
    model, first = train(frame, config)
    _, again = train(frame, config)
    for result in (first, again):
        for candidate in result["leaderboard"]:
            assert candidate.pop("duration") > 0
    assert first == again
    assert observed and all(partition.isdisjoint(test["x"]) for partition in observed)
    assert all(partition.isdisjoint(validation["x"]) for partition in observed if partition != set(fitval["x"]))
    assert observed.count(set(fitval["x"])) == 2
    calls = len(observed)
    artifact = io.BytesIO()
    joblib.dump(model, artifact)
    artifact.seek(0)
    assert np.array_equal(joblib.load(artifact).predict(test), model.predict(test))
    assert len(observed) == calls
    with pytest.raises(ValueError, match="numeric features"):
        train(frame.assign(category="example"), config)


def test_unknown_categories_and_missing_values_are_inference_safe():
    frame = pd.DataFrame({"x": np.arange(60, dtype=float), "category": ["day", None, "night"] * 20,
                          "target": ["a", "b"] * 30})
    model, _ = train(frame, TrainingConfig(dataset_version_id="test", target="target", algorithm="logistic"))
    score = model.predict_proba(pd.DataFrame({"x": [np.nan], "category": ["new"]}))
    assert np.isfinite(score).all() and score.sum() == pytest.approx(1)


def test_regression_omits_undefined_r_squared():
    frame = pd.DataFrame({"x": np.arange(60, dtype=float), "target": np.arange(60) * 2})
    model, _ = train(frame, TrainingConfig(dataset_version_id="test", task="regression", target="target", algorithm="ridge"))
    metrics, _ = supervised("regression", model, frame.head(4), np.ones(4))
    assert metrics["r2"] is None and "adjusted_r2" not in metrics


@pytest.mark.parametrize("method", ["grid", "random", "optuna"])
def test_real_tuning(method):
    name, _, _, raw = sample("iris")
    frame = load_frame(name + ".csv", raw, 300, 10)
    config = TrainingConfig(dataset_version_id="test", task="classification", target="target", algorithm="logistic",
                            search=method, trials=3, search_space={"C": [.5, 1., 2.]})
    model, result = train(frame, config)
    assert model.predict(frame.iloc[:1])[0] == "setosa"
    assert len(result["optimization"]) == 3
    assert result["leaderboard"][0]["baseline"] is not None


@pytest.mark.parametrize(("task", "algorithm"), [
    (task, algorithm) for task in ("classification", "regression")
    for algorithm in ALGORITHMS[task] if algorithm not in {"lightgbm", "xgboost"}
])
def test_supervised_estimator_catalog(task, algorithm):
    key = "iris" if task == "classification" else "diabetes"
    frame = load_frame(key + ".csv", sample(key)[-1], 500, 20)
    model, result = train(frame, TrainingConfig(dataset_version_id="test", task=task, algorithm=algorithm, target="target"))
    assert result["supports_prediction"] and result["basis"] == "Held-out test"
    assert np.isfinite(result["metrics"]["accuracy" if task == "classification" else "rmse"])
    assert len(model.predict(frame.head(2))) == 2


@pytest.mark.parametrize(("task", "code"), [
    ("clustering", "kmeans"), ("clustering", "dbscan"), ("clustering", "agglomerative"),
    ("clustering", "gaussian_mixture"), ("anomaly", "isolation_forest"), ("anomaly", "lof"),
    ("anomaly", "one_class_svm"), ("reduction", "pca"), ("reduction", "tsne"),
])
def test_unsupervised_models(task, code):
    frame = load_frame("iris.csv", sample("iris")[-1], 300, 10).drop(columns=["target"])
    config = TrainingConfig(dataset_version_id="test", task=task, algorithm=code)
    _, result = train(frame, config)
    assert result["supports_prediction"] is (code not in TRANSDUCTIVE)
    assert len(result["detail"]["points"]) >= 140


def test_numpy_learning_algorithms():
    x = np.array([[-2.], [-1.], [1.], [2.]])
    model, history = linear_gradient_descent(x, 1 + 2*x[:, 0])
    assert np.allclose(model, [1, 2], atol=1e-4)
    assert history[-1] < history[0]
    assert logistic_regression(x, [0, 0, 1, 1])[1] > 0
    assert np.array_equal(knn(x, [0, 0, 1, 1], [[-1.5], [1.5]], k=2), [0, 1])
    centers, labels = kmeans(x, 2)
    assert len(set(labels)) == 2 and centers.shape == (2, 1)
