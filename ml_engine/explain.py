from importlib.util import find_spec

import numpy as np
import pandas as pd

from .data import clean
from .preprocessing import standardize_frame


def explain_shap(pipeline, result, task, reference, feature, label=None):
    if not find_spec("shap"):
        raise ValueError("SHAP is available in the Full MLOps profile.")
    import shap

    schema = result["schema"]
    all_schema = result["all_schema"]
    names = list(schema)
    if task not in {"classification", "regression"} or not 1 <= len(names) <= 12:
        raise ValueError("SHAP supports supervised models with up to 12 input features.")
    if feature not in names:
        raise ValueError("Choose a valid feature for the dependence plot.")
    complete = reference[names].dropna()
    if len(complete) < 12:
        raise ValueError("SHAP requires at least 12 complete reference rows.")
    seed = 42
    sampled = complete.sample(min(32, len(complete)), random_state=seed).copy()
    categories = {}
    for name in names:
        if schema[name] == "category":
            categories[name] = sorted(sampled[name].astype(str).unique().tolist())
            sampled[name] = sampled[name].astype(str).map({value: index for index, value in enumerate(categories[name])})
    sampled = sampled.astype(float)
    background, evaluation = sampled.iloc[:8], sampled.iloc[8:]
    chosen = None
    if task == "classification":
        if not hasattr(pipeline, "predict_proba"):
            raise ValueError("This classifier does not expose probabilities.")
        classes = list(pipeline.classes_)
        chosen = label or classes[0]
        if chosen not in classes:
            raise ValueError("Choose a class present in the fitted estimator.")
        class_index = classes.index(chosen)

    def outcome(matrix):
        frame = pd.DataFrame(matrix, columns=names).reindex(columns=list(all_schema))
        for name, levels in categories.items():
            frame[name] = [levels[int(value)] for value in frame[name]]
        frame = standardize_frame(frame, all_schema)
        if chosen is not None:
            return pipeline.predict_proba(frame)[:, class_index]
        return pipeline.predict(frame)

    explainer = shap.PermutationExplainer(outcome, np.asarray(background), feature_names=names, seed=seed)
    explained = explainer(np.asarray(evaluation), max_evals=3 * (2 * len(names) + 1), silent=True)
    values = explained.values
    bias = float(explained.base_values[0])
    waterfall = []
    running = bias
    for index in np.argsort(-np.abs(values[0])):
        effect = float(values[0, index])
        waterfall.append({"feature": names[index], "value": evaluation.iloc[0, index],
                          "value_label": categories[names[index]][int(evaluation.iloc[0, index])]
                          if names[index] in categories else str(evaluation.iloc[0, index]),
                          "start": running, "effect": effect, "end": running + effect})
        running += effect
    column = names.index(feature)
    partial = []
    quantiles = (np.arange(len(categories[feature])) if feature in categories else
                 np.unique(np.quantile(complete[feature], np.linspace(.05, .95, 13))))
    for point in quantiles:
        modified = evaluation.copy()
        modified[feature] = point
        partial.append({"x": point, "y": np.mean(outcome(modified.to_numpy()))})
    return clean({
        "output": f"Probability of {chosen}" if chosen is not None else "Predicted value",
        "features": names, "category_levels": categories,
        "summary": [{"feature": name, "importance": np.abs(values[:, i]).mean()} for i, name in enumerate(names)],
        "baseline": bias, "prediction": outcome(np.asarray(evaluation.iloc[:1]))[0], "waterfall": waterfall,
        "dependence": [{"x": x, "y": value} for x, value in zip(evaluation[feature], values[:, column])],
        "partial": partial, "samples": len(evaluation),
    })
