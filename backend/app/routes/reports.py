import csv
import html
import io
import json
from xml.sax.saxutils import escape

from fastapi import HTTPException
from fastapi.responses import Response
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..models import Dataset, DatasetVersion, Job
from .experiments import pack_experiment


def importance_chart(features):
    rows = features[:8]
    width = 410
    drawing = Drawing(width, 20 * len(rows) + 15)
    scale = 99 / (max(abs(row["importance"]) for row in rows) or 1)
    zero = 266
    for index, row in enumerate(rows):
        y = drawing.height - 22 - 20 * index
        value = row["importance"]
        drawing.add(String(0, y + 2, row["feature"][:32], fontName="Helvetica", fontSize=8,
                           fillColor=colors.HexColor("#2c2540")))
        drawing.add(Rect(zero + min(0, value * scale), y, abs(value * scale), 10,
                         fillColor=colors.HexColor("#7953c9" if value >= 0 else "#289a93"), strokeColor=None))
        drawing.add(String(405, y + 2, f"{value:.3g}", fontName="Helvetica", fontSize=8, textAnchor="end"))
    return drawing


def export_report(db, exp, file_type):
    job = db.get(Job, exp.job_id)
    run = pack_experiment(exp, job)
    version = db.get(DatasetVersion, exp.dataset_version_id)
    dataset = db.get(Dataset, version.dataset_id)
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
    if file_type == "json":
        body, content = json.dumps(job.config, indent=2), "application/json"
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
            f"{sections}{('<h2>Permutation importance</h2>' + chart) if chart else ''}</main></html>", "text/html",
        )
    elif file_type == "pdf":
        output = io.BytesIO()
        styles = getSampleStyleSheet()
        styles["Heading2"].spaceBefore, styles["Heading2"].spaceAfter = 7, 4
        styles["BodyText"].spaceBefore = 3
        story = [Paragraph("ModelForge AI", styles["Heading2"]), Paragraph(escape(run["name"]), styles["Title"])]
        table = Table([["Metric", "Value"], *metrics], colWidths=[210, 110])
        table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#5e43af")),
                                   ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                                   ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2eff9")])]))
        story.extend([table, Spacer(1, 14)])
        for title, value in notes:
            story.append(Paragraph(escape(title), styles["Heading2"]))
            for line in value.splitlines():
                story.append(Paragraph(escape(line), styles["BodyText"]))
            features = run.get("permutation", [])
            if title == "Feature importance" and features:
                story.append(importance_chart(features))

        def page_number(canvas, document):
            canvas.setFont("Helvetica", 9)
            canvas.setFillColor(colors.HexColor("#757185"))
            canvas.drawString(72, 38, "ModelForge AI / Experiment report")
            canvas.drawRightString(document.pagesize[0] - 72, 38, str(document.page))

        SimpleDocTemplate(output, title="ModelForge experiment report", topMargin=48, bottomMargin=60).build(
            story, onFirstPage=page_number, onLaterPages=page_number
        )
        body, content = output.getvalue(), "application/pdf"
    else:
        raise HTTPException(404, "Choose PDF, HTML, CSV or JSON.")
    return Response(body, media_type=content,
                    headers={"Content-Disposition": f"attachment; filename=experiment-{exp.id}.{file_type}"})
