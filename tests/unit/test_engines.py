import pytest
from unittest.mock import MagicMock, patch
import pandas as pd
from src.governance.engine import GovernanceEngine
from src.lineage.engine import LineageEngine
from src.reporting.engine import ReportingEngine
from src.ingestion.ingestor import DataIngestor
from src.common.models import *

def test_governance_engine(mock_config, db_manager, mock_logger, mock_dataset):
    engine = GovernanceEngine(mock_config, db_manager, mock_logger)
    
    res = engine.run(mock_dataset, owner="me", steward="you", domain="test", classification="public", correlation_id="c1")
    assert res.owner == "me"
    
def test_lineage_engine(mock_config, db_manager, mock_logger, mock_dataset):
    engine = LineageEngine(mock_config, db_manager, mock_logger)
    
    res = engine.record_pipeline_lineage(mock_dataset, ["ingest", "validate"], "c1")
    assert len(res) > 0
    
    graph = engine.get_lineage_graph(mock_dataset.dataset_id)
    assert graph.get_depth() >= 0
    assert graph.to_dict() is not None

def test_reporting_engine(mock_config, db_manager, mock_logger, mock_dataset):
    engine = ReportingEngine(mock_config, db_manager, mock_logger)
    
    with patch("src.reporting.engine.QualityReportGenerator") as mock_q:
        mock_q.return_value.generate.return_value = {"quality": "data"}
        with patch("src.reporting.formatters.json_formatter.JsonFormatter") as mock_f:
            mock_f.return_value.format.return_value = "{}"
            meta = engine.generate(report_type=ReportType.QUALITY, format=ReportFormat.JSON, dataset=mock_dataset)
            assert meta.report_type == ReportType.QUALITY

def test_ingestor(mock_config, db_manager, mock_logger):
    audit_repo = MagicMock()
    dataset_repo = MagicMock()
    ingestor = DataIngestor(db_manager, audit_repo, dataset_repo, mock_logger)
    
    with patch("src.ingestion.ingestor.Path.exists") as mock_exists:
        mock_exists.return_value = True
        with patch("src.ingestion.ingestor.CSVReader") as mock_reader:
            mock_reader.return_value.read_full.return_value = pd.DataFrame()
            mock_reader.return_value.metadata = IngestionMetadata(
                file_hash="fakehash",
                file_path="fake.csv",
                file_name="fake.csv",
                row_count=10,
                column_count=2,
                file_size_bytes=100,
                encoding="utf-8",
                delimiter=","
            )
            dataset, df = ingestor.ingest("fake.csv", mock_config, correlation_id="c1", actor="user1")
            assert dataset is not None
            assert df is not None
