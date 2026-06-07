from typing import Generator

from fastapi import Depends

from src.common.config import AppConfig, load_config
from src.persistence.database import DatabaseManager, get_database


def get_app_config() -> AppConfig:
    """Dependency for providing the application configuration."""
    # Assuming config is loaded from the default path or env vars
    return load_config()


def get_db_manager(config: AppConfig = Depends(get_app_config)) -> Generator[DatabaseManager, None, None]:
    """Dependency for providing an initialized database manager."""
    db = get_database(config.persistence.db_path)
    db.initialise()
    yield db
