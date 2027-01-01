import pytest

from app.main import app
from app.workflow import ProposalStore, get_store


@pytest.fixture(autouse=True)
def isolated_workflow_store(tmp_path):
    """Tests never write to the developer's live database."""
    store = ProposalStore(tmp_path / "test.sqlite3")
    app.dependency_overrides[get_store] = lambda: store
    yield store
    app.dependency_overrides.pop(get_store, None)
