import numpy as np
from sklearn import metrics

from .data import clean


def binary_curves(truth, probabilities):
    fpr, tpr, _ = metrics.roc_curve(truth, probabilities, drop_intermediate=True)
    precision, recall, _ = metrics.precision_recall_curve(truth, probabilities)
    output = {}
    for key, horizontal, vertical in [("roc", fpr, tpr), ("pr", recall, precision)]:
        positions = np.linspace(0, len(horizontal) - 1, min(150, len(horizontal)), dtype=int)
        output[key] = [{"x": horizontal[index], "y": vertical[index]} for index in positions]
    return output


def probability_evaluation(pipeline, x, y, include_curves):
    probabilities = pipeline.predict_proba(x)
    classes = pipeline.classes_
    evaluated = []
    targets = [1] if len(classes) == 2 else range(len(classes))
    for index in targets:
        label = classes[index]
        truth = np.asarray(y) == label
        if np.all(truth) or not np.any(truth):
            continue
        scores = probabilities[:, index]
        item = {"label": label, "roc_auc": metrics.roc_auc_score(truth, scores),
                "average_precision": metrics.average_precision_score(truth, scores)}
        if include_curves:
            item.update(binary_curves(truth, scores))
        evaluated.append(item)
    # Keep aggregate comparisons consistent when a split omits any class.
    aggregate = {}
    if len(evaluated) == len(targets):
        aggregate = {"roc_auc": np.mean([item["roc_auc"] for item in evaluated]),
                     "pr_auc": np.mean([item["average_precision"] for item in evaluated]),
                     "log_loss": metrics.log_loss(y, probabilities, labels=classes)}
    detail = {}
    if include_curves and evaluated:
        if len(classes) == 2:
            detail = {"positive_class": classes[1], **{key: evaluated[0][key] for key in ("roc", "pr")}}
            truth = np.asarray(y) == classes[1]
            aggregate["brier_score"] = metrics.brier_score_loss(truth, probabilities[:, 1])
            bins = np.minimum((probabilities[:, 1] * 10).astype(int), 9)
            detail["calibration_curve"] = [
                {"predicted": float(probabilities[bins == index, 1].mean()),
                 "observed": float(truth[bins == index].mean()), "count": int(sum(bins == index))}
                for index in range(10) if np.any(bins == index)
            ]
            detail["threshold_analysis"] = [
                {"threshold": float(threshold),
                 "precision": metrics.precision_score(truth, probabilities[:, 1] >= threshold, zero_division=0),
                 "recall": metrics.recall_score(truth, probabilities[:, 1] >= threshold, zero_division=0),
                 "f1": metrics.f1_score(truth, probabilities[:, 1] >= threshold, zero_division=0),
                 "confusion": metrics.confusion_matrix(truth, probabilities[:, 1] >= threshold, labels=[False, True])}
                for threshold in np.linspace(0, 1, 21)
            ]
        else:
            detail = {"probability_curves": evaluated}
    return aggregate, detail


def supervised(task, pipeline, x, y, *, include_curves=True):
    predicted = pipeline.predict(x)
    intervals = {}
    if include_curves and len(y) >= 10:
        rng = np.random.default_rng(42)
        truth = np.asarray(y)
        samples = []
        for _ in range(200):
            positions = rng.integers(0, len(truth), len(truth))
            samples.append(float(np.mean(np.abs(truth[positions] - predicted[positions]))) if task == "regression"
                           else float(np.mean(truth[positions] == predicted[positions])))
        low, high = np.quantile(samples, [0.025, 0.975])
        intervals = {"metric": "mae" if task == "regression" else "accuracy", "low": float(low), "high": float(high),
                     "method": "200 paired percentile bootstrap resamples of held-out predictions", "level": 0.95}
    if task == "regression":
        score = metrics.r2_score(y, predicted, force_finite=False) if np.ptp(y) != 0 else None
        transformed_width = pipeline[:-1].transform(x.iloc[:1]).shape[1]
        final = pipeline[-1]
        if hasattr(final, "steps") and hasattr(final[0], "n_output_features_"):
            transformed_width = final[0].n_output_features_
        result = {
            "mae": metrics.mean_absolute_error(y, predicted), "mse": metrics.mean_squared_error(y, predicted),
            "rmse": metrics.root_mean_squared_error(y, predicted), "r2": score,
        }
        if score is not None and len(x) > transformed_width + 1:
            result["adjusted_r2"] = 1 - (1 - score) * (len(x) - 1) / (len(x) - transformed_width - 1)
        return clean(result), clean({"confidence_interval": intervals,
            "points": [{"actual": a, "predicted": p, "residual": a - p} for a, p in zip(y[:300], predicted[:300])]
        })
    labels = sorted(set(getattr(pipeline, "classes_", ())) | set(y) | set(predicted))
    result = {
        "accuracy": metrics.accuracy_score(y, predicted), "balanced_accuracy": metrics.balanced_accuracy_score(y, predicted),
        "f1_macro": metrics.f1_score(y, predicted, labels=labels, average="macro", zero_division=0),
        "f1_weighted": metrics.f1_score(y, predicted, labels=labels, average="weighted", zero_division=0),
        "precision": metrics.precision_score(y, predicted, labels=labels, average="macro", zero_division=0),
        "recall": metrics.recall_score(y, predicted, labels=labels, average="macro", zero_division=0),
    }
    detail = {
        "confidence_interval": intervals,
        "labels": labels,
        "confusion": metrics.confusion_matrix(y, predicted, labels=labels),
        "classification": [{"label": label, "precision": p, "recall": r, "f1": f, "support": n}
                           for label, p, r, f, n in zip(labels, *metrics.precision_recall_fscore_support(
                               y, predicted, labels=labels, zero_division=0))],
    }
    if hasattr(pipeline, "predict_proba") and set(y) <= set(pipeline.classes_):
        scores, curves = probability_evaluation(pipeline, x, y, include_curves)
        result.update(scores)
        detail.update(curves)
    return clean(result), clean(detail)


def unsupervised(task, code, pipeline, x, transformed, seed):
    model = pipeline[-1]
    if task == "reduction":
        embedding = model.embedding_ if code in {"tsne", "umap"} else model.transform(transformed)
        result = {"explained_variance": model.explained_variance_ratio_.sum()} if code == "pca" else {}
        return clean(result), clean({"points": [{"x": row[0], "y": row[1]} for row in embedding[:300]]})
    if code == "lof":
        # LOF novelty prediction is for new samples. The fitted observations have their own scores.
        labels = np.where(model.negative_outlier_factor_ < model.offset_, -1, 1)
    else:
        labels = model.labels_ if hasattr(model, "labels_") else pipeline.predict(x)
    unique, counts = np.unique(labels, return_counts=True)
    result = {"outliers": int(np.sum(labels == -1))} if task == "anomaly" else {}
    inliers = labels != -1
    if task == "clustering" and 1 < len(set(labels[inliers])) < sum(inliers):
        result = {
            "silhouette": metrics.silhouette_score(
                transformed[inliers], labels[inliers], sample_size=min(1500, sum(inliers)), random_state=seed
            ),
            "davies_bouldin": metrics.davies_bouldin_score(transformed[inliers], labels[inliers]),
            "calinski_harabasz": metrics.calinski_harabasz_score(transformed[inliers], labels[inliers]),
        }
    return clean(result), clean({
        "groups": [{"name": str(name), "count": count} for name, count in zip(unique, counts)],
        "points": [{"x": row[0], "y": row[1] if len(row) > 1 else 0, "label": label}
                   for row, label in zip(transformed[:300], labels[:300])],
    })
