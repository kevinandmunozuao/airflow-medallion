"""Pasos del pipeline Medallion. Los usan por igual main.py y el DAG de Airflow."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

from src.config import cargar_config
from src.extract.extract_excel import extraer_datos
from src.load.load_datawarehouse import cargar_datos
from src.quality.checks import evaluar_gold, exigir_calidad
from src.quality.perfilado import perfilar_basico, perfilar_historico
from src.transform.clean_excel import limpieza_data
from src.transform.gold_data import integrar_datos, resumen_campus_estado, resumen_por_programa


def validar_bronze(base_dir=None) -> dict:
    cfg = cargar_config(base_dir)
    bronze = cfg["rutas"]["bronze"]
    forma = {}
    for clave in ("bronze_basico", "bronze_historico"):
        df = extraer_datos(bronze / cfg["archivos"][clave])
        if df.empty:
            raise ValueError(f"{cfg['archivos'][clave]} esta vacio")
        forma[clave] = df.shape
    return forma


def transformar_a_silver(base_dir=None) -> dict:
    cfg = cargar_config(base_dir)
    bronze, silver = cfg["rutas"]["bronze"], cfg["rutas"]["silver"]
    silver.mkdir(parents=True, exist_ok=True)
    reglas = cfg["reglas"]
    salida, perfil = {}, {}
    perfiladores = {"silver_basico": perfilar_basico, "silver_historico": perfilar_historico}
    for origen, destino in (("bronze_basico", "silver_basico"), ("bronze_historico", "silver_historico")):
        crudo = extraer_datos(bronze / cfg["archivos"][origen])
        limpio = limpieza_data(crudo, reglas)
        limpio.to_csv(silver / cfg["archivos"][destino], index=False)
        salida[destino] = limpio.attrs["resumen"]
        perfil[destino] = perfiladores[destino](crudo, limpio, reglas)
    reportes = cfg["rutas"]["reportes"]
    reportes.mkdir(parents=True, exist_ok=True)
    (reportes / "perfil_bronze_vs_silver.json").write_text(
        json.dumps(perfil, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return salida


def integrar_a_gold(base_dir=None) -> dict:
    cfg = cargar_config(base_dir)
    silver, gold = cfg["rutas"]["silver"], cfg["rutas"]["gold"]
    gold.mkdir(parents=True, exist_ok=True)
    r = cfg["reglas"]
    est = pd.read_csv(silver / cfg["archivos"]["silver_basico"], dtype={"student_id": str})
    his = pd.read_csv(silver / cfg["archivos"]["silver_historico"], dtype={"student_id": str})
    df = integrar_datos(est, his, r["fecha_referencia"], r["promedio_bajo"], r["promedio_alto"])
    df.to_csv(gold / cfg["archivos"]["gold_estudiantes"], index=False)
    resumen_por_programa(df).to_csv(gold / cfg["archivos"]["gold_programa"], index=False)
    resumen_campus_estado(df).to_csv(gold / cfg["archivos"]["gold_campus_estado"], index=False)
    return {"filas_gold": len(df), "columnas_gold": df.shape[1]}


def _filas_de_la_carga_anterior(ruta_db: Path) -> int | None:
    """Estudiantes que dejó la última carga en el warehouse, si ya hubo una."""
    if not ruta_db.exists():
        return None
    with closing(sqlite3.connect(ruta_db)) as con:
        fila = con.execute(
            "SELECT filas FROM dw_cargas WHERE tabla = 'dw_estudiantes' ORDER BY cargado_en DESC LIMIT 1"
        ).fetchone()
    return int(fila[0]) if fila else None


def verificar_calidad(base_dir=None) -> dict:
    cfg = cargar_config(base_dir)
    gold = pd.read_csv(cfg["rutas"]["gold"] / cfg["archivos"]["gold_estudiantes"], dtype={"student_id": str})
    ids_bronze = int(
        extraer_datos(cfg["rutas"]["bronze"] / cfg["archivos"]["bronze_basico"])["student_id"].dropna().nunique()
    )
    informe = evaluar_gold(
        gold, cfg["reglas"], ids_bronze, _filas_de_la_carga_anterior(cfg["rutas"]["warehouse"])
    )
    reportes = cfg["rutas"]["reportes"]
    reportes.mkdir(parents=True, exist_ok=True)
    (reportes / "calidad_gold.json").write_text(
        json.dumps(informe, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    exigir_calidad(informe)
    return informe


def cargar_datawarehouse(base_dir=None) -> dict:
    cfg = cargar_config(base_dir)
    gold = cfg["rutas"]["gold"]
    df = pd.read_csv(gold / cfg["archivos"]["gold_estudiantes"], dtype={"student_id": str})
    prog = pd.read_csv(gold / cfg["archivos"]["gold_programa"])
    camp = pd.read_csv(gold / cfg["archivos"]["gold_campus_estado"])
    calidad = json.loads((cfg["rutas"]["reportes"] / "calidad_gold.json").read_text(encoding="utf-8"))
    return cargar_datos(df, cfg["rutas"]["warehouse"], prog, camp, calidad)


PASOS = [validar_bronze, transformar_a_silver, integrar_a_gold, verificar_calidad, cargar_datawarehouse]


def ejecutar_todo(base_dir=None) -> dict:
    return {paso.__name__: paso(base_dir) for paso in PASOS}
