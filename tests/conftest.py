"""The shared builds (`shared_builds`), offered to every test as the `builds` fixture.

How a test gets a built workbook, and why it may not build its own: `shared_builds`.
"""

from __future__ import annotations

import pytest

from shared_builds import Builds


@pytest.fixture(scope="session")
def builds(tmp_path_factory: pytest.TempPathFactory) -> Builds:
    """Every kind of workbook, built, saved and read back at most once in the session."""
    return Builds(tmp_path_factory.mktemp("builds"))
