from datetime import datetime, timezone

from app.delivery.export_service import ModelExportRecord, ModelExportService


def test_list_for_run_restores_persisted_packages(tmp_path):
    service = ModelExportService(root=tmp_path)
    package = tmp_path / "export_first"
    package.mkdir()
    value = ModelExportRecord(
        export_id="export_first", run_id="run-1", model_id="model-a",
        status="completed", package_path=str(package),
        manifest_path=str(package / "manifest.json"),
        created_at=datetime.now(timezone.utc),
    )
    service._save(value)

    restored = service.list_for_run("run-1")
    assert len(restored) == 1
    assert restored[0].status == "missing"
    assert restored[0].error == "模型交付包文件已不存在，请重新生成模型交付包。"
    assert service.list_for_run("run-other") == []
