import pytest
import pandas as pd
from pathlib import Path
from unittest.mock import Mock, patch, mock_open

from src.common.config import AppConfig
from src.common.models import (
    Dataset,
    SchemaDefinition,
    ColumnDefinition,
    ColumnConstraint,
    RuleResult,
    RuleType,
    Severity,
    QualityScore,
)
from src.validation.engine import ValidationEngine, _schema_from_dict, _compute_quality_score
from src.validation.rules.base_rule import BaseValidationRule
from src.persistence.database import DatabaseManager

class DummyRule(BaseValidationRule):
    @property
    def rule_name(self) -> str: return "dummy_rule"
    @property
    def rule_type(self) -> RuleType: return RuleType.QUALITY
    @property
    def severity(self) -> Severity: return Severity.ERROR
    def validate(self, df, schema, config):
        if config.get("fail"):
            return self._make_result(passed=False, message="failed", severity=Severity.ERROR)
        return self._make_result(passed=True, message="passed", total_count=1)

def test_schema_from_dict():
    raw = {
        "name": "test_schema",
        "version": "1.0",
        "description": "A test schema",
        "columns": [
            {
                "name": "id",
                "dtype": "int",
                "nullable": False,
                "unique": True,
                "description": "ID col",
                "tags": ["pii"],
                "is_sensitive": True,
                "constraints": [
                    {"constraint_type": "min", "value": 0, "message": "Min 0"},
                    {"constraint_type": "pattern", "value": ".*"}
                ]
            }
        ]
    }
    schema = _schema_from_dict(raw)
    assert schema.name == "test_schema"
    assert schema.version == "1.0"
    assert schema.description == "A test schema"
    assert len(schema.columns) == 1
    c = schema.columns[0]
    assert c.name == "id"
    assert c.dtype == "int"
    assert c.nullable is False
    assert c.unique is True
    assert c.description == "ID col"
    assert c.tags == ["pii"]
    assert c.is_sensitive is True
    assert len(c.constraints) == 2
    
    # Missing optional keys
    raw2 = {"columns": [{"name": "col2"}]}
    s2 = _schema_from_dict(raw2)
    assert s2.name == "unnamed_schema"
    assert s2.columns[0].dtype == "string"

def test_compute_quality_score():
    df = pd.DataFrame({"id": [1, 2, 3], "val": ["a", "b", "c"]})
    
    # 1. 100% everything
    results = [
        RuleResult(rule_name="required_columns", rule_type=RuleType.SCHEMA, passed=True, total_count=1, failed_count=0, severity=Severity.ERROR, message=""),
        RuleResult(rule_name="pattern_match", rule_type=RuleType.QUALITY, passed=True, total_count=3, failed_count=0, severity=Severity.ERROR, message="")
    ]
    score = _compute_quality_score(df, results, None)
    assert score.completeness == 1.0
    assert score.validity == 1.0
    assert score.consistency == 1.0
    assert score.uniqueness == 1.0
    assert score.overall == 1.0
    
    # 2. Empty dataset uniqueness edge case
    df_empty = pd.DataFrame({"id": [], "val": []})
    score_empty = _compute_quality_score(df_empty, results, None)
    assert score_empty.uniqueness == 1.0
    assert score_empty.completeness == 1.0
    
    # 3. Validity weighted total 0
    df_nulls = pd.DataFrame({"id": [1, 1, None], "val": ["a", "a", None]})
    results2 = [
        RuleResult(rule_name="required_columns", rule_type=RuleType.SCHEMA, passed=False, total_count=0, failed_count=0, severity=Severity.ERROR, message="")
    ]
    # No pattern rules -> falls back to overall validity
    score2 = _compute_quality_score(df_nulls, results2, None)
    assert score2.completeness == pytest.approx(4/6, abs=1e-5)
    assert score2.validity == 0.0 # weighted_total=0, passed=False -> 0.0
    assert score2.consistency == 0.0

def test_validation_engine_resolve_schema_path(tmp_path):
    config = AppConfig()
    config.validation.schema_dir = str(tmp_path)
    engine = ValidationEngine(config, Mock(), Mock())
    
    # explicit path exists
    explicit = tmp_path / "explicit.yml"
    explicit.write_text("name: explicit")
    assert engine._resolve_schema_path(str(explicit), "foo") == explicit
    
    # explicit path doesn't exist
    assert engine._resolve_schema_path("missing.yml", "foo") is None
    
    # default schema file exists
    config.validation.default_schema = "default.yml"
    default_f = tmp_path / "default.yml"
    default_f.write_text("name: default")
    assert engine._resolve_schema_path(None, "bar") == default_f

    # default schema file absolute path
    config.validation.default_schema = str(default_f)
    assert engine._resolve_schema_path(None, "bar") == default_f

def test_validation_engine_constraint_to_rule_config():
    engine = ValidationEngine(Mock(), Mock(), Mock())
    
    assert engine._constraint_to_rule_config("c", ColumnConstraint(constraint_type="pattern", value=".*"))
    assert engine._constraint_to_rule_config("c", ColumnConstraint(constraint_type="min", value=0))
    assert engine._constraint_to_rule_config("c", ColumnConstraint(constraint_type="max", value=100))
    assert engine._constraint_to_rule_config("c", ColumnConstraint(constraint_type="min_max", value={"min": 0, "max": 10}))
    assert engine._constraint_to_rule_config("c", ColumnConstraint(constraint_type="foreign_key", value={"reference_csv": "a.csv"}))
    assert engine._constraint_to_rule_config("c", ColumnConstraint(constraint_type="min_max", value="not_dict")) is None
    assert engine._constraint_to_rule_config("c", ColumnConstraint(constraint_type="foreign_key", value="not_dict")) is None
    assert engine._constraint_to_rule_config("c", ColumnConstraint(constraint_type="unknown", value="x")) is None

@patch("src.validation.engine.RuleRegistry.has_rule", return_value=True)
@patch("src.validation.engine.RuleRegistry.get", return_value=DummyRule())
def test_validation_engine_validate(mock_get, mock_has, tmp_path):
    config = AppConfig()
    config.validation.schema_dir = str(tmp_path)
    
    yml = tmp_path / "mydataset.yml"
    yml.write_text("""
name: mydataset
version: 1.0
columns:
  - name: id
    dtype: int
    nullable: false
    unique: true
  - name: val
    constraints:
      - constraint_type: pattern
        value: ".*"
""")
    
    logger = Mock()
    validation_repo = Mock()
    audit_repo = Mock()
    
    engine = ValidationEngine(
        config=config, 
        db=Mock(), 
        logger=logger,
        validation_repo=validation_repo,
        audit_repo=audit_repo
    )
    
    dataset = Dataset(source_path='/dev/null', name="mydataset")
    df = pd.DataFrame({"id": [1, 2], "val": ["a", "b"]})
    
    report = engine.validate(df, dataset, schema_path=None, correlation_id="c1")
    
    assert report.passed
    assert report.schema_name == "mydataset"
    assert report.total_rules > 0
    validation_repo.save.assert_called_once()
    audit_repo.save.assert_called_once()
    
    # Test fallback to no schema, mock `_build_rule_configs` to yield 1 unregistered rule
    with patch.object(engine, '_build_rule_configs', return_value=[{"rule_name": "unknown_rule", "config": {}}]):
        mock_has.return_value = False
        report_no_schema = engine.validate(df, Dataset(source_path='/dev/null', name="missing"), schema_path=None, correlation_id="c2")
        assert report_no_schema.passed
        assert report_no_schema.total_rules == 0
        assert report_no_schema.schema_name == ""

@patch("src.validation.engine.RuleRegistry.has_rule", return_value=True)
@patch("src.validation.engine.RuleRegistry.get")
def test_validation_engine_validate_exception_in_rule(mock_get, mock_has, tmp_path):
    class ExceptionRule(BaseValidationRule):
        @property
        def rule_name(self) -> str: return "ex_rule"
        @property
        def rule_type(self) -> RuleType: return RuleType.QUALITY
        @property
        def severity(self) -> Severity: return Severity.ERROR
        def validate(self, df, schema, config):
            raise ValueError("Something broke")
            
    mock_get.return_value = ExceptionRule()
    
    config = AppConfig()
    engine = ValidationEngine(config=config, db=Mock(), logger=Mock())
    dataset = Dataset(source_path='/dev/null', name="unknown")
    df = pd.DataFrame()
    
    with patch.object(engine, '_build_rule_configs', return_value=[{"rule_name": "ex_rule", "config": {}}]):
        report = engine.validate(df, dataset, schema_path=None, correlation_id="c1")
        
    assert not report.passed
    assert len(report.rule_results) == 1
    assert "Something broke" in report.rule_results[0].message
    
def test_validation_engine_schema_load_exception(tmp_path):
    config = AppConfig()
    config.validation.schema_dir = str(tmp_path)
    
    yml = tmp_path / "bad.yml"
    yml.write_text("invalid: yaml: [")
    
    engine = ValidationEngine(config=config, db=Mock(), logger=Mock())
    dataset = Dataset(source_path='/dev/null', name="bad")
    
    # Doesn't crash, returns report with no schema
    report = engine.validate(pd.DataFrame(), dataset, schema_path=str(yml), correlation_id="c")
    assert report.schema_name == ""
