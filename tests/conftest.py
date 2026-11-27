import shutil
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))


@pytest.fixture()
def proyecto(tmp_path):
    """Copia de config y datos Bronze en una carpeta temporal para no tocar el proyecto real."""
    shutil.copytree(RAIZ / "config", tmp_path / "config")
    shutil.copytree(RAIZ / "data" / "bronze", tmp_path / "data" / "bronze")
    return tmp_path
