"""The shared builds (`shared_builds`), offered to every test as the `builds` fixture.

How a test gets a built workbook, and why it may not build its own: `shared_builds`.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from shared_builds import Builds


@pytest.fixture(scope="session")
def builds(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Builds]:
    """Every kind of workbook, built, saved and read back at most once in the session."""
    shared = Builds(tmp_path_factory.mktemp("builds"))
    yield shared
    shared.check_unchanged()  # a test that changed what the others read fails the session
