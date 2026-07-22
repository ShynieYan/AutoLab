import pytest
from fastapi import HTTPException
from app.api import routes_settings
from app.schemas.p0 import SettingsPreview

def test_legacy_connection_endpoint_is_explicitly_retired():
    with pytest.raises(HTTPException) as captured:
        routes_settings.test_connection(SettingsPreview())
    assert captured.value.status_code==410
    assert "/api/settings/llm/test-connection" in captured.value.detail
