"""Helpers for running API demos in notebooks."""

import contextlib
import gc
import logging
import os
import uuid
import warnings
from collections.abc import Callable

from legal_intake.api.app import create_app


def run_api_demo_sync(demo_func: Callable) -> None:
    """Run a sync API demo function with proper lifespan handling.

    Args:
        demo_func: Sync function that takes a TestClient and demonstrates API
    """
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine

    from legal_intake.db.models import Base

    app = create_app()

    # Use a file-based SQLite database for thread safety
    db_file = f"/tmp/demo_{uuid.uuid4().hex}.db"

    engine = create_engine(
        f"sqlite:///{db_file}", connect_args={"check_same_thread": False}
    )

    # Create tables
    Base.metadata.create_all(engine)
    app.state.db_engine = engine

    # Suppress the "Event loop is closed" warning from httpx
    logging.getLogger("asyncio").setLevel(logging.CRITICAL)

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=".*Event loop is closed.*")
        warnings.filterwarnings(
            "ignore", message=".*Task exception was never retrieved.*"
        )

        client = TestClient(app)
        try:
            demo_func(client)
        finally:
            client.close()
            engine.dispose()
            gc.collect()
            # Clean up the temp database file
            with contextlib.suppress(OSError):
                os.unlink(db_file)
