import json
import asyncio
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from fastapi import HTTPException

from app.api import routes_exports
from app.delivery.export_service import ModelExportRecord, ModelExportService
from app.delivery.schemas import FeatureSchemaItem, ModelPackageFile, ModelPackageManifest


def _package(service: ModelExportService, run_id: str = "run-1") -> ModelExportRecord:
    export_id = "export_0123456789abcdef0123456789abcdef"
    package = service.root / export_id
    package.mkdir(parents=True)
    model = package / "model_bundle.pkl"
    model.write_bytes(b"trusted-model")
    model_checksum = service._sha(model)
    manifest = ModelPackageManifest(
        package_id=export_id,
        created_at=datetime.now(timezone.utc),
        source_run_id=run_id,
        model_id="logistic_regression",
        model_name="logistic_regression",
        features=[FeatureSchemaItem(name="age", dtype="float64")],
        target_name="label",
        label_mapping={"0": "negative", "1": "positive"},
        metric="macro_f1",
        score=0.91,
        model_file_checksum=model_checksum,
        package_checksum=model_checksum,
        files=[ModelPackageFile(path=model.name, size_bytes=model.stat().st_size, sha256=model_checksum)],
        load_validation_status="passed",
    )
    manifest_path = package / "manifest.json"
    manifest_path.write_text(manifest.model_dump_json(indent=2), "utf-8")
    value = ModelExportRecord(
        export_id=export_id, run_id=run_id, model_id="logistic_regression",
        status="created", file_name=f"autolab-model-package-{run_id}.zip",
        file_size_kb=1, checksum=model_checksum, manifest_summary="1 feature",
        package_path=str(package), manifest_path=str(manifest_path),
        created_at=datetime.now(timezone.utc),
    )
    service._save(value)
    return value


def test_registered_model_package_downloads_as_zip(tmp_path: Path, monkeypatch):
    service = ModelExportService(root=tmp_path)
    record = _package(service)
    monkeypatch.setattr(routes_exports, "default_model_export_service", service)
    response = routes_exports.download_model_package(record.run_id, record.export_id)
    assert response.media_type == "application/zip"
    assert "run-1" in response.headers["content-disposition"]
    async def body() -> bytes:
        return b"".join([chunk async for chunk in response.body_iterator])
    with ZipFile(BytesIO(asyncio.run(body()))) as archive:
        assert {"model_bundle.pkl", "manifest.json"} <= set(archive.namelist())
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["source_run_id"] == "run-1"
        assert manifest["model_id"] == "logistic_regression"
        assert manifest["features"][0]["name"] == "age"
        assert manifest["package_checksum"]


def test_model_package_download_rejects_wrong_run_missing_and_traversal(tmp_path: Path, monkeypatch):
    service = ModelExportService(root=tmp_path)
    record = _package(service)
    monkeypatch.setattr(routes_exports, "default_model_export_service", service)
    for run_id, export_id in [
        ("other", record.export_id),
        ("run-1", "export_missing"),
        ("run-1", "export_../../.env"),
    ]:
        try:
            routes_exports.download_model_package(run_id, export_id)
            raise AssertionError("unsafe or unregistered package was accepted")
        except HTTPException as exc:
            assert exc.status_code == 404
    Path(record.package_path, "model_bundle.pkl").unlink()
    try:
        routes_exports.download_model_package("run-1", record.export_id)
        raise AssertionError("tampered package was accepted")
    except HTTPException as exc:
        assert exc.status_code == 409
        assert "校验失败" in exc.detail


def test_deleted_package_keeps_missing_delivery_record(tmp_path: Path):
    service = ModelExportService(root=tmp_path)
    record = _package(service)
    for path in Path(record.package_path).iterdir():
        path.unlink()
    Path(record.package_path).rmdir()
    restored = service.get(record.export_id)
    assert restored is not None
    assert restored.status == "missing"
    assert "重新生成" in (restored.error or "")
