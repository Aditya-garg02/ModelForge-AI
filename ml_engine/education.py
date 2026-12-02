"""Small reference implementations for the Learning Lab."""

import numpy as np


def linear_regression(x, y):
    x = np.asarray(x, dtype=float)
    design = np.column_stack([np.ones(len(x)), x])
    return np.linalg.lstsq(design, y, rcond=None)[0]


def linear_gradient_descent(x, y, rate=0.05, iterations=100):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    design = np.column_stack([np.ones(len(x)), x])
    weights = np.zeros(design.shape[1])
    losses = []
    for _ in range(iterations):
        residuals = design @ weights - y
        losses.append(np.mean(residuals**2))
        weights -= rate * 2 * design.T @ residuals / len(y)
    return weights, np.asarray(losses)


def logistic_regression(x, y, rate=0.1, iterations=300):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    design = np.column_stack([np.ones(len(x)), x])
    weights = np.zeros(design.shape[1])
    for _ in range(iterations):
        probability = 1 / (1 + np.exp(-np.clip(design @ weights, -50, 50)))
        weights -= rate * design.T @ (probability - y) / len(y)
    return weights


def knn(x, y, query, k=3):
    x, y = np.asarray(x), np.asarray(y)
    if not 1 <= k <= len(x):
        raise ValueError("Use between one and len(x) neighbors.")
    predictions = []
    for row in np.asarray(query):
        squared_distances = np.sum((x - row) ** 2, axis=1)
        nearest = np.argsort(squared_distances, kind="stable")[:k]
        classes, counts = np.unique(y[nearest], return_counts=True)
        predictions.append(classes[np.argmax(counts)])
    return np.asarray(predictions)


def kmeans(x, k, iterations=10, seed=42):
    x = np.asarray(x, dtype=float)
    if not 1 <= k <= len(x) or iterations < 1:
        raise ValueError("Choose a valid cluster and iteration count.")
    rng = np.random.default_rng(seed)
    centers = x[rng.choice(len(x), k, replace=False)].copy()
    for _ in range(iterations):
        labels = np.argmin(np.sum((x[:, None, :] - centers[None, :, :]) ** 2, axis=2), axis=1)
        for index in range(k):
            members = x[labels == index]
            if len(members):
                centers[index] = members.mean(axis=0)
    labels = np.argmin(np.sum((x[:, None, :] - centers[None, :, :]) ** 2, axis=2), axis=1)
    return centers, labels
