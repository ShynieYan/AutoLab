from app.api.routes_settings import get_model_capabilities


def test_model_capability_api_reads_the_unified_registry() -> None:
    response = get_model_capabilities("classification")
    ids = {item["model_id"] for item in response.models}
    assert len(ids) == 8
    assert {"logistic_regression", "random_forest", "xgboost_classifier"} <= ids
    assert all(item["display_name_cn"] for item in response.models)
    assert all(item["task_type"] == "classification" for item in response.models)
    assert all("dependency_status" in item for item in response.models)
