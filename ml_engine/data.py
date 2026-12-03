import io
import csv
import json
import math
import zipfile
from pathlib import PurePath

import numpy as np
import pandas as pd
from openpyxl import load_workbook


def clean(value):
    if isinstance(value, np.ndarray):
        return clean(value.tolist())
    if isinstance(value, dict):
        return {str(key): clean(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [clean(item) for item in value]
    if isinstance(value, (np.integer, np.floating, np.bool_)):
        value = value.item()
    if value is pd.NA or value is pd.NaT or isinstance(value, float) and not math.isfinite(value):
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def numeric_columns(frame):
    return frame.select_dtypes(include="number").columns.tolist()


def spreadsheet_text(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def spreadsheet_csv(frame):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(spreadsheet_text(name) for name in frame.columns)
    for row in frame.itertuples(index=False, name=None):
        writer.writerow("" if pd.isna(item) else spreadsheet_text(item) for item in row)
    return output.getvalue()


def read_workbook(data, rows, columns):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members = archive.infolist()
        if len(members) > 256 or sum(item.file_size for item in members) > 16 * 1024 * 1024:
            raise ValueError("The uncompressed workbook exceeds the allowed size.")
        if len({item.filename for item in members}) != len(members) or any(item.flag_bits & 1 for item in members):
            raise ValueError("The workbook has duplicate or encrypted entries.")
    workbook = load_workbook(io.BytesIO(data), read_only=True, keep_links=False, data_only=True)
    try:
        if not workbook.worksheets:
            raise ValueError("The workbook has no data worksheet.")
        sheet = workbook.worksheets[0]
        if sheet.max_row and sheet.max_row > rows + 1:
            raise ValueError(f"The first worksheet exceeds the {rows:,}-row limit.")
        if sheet.max_column and sheet.max_column > columns:
            raise ValueError(f"The first worksheet exceeds the {columns}-column limit.")
        # Re-evaluate cell bounds while streaming. Bad dimension metadata must not hide
        # extra columns or trigger an unbounded padded allocation.
        sheet.reset_dimensions()
        records = sheet.iter_rows(max_col=columns + 1, max_row=rows + 2, values_only=True)
        headings = list(next(records, ()))
        while headings and headings[-1] is None:
            headings.pop()
        if not headings or len(headings) > columns or any(value is None for value in headings):
            raise ValueError("The first row needs non-empty column names within the column limit.")
        content = []
        for row in records:
            if any(value is not None for value in row[len(headings):]):
                raise ValueError("A worksheet row contains data without a column heading.")
            content.append(row[:len(headings)])
        while content and all(value is None for value in content[-1]):
            content.pop()
        return pd.DataFrame(content, columns=headings)
    finally:
        workbook.close()


def load_frame(filename, data, rows, columns):
    suffix = PurePath(filename).suffix.lower()
    if suffix == ".csv":
        records = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        header = next(records, [])
        if len(header) > columns:
            raise ValueError(f"The CSV exceeds the {columns}-column limit.")
        if len(set(name.strip() for name in header)) != len(header) or not all(name.strip() for name in header):
            raise ValueError("CSV column names must be non-empty and unique.")
        count = 0
        for record in records:
            if not record:
                continue
            if len(record) != len(header):
                raise ValueError(f"CSV record near line {records.line_num} has an unexpected number of fields.")
            count += 1
            if count > rows:
                raise ValueError(f"Use at most {rows:,} rows.")
        frame = pd.read_csv(io.BytesIO(data), nrows=rows + 1, encoding="utf-8-sig", keep_default_na=False,
                            na_values=[""])
    elif suffix == ".xlsx":
        frame = read_workbook(data, rows, columns)
    elif suffix == ".json":
        payload = json.loads(data)
        if not isinstance(payload, list) or not payload or any(
            not isinstance(row, dict) or any(isinstance(v, (list, dict)) for v in row.values()) for row in payload
        ):
            raise ValueError("JSON must contain an array of objects with scalar values.")
        if len(payload) > rows:
            raise ValueError(f"Use at most {rows:,} rows.")
        if len({key for row in payload for key in row}) > columns:
            raise ValueError(f"The JSON records exceed the {columns}-column limit.")
        frame = pd.DataFrame(payload)
    else:
        raise ValueError("Upload a CSV, XLSX, or JSON file.")
    if frame.empty or len(frame) > rows or len(frame.columns) > columns:
        raise ValueError(f"Use 1–{rows:,} rows and 1–{columns} columns.")
    frame.columns = [str(name).strip() for name in frame.columns]
    if len(set(frame.columns)) != len(frame.columns) or any(not name or len(name) > 160 for name in frame.columns):
        raise ValueError("Column names must be unique and contain 1–160 characters.")
    frame = frame.replace([np.inf, -np.inf], np.nan).infer_objects()
    return frame


def encode(frame):
    return frame.to_json(orient="table", index=False, double_precision=15).encode()


def decode(data):
    return pd.read_json(io.BytesIO(data), orient="table")


def profile(frame):
    numbers = set(numeric_columns(frame))
    return {
        "rows": len(frame), "column_count": len(frame.columns),
        "missing": int(frame.isna().sum().sum()), "duplicates": int(frame.duplicated().sum()),
        "memory_bytes": int(frame.memory_usage(deep=True).sum()),
        "columns": [
            {"name": name, "kind": "number" if name in numbers else "category",
             "missing": int(frame[name].isna().sum()), "unique": int(frame[name].nunique())}
            for name in frame.columns
        ],
        "preview": clean(frame.head(12).to_dict("records")),
    }


def histogram(series, bins=14):
    values = series.dropna().to_numpy()
    if not len(values):
        return []
    counts, edges = np.histogram(values, bins=min(bins, max(1, len(set(values)))))
    return clean([
        {"name": f"{lo:.4g}", "start": lo, "end": hi, "count": count}
        for lo, hi, count in zip(edges[:-1], edges[1:], counts)
    ])


def explore(frame, x=None, y=None, target=None):
    numbers = numeric_columns(frame)
    x = x or (numbers[0] if numbers else frame.columns[0])
    if x not in frame or y is not None and y not in frame:
        raise ValueError("Select columns present in this dataset version.")
    series = frame[x].dropna()
    mode = series.mode()
    stats = {"count": len(series), "missing": int(frame[x].isna().sum()), "unique": int(series.nunique()),
             "mode": mode.iloc[0] if len(mode) else None}
    thresholds = None
    if x in numbers and len(series):
        q1, q3 = series.quantile([0.25, 0.75])
        spread = q3 - q1
        lower, upper = q1 - 1.5 * spread, q3 + 1.5 * spread
        inliers = series.between(lower, upper)
        thresholds = {"lower": series[inliers].min(), "upper": series[inliers].max(),
                      "q1": q1, "median": series.median(), "q3": q3}
        stats.update(mean=series.mean(), median=series.median(), std=series.std(), variance=series.var(),
                     q1=q1, q3=q3, skewness=series.skew(), kurtosis=series.kurt(),
                     outliers=int((~inliers).sum()))
    target_series = frame[target] if target in frame else None
    target_numeric = target in numbers and target_series.nunique() > 20
    target_dist = [] if target_series is None else (
        histogram(target_series) if target_numeric else
        [{"name": str(key), "count": count} for key, count in target_series.value_counts().head(20).items()]
    )
    sample = frame.sample(min(len(frame), 300), random_state=42)
    matrix_names = numbers[:24]
    corr = frame[matrix_names].corr()
    strongest = (frame[numbers].corrwith(frame[target]).drop(target).dropna().abs().nlargest(5).index.tolist()
                 if target in numbers and len(numbers) > 1 else [])
    observations = [f"{frame[x].isna().sum():,} rows are missing {x}."]
    if "outliers" in stats:
        observations.append(f"{stats['outliers']:,} observations fall outside the 1.5× IQR fences.")
    if target_dist and not target_numeric:
        most = target_dist[0]
        observations.append(f"{most['name']} represents {most['count'] / target_series.count():.1%} of labelled rows.")
    return clean({
        "column": x, "second": y, "statistics": stats, "numeric": x in numbers,
        "distribution": histogram(series) if x in numbers else
        [{"name": str(key), "count": count} for key, count in series.value_counts().head(20).items()],
        "box": thresholds, "scatter": sample[[x, y]].dropna().to_numpy() if y and x != y else [],
        "distribution_values": series.sample(min(len(series), 700), random_state=42).to_list() if x in numbers else [],
        "correlation": {"columns": matrix_names, "values": corr.to_numpy()},
        "target_distribution": target_dist, "target_columns": strongest, "observations": observations,
        "missing": frame.head(24).isna().to_numpy(),
    })
