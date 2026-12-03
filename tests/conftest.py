import dataclasses

import pytest

from devmind.config import Settings


@pytest.fixture
def settings(tmp_path) -> Settings:
    """Fast, deterministic settings: no demo delay, no API key, no built UI."""
    return dataclasses.replace(
        Settings(),
        live_enabled=False,
        live_access_code="",
        demo_step_delay=0.0,
        allow_uploads=False,
        static_dir=tmp_path / "no-ui",
    )
