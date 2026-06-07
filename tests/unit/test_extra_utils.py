import pytest
from src.common.utils import duration_ms, format_bytes, generate_id, get_actor, get_session_id
from datetime import datetime, timedelta

def test_duration_ms():
    start = datetime.utcnow() - timedelta(seconds=1)
    end = datetime.utcnow()
    assert 900 <= duration_ms(start, end) <= 1100
    
def test_format_bytes():
    assert format_bytes(500) == "500.0 B"
    assert format_bytes(1024) == "1.0 KB"
    assert format_bytes(1048576) == "1.0 MB"

def test_generate_id():
    assert len(generate_id()) > 10

def test_get_actor():
    assert get_actor() is not None

def test_get_session_id():
    assert get_session_id() is not None
