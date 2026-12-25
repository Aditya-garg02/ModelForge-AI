"""Reproduce a public Iris experiment locally; outputs contain no private workspace data."""

import json
from io import BytesIO
from pathlib import Path

import joblib
import pandas as pd

from backend.app.schemas import TrainingConfig
from datasets.catalog import sample
from ml_engine.training import train


def main():
    root = Path(__file__).resolve().parents[1]
    config = json.loads((root / "reproducibility.json").read_text())
    frame = pd.read_csv(BytesIO(sample("iris")[-1]))
    pipeline, result = train(frame, TrainingConfig(dataset_version_id="public-iris", **config))
    folder = root / "data" / "reproducibility"
    folder.mkdir(parents=True, exist_ok=True)
    frame.to_csv(folder / "iris.csv", index=False)
    joblib.dump(pipeline, folder / "pipeline.joblib")
    (folder / "metrics.json").write_text(json.dumps(result["metrics"], indent=2) + "\n")
    (folder / "configuration.json").write_text(json.dumps(config, indent=2) + "\n")
    print(json.dumps({"output": "data/reproducibility", "metrics": result["metrics"]}))


if __name__ == "__main__":
    main()
