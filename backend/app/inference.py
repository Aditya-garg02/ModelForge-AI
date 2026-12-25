from time import perf_counter

import numpy as np
import pandas as pd

from ml_engine.data import clean
from ml_engine.preprocessing import standardize_frame

from .models import Prediction
from .services import load_model


def validated_rows(rows, schema, all_schema):
    ordered = []
    for index, row in enumerate(rows, start=1):
        missing, unknown = set(schema) - row.keys(), row.keys() - set(all_schema)
        if missing or unknown:
            raise ValueError(f"Row {index} has missing fields {sorted(missing)} or unknown fields {sorted(unknown)}.")
        output = {}
        for name in all_schema:
            value = row.get(name)
            if value is not None and name in schema:
                if schema[name] == "number" and (type(value) not in {float, int} or not np.isfinite(float(value))):
                    raise ValueError(f"Row {index} requires a finite number for {name}.")
                if schema[name] == "category" and (not isinstance(value, str) or len(value) > 300):
                    raise ValueError(f"Row {index} requires text of up to 300 characters for {name}.")
            output[name] = value if name in schema else None
        ordered.append(output)
    return standardize_frame(pd.DataFrame(ordered, columns=list(all_schema)), all_schema)


def predict(db, owner, exp, rows, explain=False, deployment=None, threshold=None):
    start = perf_counter()
    metadata = exp.result
    if not metadata["supports_prediction"]:
        raise ValueError("This fitted estimator has no out-of-sample prediction or transform method.")
    frame = validated_rows(rows, metadata["schema"], metadata["all_schema"])
    fitted = load_model(exp)
    values = fitted.transform(frame) if exp.task == "reduction" else fitted.predict(frame)
    probabilities = fitted.predict_proba(frame) if exp.task == "classification" and hasattr(fitted, "predict_proba") else None
    if threshold is not None:
        if probabilities is None or len(fitted.classes_) != 2:
            raise ValueError("The saved classifier does not support a binary serving threshold.")
        values = np.where(probabilities[:, 1] >= threshold, fitted.classes_[1], fitted.classes_[0])
    elapsed = (perf_counter() - start) * 1000
    outputs = []
    events = []
    for index, prediction in enumerate(values):
        value = {"prediction": clean(prediction)}
        if probabilities is not None:
            value["probabilities"] = {str(name): float(score) for name, score in zip(fitted.classes_, probabilities[index])}
        event = Prediction(workspace_id=owner, experiment_id=exp.id, deployment_id=deployment,
                           features=rows[index], result=value, latency_ms=elapsed / len(rows))
        events.append(event)
        outputs.append(value)
    if explain and len(frame) == 1 and exp.task in {"classification", "regression"}:
        alternatives = []
        names = list(metadata["schema"])[:30]
        for column in names:
            row = frame.copy()
            row.loc[row.index[0], column] = np.nan
            alternatives.append(row)
        counterfactuals = pd.concat(alternatives, ignore_index=True)
        if exp.task == "regression":
            differences = float(values[0]) - fitted.predict(counterfactuals)
        elif probabilities is not None:
            chosen = list(fitted.classes_).index(values[0])
            differences = probabilities[0, chosen] - fitted.predict_proba(counterfactuals)[:, chosen]
        else:
            differences = (fitted.predict(counterfactuals) != values[0]).astype(float)
        outputs[0] = {**outputs[0], "explanation": sorted(
            clean([{"feature": name, "effect": difference} for name, difference in zip(names, differences)]),
            key=lambda row: -abs(row["effect"])
        )}
    db.add_all(events)
    db.flush()
    return {"rows": [{**output, "id": event.id} for output, event in zip(outputs, events)],
            "count": len(events), "latency_ms": elapsed}
