"""Descriptive dataset guidance, independent of fitted model selection."""

import numpy as np

from .data import clean, numeric_columns, profile


def assess(frame, target=None):
    if target is not None and target not in frame:
        raise ValueError("Choose a target present in this dataset version.")
    summary = profile(frame)
    missing_fraction = summary["missing"] / max(1, frame.size)
    duplicate_fraction = summary["duplicates"] / max(1, len(frame))
    constant = [name for name in frame if frame[name].nunique() <= 1 and name != target]
    numbers = numeric_columns(frame)
    outliers = {}
    recommendations = []
    warnings = []
    for name in numbers:
        values = frame[name].dropna()
        q1, q3 = values.quantile([.25, .75])
        spread = q3 - q1
        outliers[name] = int(((values < q1 - 1.5 * spread) | (values > q3 + 1.5 * spread)).sum())
    for name in frame:
        count = int(frame[name].isna().sum())
        if count:
            strategy = "median imputation" if name in numbers else "most-frequent imputation with unknown categories ignored"
            recommendations.append(f"{name} has {count} missing values. Review {strategy} within training folds.")
        if name != target and frame[name].nunique() >= max(20, .95 * len(frame)):
            warnings.append(f"{name} is nearly unique. Check identifiers and suitability for generalization.")
    if constant:
        recommendations.append("Review constant columns for removal: " + ", ".join(constant))
    if summary["duplicates"]:
        warnings.append("Repeated observations can cross random split boundaries. Review duplicates and related groups.")
    suggested_task = None
    imbalance = None
    algorithms = []
    if target is not None:
        labels = frame[target].dropna()
        suggested_task = "regression" if target in numbers and labels.nunique() > 20 else "classification"
        algorithms = ["ridge", "random_forest", "gradient_boosting"] if suggested_task == "regression" else [
            "logistic", "random_forest", "hist_gradient_boosting"
        ]
        if suggested_task == "classification":
            counts = labels.value_counts()
            imbalance = {"counts": {str(key): int(value) for key, value in counts.items()},
                         "ratio": float(counts.max() / counts.min()) if len(counts) else None,
                         "minimum_class_rows": int(counts.min()) if len(counts) else 0}
            if len(counts) < 2 or len(counts) > 30 or counts.min() < 4:
                warnings.append("Classification requires 2–30 classes and at least four rows in every class.")
            elif imbalance["ratio"] >= 3:
                recommendations.append("Compare macro F1 and balanced accuracy. Review class weights or numeric-only fold-local SMOTE.")
        if target in numbers:
            for name in numbers:
                if name != target and frame[name].nunique() > 1:
                    correlation = frame[[name, target]].corr().iloc[0, 1]
                    if np.isfinite(correlation) and abs(correlation) > .995:
                        warnings.append(f"{name} is almost perfectly correlated with the target. Check for target leakage.")
        for name in frame:
            if name != target and frame[name].equals(frame[target]):
                warnings.append(f"{name} duplicates the target. Remove it before training.")
    if len(frame) < 100:
        warnings.append("Small datasets can produce unstable evaluation. Review repeated validation and confidence limits.")
    return clean({
        "score": round(100 * max(0, 1 - .6 * missing_fraction - .25 * duplicate_fraction
                                - .15 * len(constant) / max(1, len(frame.columns)))),
        "score_basis": "Descriptive score = 100 × (1 − 0.60 × missing-cell fraction − 0.25 × duplicate-row fraction "
                       "− 0.15 × constant-feature fraction). It measures these three properties only.",
        "rows": len(frame), "target": target, "suggested_task": suggested_task,
        "task_guidance": "Confirm the task using the target's meaning. Numeric class labels can resemble regression.",
        "class_imbalance": imbalance, "outliers": outliers, "constant_columns": constant,
        "recommendations": recommendations, "warnings": warnings, "algorithms": algorithms,
        "template": {"impute": "median", "encoding": "onehot", "scaler": "robust" if any(outliers.values()) else "standard",
                     "outliers": "keep"},
        "limitations": "Exploratory checks use this dataset version. They do not establish model accuracy or rule out leakage. "
                        "Transformation statistics are fitted separately inside training folds.",
    })


def compare_versions(before, after):
    old, new = profile(before), profile(after)
    return {
        "rows_delta": new["rows"] - old["rows"],
        "missing_delta": new["missing"] - old["missing"],
        "duplicate_delta": new["duplicates"] - old["duplicates"],
        "added_columns": [name for name in after if name not in before],
        "removed_columns": [name for name in before if name not in after],
        "type_changes": [{"column": name, "before": str(before[name].dtype), "after": str(after[name].dtype)}
                         for name in before if name in after and before[name].dtype != after[name].dtype],
    }
