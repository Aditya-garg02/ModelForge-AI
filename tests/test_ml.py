import io

import numpy as np
import pandas as pd
import pytest
from sklearn.model_selection import train_test_split

from backend.app.schemas import TrainingConfig
from datasets.catalog import sample
from ml_engine.data import decode, encode, load_frame
from ml_engine.education import kmeans, knn, linear_gradient_descent, logistic_regression
from ml_engine.estimators import TRANSDUCTIVE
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
