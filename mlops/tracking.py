import tempfile
from pathlib import Path


def log_experiment(uri, experiment, config, artifact, logs=()):
    import mlflow

    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment("ModelForge AI")
    with mlflow.start_run(run_name=f"{experiment.task}/{experiment.algorithm}") as run:
        mlflow.set_tags({"modelforge_experiment": experiment.id, "dataset_version": experiment.dataset_version_id})
        mlflow.log_params({"task": experiment.task, "algorithm": experiment.algorithm, "seed": config.seed})
        mlflow.log_metrics({key: value for key, value in experiment.result["metrics"].items() if value is not None})
        mlflow.log_metric("training_duration_seconds", experiment.duration)
        mlflow.log_dict(config.model_dump(mode="json"), "configuration.json")
        mlflow.log_dict(experiment.result, "evaluation.json")
        if logs:
            mlflow.log_text("\n".join(logs), "training.log")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pipeline.joblib"
            path.write_bytes(artifact)
            mlflow.log_artifact(str(path), run_id=run.info.run_id)
