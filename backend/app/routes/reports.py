import csv
import html
import io
import json

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response

from ..models import Dataset, DatasetVersion, Job
from ..pdf_report import report_pdf
from ..report_charts import diagnostics, svg
from .experiments import pack_experiment


def export_report(db, exp, file_type, *, include_shap=False):
    job = db.get(Job, exp.job_id)
    run = pack_experiment(exp, job)
    version = db.get(DatasetVersion, exp.dataset_version_id)
    dataset = db.get(Dataset, version.dataset_id)
    if include_shap:
        from ml_engine.data import decode
        from ml_engine.explain import explain_shap
        from ..services import load_model

        try:
            run["shap"] = explain_shap(load_model(exp), exp.result, exp.task, decode(version.data),
                                       next(iter(exp.result["schema"])))
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
    metrics = [[key, "Unavailable" if value is None else f"{value:.5g}"] for key, value in run["metrics"].items()]
    preprocess = {key: job.config[key] for key in (
        "impute", "encoding", "scaler", "outliers", "drop_duplicates", "log_columns", "drop_columns",
        "interaction_pairs", "selector"
    ) if key in job.config}
    recipe = " · ".join(f"{key.replace('_', ' ').capitalize()} {value}" for key, value in preprocess.items()
                        if value not in ([], None))
    splits = " · ".join(f"{key.capitalize()} {value}" for key, value in run.get("splits", {}).items())
    params = ", ".join(f"{key} = {value}" for key, value in run.get("parameters", job.config["params"]).items())
    notes = [
        ("Dataset", f"{dataset.name} v{version.version} · {version.profile['rows']} rows · "
         f"{version.profile['column_count']} columns · {version.profile['missing']} missing cells"),
        ("Evaluation", f"{run['basis']} · {run['task']} · {run['duration']:.2f} seconds\n{splits}"),
        ("Configuration", f"Target {job.config['target'] or 'none'} · Seed {job.config['seed']} · "
         f"Selection metric {run.get('primary_metric', 'none')}\n{params or 'Estimator defaults'}"),
        ("Preprocessing", recipe),
        ("Model comparison", "\n".join(
            f"{row['algorithm']}: {row['error']}" if row.get("error") else
            f"{row['algorithm']}: CV {row['cv']:.4g} / validation {row['validation']:.4g}"
            for row in run.get("leaderboard", [])
        ) or "No candidate comparison for this run."),
        ("Feature importance", "Validation score change after independently shuffling a feature. "
         "Feature importance describes model sensitivity, and does not establish causality."),
        ("Limitations", "Results depend on the dataset and split. Permutation importance measures score sensitivity. "
         "Validate performance on representative data before treating this model as ready for deployment."),
    ]
    detail = run.get("detail", {})
    for title, key in [("Confidence interval", "confidence_interval"), ("Confusion matrix", "confusion"),
                       ("Per-class evaluation", "classification"), ("Threshold diagnostics", "threshold_analysis"),
                       ("Calibration bins", "calibration_curve")]:
        if detail.get(key):
            notes.append((title, json.dumps(detail[key], ensure_ascii=False, indent=2)))
    notes.append(("Calibration method", f"{run.get('calibration', 'none')} · "
                  f"{run.get('calibration_rows', 0)} separate calibration rows. "
                  "Bootstrap intervals describe held-out sampling uncertainty, not future distribution shifts."))
    if run.get("shap"):
        shap = run["shap"]
        notes.extend([
            ("SHAP output and baseline", f"{shap['output']} · baseline {shap['baseline']} · prediction {shap['prediction']}"),
            ("SHAP summary", json.dumps(shap["summary"], ensure_ascii=False, indent=2)),
            ("SHAP waterfall", json.dumps(shap["waterfall"], ensure_ascii=False, indent=2)),
            ("SHAP limitations", "Bounded permutation estimates on original input features. "
             "Background choice affects attributions. Dependence is descriptive and does not establish causality."),
        ])
    plots = diagnostics(run)
    if file_type == "json":
        payload = jsonable_encoder({"configuration": job.config, "experiment": run, "charts": plots})
        body, content = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), "application/json"
    elif file_type == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["metric", "value"])
        writer.writerows(metrics)
        body, content = output.getvalue(), "text/csv"
    elif file_type == "html":
        e = html.escape
        table = "".join(f"<tr><th>{e(key)}</th><td>{e(value)}</td></tr>" for key, value in metrics)
        features = run.get("permutation", [])
        sections = "".join(f"<section><h2>{e(title)}</h2><pre>{e(value)}</pre></section>" for title, value in notes)
        max_importance = max((abs(row["importance"]) for row in features), default=1) or 1
        chart = "".join(
            f"<div class='bar'><span>{e(row['feature'])}</span><meter min='0' max='1' "
            f"value='{abs(row['importance']) / max_importance:.5f}'></meter><span>{row['importance']:.4g}</span></div>"
            for row in features[:12]
        )
        body, content = (
            "<!doctype html><html lang='en'><meta charset='utf-8'><title>ModelForge experiment</title>"
            "<style>body{max-width:900px;margin:3rem auto;padding:1rem;color:#1a162a;font:16px system-ui}"
            "h1,h2{color:#493298}pre{white-space:pre-wrap;background:#f1edf9;padding:1rem}"
            "th,td{text-align:left;padding:.4rem 1rem;border-bottom:1px solid #ddd}"
            ".bar{display:grid;grid-template-columns:2fr 2fr 1fr;gap:1rem;align-items:center}"
            "meter{width:100%}</style>"
            f"<main><p>MODELFORGE AI / EXPERIMENT REPORT</p><h1>{e(run['name'])}</h1><table>{table}</table>"
            f"{sections}{('<h2>Permutation importance</h2>' + chart) if chart else ''}"
            f"{''.join(svg(plot) for plot in plots)}</main></html>", "text/html",
        )
    elif file_type == "pdf":
        sections = [("Metrics", "\n".join(f"{key}: {value}" for key, value in metrics)), *notes]
        body, content = report_pdf(run["name"], sections, run.get("permutation", []), plots), "application/pdf"

    else:
        raise HTTPException(404, "Choose PDF, HTML, CSV or JSON.")
    return Response(body, media_type=content,
                    headers={"Content-Disposition": f"attachment; filename=experiment-{exp.id}.{file_type}"})
