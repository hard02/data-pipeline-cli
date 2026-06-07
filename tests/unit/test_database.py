import sqlite3
import pytest
from src.persistence.database import DatabaseManager, get_database, reset_database
from src.common.exceptions import DatabaseInitError

def test_database_initialization(temp_dir):
    db_path = temp_dir / "test.db"
    db_manager = DatabaseManager(db_path)
    
    assert not db_manager._initialised
    db_manager.initialise()
    assert db_manager._initialised
    assert db_path.exists()
    
    # Check tables were created
    with db_manager.connection() as conn:
        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in cursor.fetchall()]
        assert "datasets" in tables
        assert "audit_events" in tables
        
        # Check WAL mode is enabled
        cursor = conn.execute("PRAGMA journal_mode;")
        assert cursor.fetchone()[0].lower() == "wal"

def test_database_connection_commit_rollback(temp_dir):
    db_path = temp_dir / "test2.db"
    db = DatabaseManager(db_path)
    
    with db.connection() as conn:
        conn.execute("INSERT INTO datasets (dataset_id, name, source_path, ingested_at) VALUES ('1', 'test', 'path', 'now');")
    
    # Verify commit
    with db.connection() as conn:
        cursor = conn.execute("SELECT * FROM datasets WHERE dataset_id = '1';")
        assert cursor.fetchone() is not None

    # Trigger rollback
    with pytest.raises(Exception):
        with db.connection() as conn:
            conn.execute("INSERT INTO datasets (dataset_id, name, source_path, ingested_at) VALUES ('2', 'fail', 'path', 'now');")
            raise ValueError("force rollback")
            
    with db.connection() as conn:
        cursor = conn.execute("SELECT * FROM datasets WHERE dataset_id = '2';")
        assert cursor.fetchone() is None

def test_singleton_accessor(temp_dir):
    reset_database()
    db_path = temp_dir / "test3.db"
    db1 = get_database(db_path)
    db2 = get_database()
    assert db1 is db2
