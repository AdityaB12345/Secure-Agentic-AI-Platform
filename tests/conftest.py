"""Keep regression tests offline even in a shell configured for hosted inference."""
import os

import pytest


def pytest_configure(config):
    environment = pytest.MonkeyPatch()
    for name in tuple(os.environ):
        if name.startswith("AEGIS_") or name == "ANTHROPIC_API_KEY":
            environment.delenv(name)
    config.add_cleanup(environment.undo)
