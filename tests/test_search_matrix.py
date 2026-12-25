from importlib.util import find_spec
import numpy as np

import pytest

from backend.app.schemas import TrainingConfig
from datasets.catalog import sample
from ml_engine.data import load_frame
from ml_engine.estimators import METRICS
from ml_engine.training import train


@pytest.mark.parametrize("task,metric", [(task, metric) for task in ("classification", "regression")
                                        for metric in METRICS[task]])
def test_every_supervised_selection_metric(task, metric):
    frame = load_frame("sample.csv", sample("iris" if task == "classification" else "diabetes")[-1], 1000, 30)
    _, result = train(frame, TrainingConfig(dataset_version_id="fixture", target="target", task=task,
                                           algorithm="tree", primary_metric=metric, folds=2, time_budget=60))
    assert result["primary_metric"] == metric and result["metrics"][metric] is not None
    assert result["basis"] == "Held-out test"


@pytest.mark.parametrize("task", ["classification", "regression"])
@pytest.mark.parametrize("search", ["grid", "random", "optuna"])
def test_each_search_strategy_uses_the_bounded_space(task, search):
    frame = load_frame("sample.csv", sample("iris" if task == "classification" else "diabetes")[-1], 1000, 30)
    _, result = train(frame, TrainingConfig(dataset_version_id="fixture", target="target", task=task,
        algorithm="tree", search=search, search_space={"max_depth":[2,3]}, trials=2, folds=2, time_budget=60))
    assert result["parameters"]["max_depth"] in {2,3}
    assert len(result["optimization"]) == 2


@pytest.mark.skipif(find_spec("umap") is None, reason="Optional Full-profile UMAP dependency")
def test_umap_fitted_embedding_and_out_of_sample_transform():
    frame = load_frame("sample.csv", sample("iris")[-1], 1000, 30).drop(columns="target")
    config = TrainingConfig(dataset_version_id="fixture", task="reduction", algorithm="umap",
                            params={"n_neighbors":5,"n_components":2}, drop_duplicates=False, time_budget=180)
    pipeline, result = train(frame, config)
    assert len(result["detail"]["points"]) == len(frame)
    assert result["supports_prediction"] is True
    embedded = pipeline.transform(frame.head(2))
    assert embedded.shape == (2, 2) and np.isfinite(embedded).all()
