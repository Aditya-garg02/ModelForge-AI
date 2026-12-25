"""Portable diagnostics shared by HTML, PDF and JSON exports."""

import html
import math


def diagnostics(run):
    detail, plots = run.get("detail", {}), []

    def add(title, rows, x="x", y="y", scatter=False):
        points = [(float(row[x]), float(row[y])) for row in rows if row.get(x) is not None and row.get(y) is not None]
        points = [(a, b) for a, b in points if math.isfinite(a) and math.isfinite(b)]
        if points:
            plots.append({"title": title, "x": x, "y": y, "points": points[:300], "scatter": scatter})

    add("ROC curve · false positive rate / true positive rate", detail.get("roc", []))
    add("Precision–recall curve · recall / precision", detail.get("pr", []))
    for item in detail.get("probability_curves", []):
        add(f"ROC · {item['label']} (one vs rest)", item.get("roc", []))
        add(f"Precision–recall · {item['label']} (one vs rest)", item.get("pr", []))
    add("Calibration · predicted probability / observed fraction", detail.get("calibration_curve", []), "predicted", "observed")
    if run["task"] == "regression":
        add("Actual / predicted", detail.get("points", []), "actual", "predicted", True)
        add("Predicted / residual", detail.get("points", []), "predicted", "residual", True)
    elif run["task"] not in {"classification", "regression"}:
        add("Fitted embedding", detail.get("points", []), scatter=True)
    add("Learning curve · rows / validation score", run.get("learning_curve", []), "rows", "validation")
    shap = run.get("shap", {})
    add("SHAP dependence", shap.get("dependence", []), scatter=True)
    add("Partial dependence", shap.get("partial", []))
    return plots


def coordinates(plot, left=55, bottom=30, width=430, height=150):
    points = plot["points"]
    xs, ys = zip(*points)
    low_x, high_x, low_y, high_y = min(xs), max(xs), min(ys), max(ys)
    scaled = [(left + (x - low_x) / (high_x - low_x or 1) * width,
               bottom + (y - low_y) / (high_y - low_y or 1) * height) for x, y in points]
    return scaled, (low_x, high_x, low_y, high_y)


def svg(plot):
    points, bounds = coordinates(plot)
    points = [(x, 210 - y) for x, y in points]
    title = html.escape(plot["title"])
    if plot["scatter"]:
        marks = "".join(f"<circle cx='{x:.3f}' cy='{y:.3f}' r='2'/>" for x, y in points)
    else:
        marks = "<polyline fill='none' points='" + " ".join(f"{x:.3f},{y:.3f}" for x, y in points) + "'/>"
    low_x, high_x, low_y, high_y = bounds
    return (f"<figure><figcaption>{title}</figcaption><svg viewBox='0 0 535 230' role='img' aria-label='{title}'>"
            "<path d='M55 30V180H485' fill='none' stroke='#888'/>"
            f"<g fill='#714cbb' stroke='#714cbb'>{marks}</g>"
            f"<text x='55' y='205'>{low_x:.3g}</text><text x='450' y='205'>{high_x:.3g}</text>"
            f"<text x='3' y='180'>{low_y:.3g}</text><text x='3' y='35'>{high_y:.3g}</text>"
            "</svg></figure>")
