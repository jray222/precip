"""Pytest fixtures for Precip tests."""

from __future__ import annotations

import pytest


@pytest.fixture(scope="session", autouse=True)
def prewarm_pycares_singleton() -> None:
    """Pre-start pycares singleton cleanup thread before per-test thread snapshots."""
    try:
        import pycares

        if hasattr(pycares, "_shutdown_manager"):
            pycares._shutdown_manager.start()
    except Exception:
        pass


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading custom_components/precip in Home Assistant tests."""
    yield
