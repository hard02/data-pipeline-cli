import pytest
import pandas as pd
import uuid
from pathlib import Path

from src.transformation.engine import TransformationEngine
from src.common.models import Dataset
from src.common.utils import utc_now

def test_transformation_engine(db_manager, mock_config, mock_logger, mock_dataset, sample_dataframe, temp_dir):
    engine = TransformationEngine(mock_config, db_manager, mock_logger)
    
    # Define some steps
    steps = [
        {"transform": "rename_column", "params": {"from": "id", "to": "record_id"}},
        {"transform": "type_conversion", "params": {"column": "value", "target_type": "int"}},
    ]
    
    correlation_id = str(uuid.uuid4())
    
    # Run transformation
    transformed_df, run_record = engine.transform(
        sample_dataframe, mock_dataset, steps, correlation_id
    )
    
    assert run_record.status == "success"
    assert "record_id" in transformed_df.columns
    assert "id" not in transformed_df.columns
    assert transformed_df["value"].dtype == "int64" or transformed_df["value"].dtype == "int32"
    
    # Verify save
    assert run_record.output_path != ""
    assert Path(run_record.output_path).exists()
