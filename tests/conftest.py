"""Os dados de exemplo dos testes só têm as metas das áreas (sem tempo real nem BWT Targets): os testes rodam no
modo [targets] fonte_tempos = "metas_areas". O modo real × Targets é conferido pelos checks do próprio Excel."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from malha.configuracao import premissas  # noqa: E402


@pytest.fixture(autouse=True)
def modo_metas_das_areas():
    alvo = premissas()["targets"]
    antes = alvo["fonte_tempos"]
    alvo["fonte_tempos"] = "metas_areas"
    yield
    alvo["fonte_tempos"] = antes
