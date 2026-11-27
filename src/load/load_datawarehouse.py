"""Carga de la capa Gold en el Data Warehouse (SQLite)."""
from __future__ import annotations

import os
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


def _historial_de_cargas(ruta_db: Path) -> pd.DataFrame | None:
    if not ruta_db.exists():
        return None
    with closing(sqlite3.connect(ruta_db)) as con:
        existe = con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='dw_cargas'"
        ).fetchone()
        return pd.read_sql("SELECT * FROM dw_cargas", con) if existe else None


def _reemplazar(temporal: Path, destino: Path, intentos: int = 5, espera: float = 1.0) -> None:
    """Reemplaza el warehouse; en Windows falla si otro programa lo tiene abierto, por eso se reintenta."""
    for intento in range(1, intentos + 1):
        try:
            os.replace(temporal, destino)
            return
        except PermissionError:
            if intento == intentos:
                raise PermissionError(
                    f"No se pudo reemplazar {destino.name}: hay otro programa con la base abierta. "
                    "Cierre las conexiones al warehouse y repita la ejecucion; la base anterior sigue intacta."
                ) from None
            time.sleep(espera)


def cargar_datos(
    gold: pd.DataFrame,
    ruta_db: str | Path,
    resumen_programa: pd.DataFrame | None = None,
    resumen_campus: pd.DataFrame | None = None,
) -> dict:
    """Escribe el warehouse completo en un archivo temporal y lo reemplaza de una sola vez.

    Si la escritura falla, el warehouse anterior queda intacto. Las tablas de datos se
    reemplazan en cada carga y dw_cargas conserva el historial de todas las cargas.
    """
    ruta_db = Path(ruta_db)
    ruta_db.parent.mkdir(parents=True, exist_ok=True)
    tablas = {"dw_estudiantes": gold}
    if resumen_programa is not None:
        tablas["dw_resumen_programa"] = resumen_programa
    if resumen_campus is not None:
        tablas["dw_resumen_campus_estado"] = resumen_campus
    previo = _historial_de_cargas(ruta_db)
    temporal = ruta_db.with_suffix(".db.tmp")
    temporal.unlink(missing_ok=True)
    filas = {}
    try:
        with closing(sqlite3.connect(temporal)) as con:
            for nombre, tabla in tablas.items():
                exportable = tabla.copy()
                for col in exportable.columns:
                    if pd.api.types.is_datetime64_any_dtype(exportable[col]):
                        exportable[col] = exportable[col].dt.strftime("%Y-%m-%d")
                exportable.to_sql(nombre, con, if_exists="replace", index=False)
                filas[nombre] = len(exportable)
            con.execute("CREATE TABLE dw_cargas (cargado_en TEXT, tabla TEXT, filas INTEGER)")
            if previo is not None and len(previo):
                previo.to_sql("dw_cargas", con, if_exists="append", index=False)
            ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")
            con.executemany(
                "INSERT INTO dw_cargas VALUES (?, ?, ?)", [(ahora, t, n) for t, n in filas.items()]
            )
            con.commit()
        _reemplazar(temporal, ruta_db)
    except Exception:
        temporal.unlink(missing_ok=True)
        raise
    return filas
