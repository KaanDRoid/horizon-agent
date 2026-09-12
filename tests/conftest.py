import pytest

from horizon.config import Settings
from horizon.data import generate


@pytest.fixture(scope="session")
def settings(tmp_path_factory):
    settings = Settings(data_dir=tmp_path_factory.mktemp("horizon"), backend="replay", retrieval="lexical")
    generate(settings)
    return settings
