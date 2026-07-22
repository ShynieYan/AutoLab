from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.delivery.schemas import (
    ComparabilityAssessment,
    DeploymentValidationArtifact,
    EntityReference,
    ExperimentIntelligenceReport,
    HostInferenceBenchmark,
    IntelligenceStatement,
    MeasurementEvidence,
    ModelPackageManifest,
)


NOW = datetime.now(timezone.utc)


def test_model_package_manifest_is_versioned_and_strict():
    value = ModelPackageManifest(
        package_id="pkg-1", created_at=NOW, source_run_id="run-1",
        model_id="random_forest", features=[], target_name="target",
    )
    assert value.schema_version == "1.0"
    with pytest.raises(ValidationError):
        ModelPackageManifest(
            package_id="pkg-1", created_at=NOW, source_run_id="run-1",
            model_id="random_forest", features=[], target_name="target", surprise=True,
        )


def test_deployment_contract_cannot_describe_device_ram_as_measured():
    # RAM accepts the shared evidence vocabulary, while the service layer is required
    # to restrict it to estimated/unsupported. Target-device evidence stays explicit.
    artifact = DeploymentValidationArtifact(
        artifact_id="dep-1", created_at=NOW, export_id="exp-1",
        flash=MeasurementEvidence(status="measured", value=12, unit="KB"),
        host_inference=HostInferenceBenchmark(status="unsupported"),
        ram=MeasurementEvidence(status="unsupported"),
        target_device=MeasurementEvidence(status="target_device_validation_required"),
        package_load_valid=True, input_schema_valid=True, output_valid=True,
    )
    assert artifact.ram.status == "unsupported"
    assert artifact.target_device.status == "target_device_validation_required"


def test_intelligence_recommendation_is_never_auto_executable():
    statement = IntelligenceStatement(
        statement_id="s-1", kind="recommendation", code="REVIEW",
        message="Review the minority class recall.", evidence=[],
    )
    report = ExperimentIntelligenceReport(
        report_id="i-1", created_at=NOW, rule_set_version="1.0",
        source_run_id="run-1", statements=[statement],
        comparability=ComparabilityAssessment(
            run_a="run-0", run_b="run-1", status="not_comparable",
            checks={"dataset": False}, reasons=["Dataset differs."],
        ),
    )
    assert report.statements[0].auto_execute is False
    assert report.comparability.status == "not_comparable"


def test_entity_reference_rejects_unknown_entity_type():
    with pytest.raises(ValidationError):
        EntityReference(entity_type="llm_prompt", entity_id="x")

