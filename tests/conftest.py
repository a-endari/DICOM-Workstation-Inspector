"""Shared pytest configuration.

The application logger is process-global. Tests that configure it would
otherwise leak a StreamHandler bound to a closed capture stream (or duplicate
handlers) into later tests, so it is isolated around every test.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator

import pytest


@pytest.fixture(autouse=True)
def _isolate_application_logger() -> Iterator[None]:
    """Restore the ``dicom_inspector`` logger and its handlers after each test."""
    app_logger = logging.getLogger("dicom_inspector")
    original_level = app_logger.level
    original_handlers = list(app_logger.handlers)
    original_propagate = app_logger.propagate

    # Start each test with a pristine logger regardless of earlier tests.
    for handler in list(app_logger.handlers):
        app_logger.removeHandler(handler)
    app_logger.setLevel(logging.NOTSET)
    app_logger.propagate = True

    yield

    for handler in list(app_logger.handlers):
        app_logger.removeHandler(handler)
        if handler not in original_handlers:
            handler.close()
    app_logger.setLevel(original_level)
    app_logger.propagate = original_propagate
    for handler in original_handlers:
        if handler not in app_logger.handlers:
            app_logger.addHandler(handler)
