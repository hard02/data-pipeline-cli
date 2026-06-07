import os
import yaml
import pytest
from pathlib import Path

from src.common.config import (
    load_config,
    get_config,
    reset_config,
    AppConfig,
    load_schema_config
)
from src.common.exceptions import ConfigFileNotFoundError, InvalidConfigError

def test_load_config_default_fallback(temp_dir):
    config = load_config()
    assert isinstance(config, AppConfig)
    assert config.version == "1.0.0"

def test_load_config_explicit_file_not_found(temp_dir):
    with pytest.raises(ConfigFileNotFoundError):
        load_config(config_path=temp_dir / "non_existent.yaml")

def test_load_config_valid_file(temp_dir):
    config_data = {
        "version": "1.2.3",
        "ingestion": {"chunk_size": 5000}
    }
    config_path = temp_dir / "pipeline_config.yaml"
    with open(config_path, "w") as f:
        yaml.dump(config_data, f)
        
    config = load_config(config_path=config_path)
    assert config.version == "1.2.3"
    assert config.ingestion.chunk_size == 5000

def test_load_config_invalid_yaml(temp_dir):
    config_path = temp_dir / "bad.yaml"
    with open(config_path, "w") as f:
        f.write("bad:\n  yaml:\n- syntax")
    
    with pytest.raises(InvalidConfigError):
        load_config(config_path=config_path)

def test_env_overrides(monkeypatch):
    monkeypatch.setenv("DATAPIPELINE_INGESTION_CHUNK_SIZE", "1234")
    monkeypatch.setenv("DATAPIPELINE_ANOMALY_ZSCORE_THRESHOLD", "4.5")
    
    config = load_config()
    assert config.ingestion.chunk_size == 1234
    assert config.anomaly.zscore_threshold == 4.5

def test_get_config_singleton():
    reset_config()
    c1 = get_config()
    c2 = get_config()
    assert c1 is c2
