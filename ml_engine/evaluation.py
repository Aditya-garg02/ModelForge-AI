import numpy as np
from sklearn import metrics
from sklearn.preprocessing import label_binarize

from .data import clean


def supervised(task, pipeline, x, y):
    predicted = pipeline.predict(x)
    if task == "regression":
        score = metrics.r2_score(y, predicted)
        transformed_width = pipeline[:-1].transform(x.iloc[:1]).shape[1]
        final = pipeline[-1]
        if hasattr(final, "steps") and hasattr(final[0], "n_output_features_"):
            transformed_width = final[0].n_output_features_
        result = {
            "mae": metrics.mean_absolute_error(y, predicted), "mse": metrics.mean_squared_error(y, predicted),
            "rmse": metrics.root_mean_squared_error(y, predicted), "r2": score,
        }
        if len(x) > transformed_width + 1:
            result["adjusted_r2"] = 1 - (1 - score) * (len(x) - 1) / (len(x) - transformed_width - 1)
        return clean(result), clean({
            "points": [{"actual": a, "predicted": p, "residual": a - p} for a, p in zip(y[:300], predicted[:300])]
        })
    result = {
        "accuracy": metrics.accuracy_score(y, predicted), "balanced_accuracy": metrics.balanced_accuracy_score(y, predicted),
        "f1_macro": metrics.f1_score(y, predicted, average="macro", zero_division=0),
        "f1_weighted": metrics.f1_score(y, predicted, average="weighted", zero_division=0),
        "precision": metrics.precision_score(y, predicted, average="macro", zero_division=0),
        "recall": metrics.recall_score(y, predicted, average="macro", zero_division=0),
    }
    labels = sorted(set(y) | set(predicted))
    detail = {
        "labels": labels,
        "confusion": metrics.confusion_matrix(y, predicted, labels=labels),
        "classification": [{"label": label, "precision": p, "recall": r, "f1": f, "support": n}
                           for label, p, r, f, n in zip(labels, *metrics.precision_recall_fscore_support(
                               y, predicted, labels=labels, zero_division=0))],
    }
    if hasattr(pipeline, "predict_proba") and set(y) == set(pipeline.classes_):
        proba = pipeline.predict_proba(x)
        classes = pipeline.classes_
        if len(classes) == 2:
            binary = np.asarray(y) == classes[1]
            positive = proba[:, 1]
            result["roc_auc"] = metrics.roc_auc_score(binary, positive)
            result["pr_auc"] = metrics.average_precision_score(binary, positive)
            fpr, tpr, _ = metrics.roc_curve(binary, positive, drop_intermediate=True)
            prec, recall, _ = metrics.precision_recall_curve(binary, positive)
            detail["positive_class"] = classes[1]
            for key, left, right in [("roc", fpr, tpr), ("pr", recall, prec)]:
                sampled = np.linspace(0, len(left) - 1, min(150, len(left)), dtype=int)
                detail[key] = [{"x": left[i], "y": right[i]} for i in sampled]
        else:
            result["roc_auc"] = metrics.roc_auc_score(y, proba, labels=classes, multi_class="ovr", average="macro")
            result["pr_auc"] = metrics.average_precision_score(label_binarize(y, classes=classes), proba, average="macro")
    return clean(result), clean(detail)


def unsupervised(task, code, pipeline, x, transformed, seed):
    model = pipeline[-1]
    if task == "reduction":
        embedding = model.embedding_ if code == "tsne" else model.transform(transformed)
        result = {"explained_variance": model.explained_variance_ratio_.sum()} if code == "pca" else {}
        return clean(result), clean({"points": [{"x": row[0], "y": row[1]} for row in embedding[:300]]})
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
