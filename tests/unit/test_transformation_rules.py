import pytest
import pandas as pd
import numpy as np

from src.common.exceptions import TransformationError
from src.transformation.transforms.base_transform import BaseTransform
from src.transformation.transforms.column_transforms import (
    RenameColumnTransform,
    DropColumnTransform,
    TypeConversionTransform,
    DerivedFieldTransform,
    _resolve_dtype
)
from src.transformation.transforms.value_transforms import (
    StandardizeTransform,
    FilterRowsTransform,
    FillNullTransform
)

class DummyTransform(BaseTransform):
    @property
    def transform_name(self):
        return "dummy"
    @property
    def description(self):
        return "dummy desc"
    def apply(self, df, params, logger):
        pass

def test_base_transform_require_param():
    t = DummyTransform()
    assert t._require_param({"a": 1}, "a") == 1
    with pytest.raises(TransformationError, match="requires parameter 'b'"):
        t._require_param({"a": 1}, "b")
    with pytest.raises(TransformationError, match="must be int"):
        t._require_param({"a": "str"}, "a", expected_type=int)

def test_base_transform_assert_column_exists():
    t = DummyTransform()
    df = pd.DataFrame({"col": [1, 2]})
    t._assert_column_exists(df, "col")
    with pytest.raises(TransformationError, match="not found in DataFrame"):
        t._assert_column_exists(df, "missing")

def test_base_transform_repr():
    t = DummyTransform()
    assert repr(t) == "DummyTransform(name='dummy')"

def test_base_transform_default_validate():
    t = DummyTransform()
    t.validate_params({})


def test_rename_column_transform(mock_logger):
    df = pd.DataFrame({"old_name": [1, 2, 3]})
    transform = RenameColumnTransform()
    
    res = transform.apply(df, {"from": "old_name", "to": "new_name"}, mock_logger)
    assert "new_name" in res.columns
    assert "old_name" not in res.columns
    assert list(res["new_name"]) == [1, 2, 3]
    
    with pytest.raises(TransformationError, match="requires parameter 'from'"):
        transform.apply(df, {"to": "new"}, mock_logger)
    with pytest.raises(TransformationError, match="requires parameter 'to'"):
        transform.apply(df, {"from": "old_name"}, mock_logger)
        
    with pytest.raises(TransformationError, match="'from' must be a non-empty string"):
        transform.apply(df, {"from": "", "to": "new"}, mock_logger)
    with pytest.raises(TransformationError, match="'to' must be a non-empty string"):
        transform.apply(df, {"from": "old", "to": "   "}, mock_logger)
        
    with pytest.raises(TransformationError, match="not found in DataFrame"):
        transform.apply(df, {"from": "missing", "to": "new"}, mock_logger)
        
    assert transform.transform_name == "rename_column"
    assert "Rename" in transform.description


def test_drop_column_transform(mock_logger):
    df = pd.DataFrame({"col1": [1], "col2": [2], "col3": [3]})
    transform = DropColumnTransform()
    
    res = transform.apply(df, {"columns": ["col1", "col3"]}, mock_logger)
    assert "col1" not in res.columns
    assert "col3" not in res.columns
    assert "col2" in res.columns
    
    with pytest.raises(TransformationError, match="requires parameter 'columns'"):
        transform.apply(df, {}, mock_logger)
        
    with pytest.raises(TransformationError, match="'columns' list must not be empty"):
        transform.apply(df, {"columns": []}, mock_logger)
        
    with pytest.raises(TransformationError, match="all entries in 'columns' must be strings"):
        transform.apply(df, {"columns": ["col1", 123]}, mock_logger)
        
    res2 = transform.apply(df, {"columns": ["col1", "missing"]}, mock_logger)
    assert "col1" not in res2.columns
    
    assert transform.transform_name == "drop_columns"
    assert "Drop" in transform.description


def test_type_conversion_transform(mock_logger):
    df = pd.DataFrame({
        "int_col": ["1", "2", "3"],
        "float_col": ["1.1", "2.2", "not_a_float"],
        "bool_col": [0, 1, 0],
        "date_col": ["2023-01-01", "invalid_date", "2023-01-03"]
    })
    transform = TypeConversionTransform()
    
    res = transform.apply(df, {"column": "int_col", "target_type": "integer"}, mock_logger)
    assert pd.api.types.is_integer_dtype(res["int_col"])
    
    res = transform.apply(df, {"column": "float_col", "target_type": "float64", "errors": "coerce"}, mock_logger)
    assert pd.api.types.is_float_dtype(res["float_col"])
    assert pd.isna(res["float_col"][2])
    
    res = transform.apply(df, {"column": "bool_col", "target_type": "boolean"}, mock_logger)
    assert pd.api.types.is_bool_dtype(res["bool_col"])
    
    res = transform.apply(df, {"column": "date_col", "target_type": "datetime", "errors": "coerce"}, mock_logger)
    assert pd.api.types.is_datetime64_any_dtype(res["date_col"])
    assert pd.isna(res["date_col"][1])
    
    df_num = pd.DataFrame({"num": [1, 2, 3]})
    res = transform.apply(df_num, {"column": "num", "target_type": "string"}, mock_logger)
    assert pd.api.types.is_object_dtype(res["num"]) or pd.api.types.is_string_dtype(res["num"])
    
    with pytest.raises(TransformationError, match="cannot convert column"):
        transform.apply(df, {"column": "float_col", "target_type": "float64", "errors": "raise"}, mock_logger)

    with pytest.raises(TransformationError):
        transform.apply(df, {"column": "int_col", "target_type": "unknown_type"}, mock_logger)

    with pytest.raises(TransformationError, match="requires parameter"):
        transform.apply(df, {"column": "int_col"}, mock_logger)
        
    assert transform.transform_name == "type_conversion"
    assert "type" in transform.description.lower()

def test_resolve_dtype():
    assert _resolve_dtype("integer") == "int64"
    assert _resolve_dtype("string") == "object"
    assert _resolve_dtype("custom_type") == "custom_type"


def test_derived_field_transform(mock_logger):
    df = pd.DataFrame({"A": [1, 2, 3], "B": [4, 5, 6]})
    transform = DerivedFieldTransform()
    
    res = transform.apply(df, {"name": "C", "expression": "A + B"}, mock_logger)
    assert "C" in res.columns
    assert list(res["C"]) == [5, 7, 9]
    
    with pytest.raises(TransformationError, match="expression evaluation failed"):
        transform.apply(df, {"name": "C", "expression": "A + D"}, mock_logger)
        
    with pytest.raises(TransformationError, match="'name' must be a non-empty string"):
        transform.apply(df, {"name": "   ", "expression": "A + B"}, mock_logger)
    with pytest.raises(TransformationError, match="'expression' must be a non-empty string"):
        transform.apply(df, {"name": "C", "expression": "   "}, mock_logger)
        
    assert transform.transform_name == "derived_field"


def test_standardize_transform(mock_logger):
    df = pd.DataFrame({"text": ["hello WORLD", "FOO bar", "Baz"]})
    transform = StandardizeTransform()
    
    res = transform.apply(df, {"column": "text", "mode": "lower"}, mock_logger)
    assert list(res["text"]) == ["hello world", "foo bar", "baz"]
    
    res = transform.apply(df, {"column": "text", "mode": "upper"}, mock_logger)
    assert list(res["text"]) == ["HELLO WORLD", "FOO BAR", "BAZ"]
    
    res = transform.apply(df, {"column": "text", "mode": "title"}, mock_logger)
    assert list(res["text"]) == ["Hello World", "Foo Bar", "Baz"]
    
    with pytest.raises(TransformationError, match="'mode' must be one of"):
        transform.apply(df, {"column": "text", "mode": "invalid"}, mock_logger)
        
    assert transform.transform_name == "standardize"


def test_filter_rows_transform(mock_logger):
    df = pd.DataFrame({
        "num": [1, 2, 3, 4, 5],
        "text": ["apple", "banana", "cherry", None, "date"]
    })
    transform = FilterRowsTransform()
    
    res = transform.apply(df, {"column": "num", "operator": "eq", "value": 3}, mock_logger)
    assert len(res) == 1
    assert res["num"].iloc[0] == 3
    
    res = transform.apply(df, {"column": "num", "operator": "ne", "value": 3}, mock_logger)
    assert len(res) == 4
    
    res = transform.apply(df, {"column": "num", "operator": "gt", "value": 3}, mock_logger)
    assert len(res) == 2
    
    assert len(transform.apply(df, {"column": "num", "operator": "lt", "value": 3}, mock_logger)) == 2
    assert len(transform.apply(df, {"column": "num", "operator": "gte", "value": 3}, mock_logger)) == 3
    assert len(transform.apply(df, {"column": "num", "operator": "lte", "value": 3}, mock_logger)) == 3
    
    res = transform.apply(df, {"column": "text", "operator": "contains", "value": "a"}, mock_logger)
    assert len(res) == 3
    
    res = transform.apply(df, {"column": "text", "operator": "isnull"}, mock_logger)
    assert len(res) == 1
    
    res = transform.apply(df, {"column": "text", "operator": "notnull"}, mock_logger)
    assert len(res) == 4
    
    with pytest.raises(TransformationError, match="unsupported operator"):
        transform.apply(df, {"column": "num", "operator": "invalid", "value": 1}, mock_logger)
        
    with pytest.raises(TransformationError, match="'value' parameter is required"):
        transform.apply(df, {"column": "num", "operator": "eq"}, mock_logger)

    # test error mapping
    with pytest.raises(TransformationError):
        transform.apply(df, {"column": "num", "operator": "gt", "value": "str"}, mock_logger)
        
    assert transform.transform_name == "filter_rows"


def test_fill_null_transform(mock_logger):
    df = pd.DataFrame({
        "num": [1.0, None, 3.0],
        "cat": ["A", None, "A"],
        "empty_col": [None, None, None]
    })
    transform = FillNullTransform()
    
    res = transform.apply(df, {"column": "num", "strategy": "value", "value": 0.0}, mock_logger)
    assert res["num"][1] == 0.0
    
    res = transform.apply(df, {"column": "num", "strategy": "mean"}, mock_logger)
    assert res["num"][1] == 2.0
    
    res = transform.apply(df, {"column": "num", "strategy": "median"}, mock_logger)
    assert res["num"][1] == 2.0
    
    res = transform.apply(df, {"column": "cat", "strategy": "mode"}, mock_logger)
    assert res["cat"][1] == "A"
    
    res = transform.apply(df, {"column": "empty_col", "strategy": "mode"}, mock_logger)
    assert pd.isna(res["empty_col"][1])
    
    res = transform.apply(df, {"column": "num", "strategy": "forward_fill"}, mock_logger)
    assert res["num"][1] == 1.0
    
    res = transform.apply(df, {"column": "num", "strategy": "backward_fill"}, mock_logger)
    assert res["num"][1] == 3.0
    
    with pytest.raises(TransformationError, match="unsupported strategy"):
        transform.apply(df, {"column": "num", "strategy": "invalid"}, mock_logger)
        
    with pytest.raises(TransformationError, match="'value' parameter is required"):
        transform.apply(df, {"column": "num", "strategy": "value"}, mock_logger)
        
    with pytest.raises(TransformationError, match="failed on column"):
        transform.apply(df, {"column": "cat", "strategy": "mean"}, mock_logger)
        
    assert transform.transform_name == "fill_null"
