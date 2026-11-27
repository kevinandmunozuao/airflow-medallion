"""Lectura de la configuracion y resolucion de rutas del proyecto."""
from __future__ import annotations

import os
from pathlib import Path

import yaml

RAIZ = Path(os.environ.get("MEDALLON_DIR", Path(__file__).resolve().parents[1]))


def cargar_config(base_dir: Path | str | None = None) -> dict:
    """Devuelve la configuracion con las rutas ya resueltas contra base_dir."""
    base = Path(base_dir) if base_dir else RAIZ
    with open(base / "config" / "config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["base"] = base
    cfg["rutas"] = {k: base / v for k, v in cfg["rutas"].items()}
    return cfg
