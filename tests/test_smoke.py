from app.config import CATALOG_DIR, load_azure_settings


def test_config_loads():
    assert CATALOG_DIR.name == "catalog_data"
    assert load_azure_settings().api_version
