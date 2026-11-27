"""Extraccion de la capa Bronze: lee los archivos tal como llegan, sin interpretar tipos."""
from __future__ import annotations

from pathlib import Path

import pandas as pd


def extraer_datos(ruta: str | Path) -> pd.DataFrame:
    """Lee un CSV o Excel como texto para no perder informacion en Bronze."""
    ruta = Path(ruta)
    if not ruta.exists():
        raise FileNotFoundError(f"No existe {ruta}")
    if ruta.suffix.lower() in {".xlsx", ".xls"}:
        df = pd.read_excel(ruta, dtype=str)
    else:
        df = pd.read_csv(ruta, dtype=str, encoding="utf-8-sig")
    df.columns = [c.strip().lower() for c in df.columns]
    return df
