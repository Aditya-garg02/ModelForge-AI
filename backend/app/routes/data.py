import csv
import xml.etree.ElementTree as xml
import zipfile
from pathlib import PurePosixPath
from threading import Lock

from defusedxml.common import DefusedXmlException
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from openpyxl.utils.exceptions import InvalidFileException
from pandas.errors import EmptyDataError, ParserError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from datasets.catalog import CATALOG, listing, sample
from ml_engine.data import decode, explore, numeric_columns, spreadsheet_csv
from ml_engine.preprocessing import pipeline_for, standardize_frame
from ml_engine.quality import assess, compare_versions

from ..auth import DEMO_ID, rate_limit, workspace
from ..config import settings
from ..db import get_db
from ..models import Dataset, DatasetVersion, Workspace
from ..schemas import DatasetUpdate, TrainingConfig
from ..services import activity, dataset_from_bytes

router = APIRouter(prefix="/datasets", tags=["Datasets"])
uploads = Lock()


def get_dataset(db, dataset_id, owner, *, write=False):
    allowed = [owner] if write else [owner, DEMO_ID]
    row = db.scalar(select(Dataset).where(Dataset.id == dataset_id, Dataset.workspace_id.in_(allowed),
                                          Dataset.deleted.is_(False)))
    if row is None:
        raise HTTPException(404, "Dataset not found.")
    return row


def get_version(db, version_id, owner):
    result = db.execute(select(DatasetVersion, Dataset).join(Dataset).where(
        DatasetVersion.id == version_id, Dataset.workspace_id.in_([owner, DEMO_ID]), Dataset.deleted.is_(False)
    )).first()
    if result is None:
        raise HTTPException(404, "Dataset version not found.")
    return result


def pack(dataset, version):
    return {"id": dataset.id, "name": dataset.name, "target": dataset.target, "source": dataset.source,
            "demo": dataset.workspace_id == DEMO_ID, "created_at": dataset.created_at, "version_id": version.id,
            "version": version.version, "profile": version.profile}


def latest(db, owner):
    versions = select(DatasetVersion.dataset_id, func.max(DatasetVersion.version).label("version")).group_by(
        DatasetVersion.dataset_id).subquery()
    return db.execute(select(Dataset, DatasetVersion).join(DatasetVersion).join(
        versions, (versions.c.dataset_id == Dataset.id) & (versions.c.version == DatasetVersion.version)
    ).where(Dataset.workspace_id.in_([owner, DEMO_ID]), Dataset.deleted.is_(False)).order_by(Dataset.created_at.desc()))


@router.get("")
def list_datasets(space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    return [pack(dataset, version) for dataset, version in latest(db, space.id)]


@router.get("/samples")
def samples():
    return listing()


@router.post("/samples/{key}", status_code=201)
def import_sample(key: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    if key not in CATALOG:
        raise HTTPException(404, "Sample not found.")
    name, _, _, contents = sample(key)
    with uploads:
        check_quota(db, space)
        try:
            dataset, version = dataset_from_bytes(db, space.id, f"{name}.csv", contents, source=key)
            db.commit()
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    return pack(dataset, version)


def check_quota(db, space, *, version=False):
    rate_limit(("upload", space.id), 12)
    limit = 6 if space.user_id is None else 35
    if not version and db.scalar(select(func.count()).select_from(Dataset).where(
        Dataset.workspace_id == space.id
    )) >= limit:
        raise HTTPException(409, f"This workspace has reached its {limit}-dataset retention limit.")


def upload_version(db, space, file, dataset=None):
    raw = file.file.read(settings().max_upload_mb * 1024 * 1024 + 1)
    if len(raw) > settings().max_upload_mb * 1024 * 1024:
        raise HTTPException(413, "The file exceeds the upload limit.")
    name = PurePosixPath((file.filename or "upload").replace(chr(92), "/")).name
    try:
        output = dataset_from_bytes(db, space.id, name, raw, dataset=dataset)
        db.commit()
        return pack(*output)
    except IntegrityError as exc:
        raise HTTPException(409, "Another version was saved concurrently. Retry the upload.") from exc
    except (ValueError, TypeError, IndexError, KeyError, OSError, csv.Error, EmptyDataError, ParserError,
            zipfile.BadZipFile, InvalidFileException, xml.ParseError, DefusedXmlException) as exc:
        raise HTTPException(422, str(exc)[:300] or "The dataset could not be read.") from exc


@router.post("", status_code=201)
def upload(file: UploadFile = File(...), space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    with uploads:
        check_quota(db, space)
        return upload_version(db, space, file)


@router.post("/{dataset_id}/versions", status_code=201)
def version_upload(dataset_id: str, file: UploadFile = File(...), space: Workspace = Depends(workspace),
                         db: Session = Depends(get_db)):
    with uploads:
        check_quota(db, space, version=True)
        dataset = get_dataset(db, dataset_id, space.id, write=True)
        if db.scalar(select(func.count()).select_from(DatasetVersion).where(DatasetVersion.dataset_id == dataset.id)) >= 8:
            raise HTTPException(409, "This dataset has reached its version retention limit.")
        return upload_version(db, space, file, dataset)


@router.get("/{dataset_id}/versions")
def versions(dataset_id: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    dataset = get_dataset(db, dataset_id, space.id)
    return [pack(dataset, version) for version in db.scalars(select(DatasetVersion).where(
        DatasetVersion.dataset_id == dataset_id).order_by(DatasetVersion.version.desc()))]


@router.patch("/{dataset_id}")
def update(dataset_id: str, body: DatasetUpdate, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    dataset = get_dataset(db, dataset_id, space.id, write=True)
    if "target" in body.model_fields_set:
        version = db.scalar(select(DatasetVersion).where(DatasetVersion.dataset_id == dataset_id)
                            .order_by(DatasetVersion.version.desc()).limit(1))
        if body.target and body.target not in {column["name"] for column in version.profile["columns"]}:
            raise HTTPException(422, "The selected column does not exist in the latest version.")
        dataset.target = body.target
    if body.name:
        if not body.name.strip():
            raise HTTPException(422, "Enter a dataset name.")
        dataset.name = body.name.strip()
    db.commit()
    return {"id": dataset.id, "name": dataset.name, "target": dataset.target}


@router.delete("/{dataset_id}", status_code=204)
def delete(dataset_id: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    dataset = get_dataset(db, dataset_id, space.id, write=True)
    dataset.deleted = True
    activity(db, space.id, "dataset.deleted", dataset.name)
    db.commit()


@router.get("/versions/{version_id}/download")
def download(version_id: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    from fastapi.responses import Response

    version, _ = get_version(db, version_id, space.id)
    return Response(spreadsheet_csv(decode(version.data)), media_type="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=dataset-{version.id}.csv"})


@router.get("/versions/{version_id}")
def version_detail(version_id: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    version, dataset = get_version(db, version_id, space.id)
    return pack(dataset, version)


@router.get("/versions/{version_id}/explore")
def inspect_dataset(version_id: str, x: str | None = None, y: str | None = None,
                    space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    version, dataset = get_version(db, version_id, space.id)
    try:
        return explore(decode(version.data), x, y, dataset.target)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/preprocessing")
def preview(body: TrainingConfig, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    rate_limit(("preview", space.id), 20)
    version, _ = get_version(db, body.dataset_version_id, space.id)
    frame = decode(version.data)
    if body.drop_duplicates:
        frame = frame.drop_duplicates()
    labels = frame.pop(body.target) if body.target in frame else None
    if body.selector in {"rfe", "kbest", "mutual_information"} and labels is None:
        raise HTTPException(422, "Choose a target when previewing supervised feature selection.")
    if labels is not None:
        valid = labels.notna()
        labels, frame = labels[valid], frame[valid]
    frame = frame.sample(min(len(frame), 240), random_state=body.seed)
    if labels is not None:
        labels = labels.loc[frame.index]
    nums = numeric_columns(frame)
    schema = {name: "number" if name in nums else "category" for name in frame}
    try:
        pipeline = pipeline_for(frame, body)
        transformed = pipeline.fit_transform(standardize_frame(frame, schema), labels)
        return {"input_shape": list(frame.shape), "output_shape": list(transformed.shape),
                "source_rows": version.profile["rows"], "eligible_rows": int(valid.sum()) if labels is not None
                and not body.drop_duplicates else None, "preview": transformed[:8, :16].round(4).tolist()}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/versions/{version_id}/quality")
def quality(version_id: str, target: str | None = None, report: bool = False,
            space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    import json
    from fastapi.responses import Response

    rate_limit(("quality", space.id), 30)
    version, dataset = get_version(db, version_id, space.id)
    try:
        frame = decode(version.data)
        default_target = dataset.target if dataset.target in frame else None
        result = assess(frame, target if target is not None else default_target)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if report:
        return Response(json.dumps(result, allow_nan=False, indent=2), media_type="application/json",
                        headers={"Content-Disposition": f"attachment; filename=quality-{version.id}.json"})
    return result


@router.get("/versions/{version_id}/compare/{other_id}")
def comparison(version_id: str, other_id: str, space: Workspace = Depends(workspace), db: Session = Depends(get_db)):
    rate_limit(("quality", space.id), 30)
    after, dataset = get_version(db, version_id, space.id)
    before, previous = get_version(db, other_id, space.id)
    if dataset.id != previous.id:
        raise HTTPException(422, "Choose two versions of the same dataset.")
    return {"before_version": before.version, "after_version": after.version,
            **compare_versions(decode(before.data), decode(after.data))}
