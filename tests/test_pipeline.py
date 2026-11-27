import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
import pytest

from src import pipeline
from src.config import cargar_config
from src.quality.checks import CalidadError, evaluar_gold, exigir_calidad


def test_pipeline_completo_sobre_copia(proyecto):
    resultado = pipeline.ejecutar_todo(proyecto)
    cfg = cargar_config(proyecto)
    gold = pd.read_csv(cfg["rutas"]["gold"] / cfg["archivos"]["gold_estudiantes"])
    assert resultado["verificar_calidad"]["aprobado"]
    assert len(gold) == 250 and gold["student_id"].is_unique
    assert resultado["transformar_a_silver"]["silver_basico"] == {"filas_entrada": 264, "filas_salida": 250}
    assert resultado["transformar_a_silver"]["silver_historico"] == {"filas_entrada": 250, "filas_salida": 235}


def test_la_carga_es_idempotente(proyecto):
    pipeline.ejecutar_todo(proyecto)
    pipeline.cargar_datawarehouse(proyecto)
    db = cargar_config(proyecto)["rutas"]["warehouse"]
    with closing(sqlite3.connect(db)) as con:
        filas = con.execute("SELECT COUNT(*) FROM dw_estudiantes").fetchone()[0]
        cargas = con.execute("SELECT COUNT(*) FROM dw_cargas").fetchone()[0]
    assert filas == 250  # no se duplica al repetir la carga
    assert cargas == 6  # pero cada ejecucion queda registrada (3 tablas x 2 cargas)


def test_bronze_ausente_detiene_el_pipeline(proyecto):
    (proyecto / "data" / "bronze" / "students_basic.csv").unlink()
    with pytest.raises(FileNotFoundError):
        pipeline.validar_bronze(proyecto)


def test_compuerta_de_calidad_bloquea_datos_invalidos(proyecto):
    pipeline.ejecutar_todo(proyecto)
    cfg = cargar_config(proyecto)
    gold = pd.read_csv(cfg["rutas"]["gold"] / cfg["archivos"]["gold_estudiantes"])
    gold.loc[0, "historical_gpa"] = 9.5
    informe = evaluar_gold(gold, cfg["reglas"])
    assert not informe["aprobado"]
    with pytest.raises(CalidadError, match="promedio dentro de rango"):
        exigir_calidad(informe)


def test_id_duplicado_en_gold_es_critico(proyecto):
    pipeline.ejecutar_todo(proyecto)
    cfg = cargar_config(proyecto)
    gold = pd.read_csv(cfg["rutas"]["gold"] / cfg["archivos"]["gold_estudiantes"])
    gold = pd.concat([gold, gold.iloc[[0]]], ignore_index=True)
    assert not evaluar_gold(gold, cfg["reglas"])["aprobado"]


def test_gold_incluye_indicadores_derivados(proyecto):
    pipeline.ejecutar_todo(proyecto)
    cfg = cargar_config(proyecto)
    gold = pd.read_csv(cfg["rutas"]["gold"] / cfg["archivos"]["gold_estudiantes"])
    assert {"edad", "anios_desde_ingreso", "creditos_por_periodo", "banda_promedio", "tiene_historial"} <= set(gold)
    assert set(gold["banda_promedio"]) <= {"Bajo", "Medio", "Alto", "Sin dato"}
    assert gold["edad"].dropna().between(15, 80).all()


def test_creditos_por_periodo_infinito_es_critico(proyecto):
    pipeline.ejecutar_todo(proyecto)
    cfg = cargar_config(proyecto)
    gold = pd.read_csv(cfg["rutas"]["gold"] / cfg["archivos"]["gold_estudiantes"])
    gold.loc[0, "creditos_por_periodo"] = float("inf")
    assert not evaluar_gold(gold, cfg["reglas"])["aprobado"]


def test_graduados_incoherentes_se_reportan_sin_bloquear(proyecto):
    resultado = pipeline.ejecutar_todo(proyecto)
    reglas = {r["regla"]: r for r in resultado["verificar_calidad"]["reglas"]}
    regla = reglas["graduados con avance coherente"]
    assert not regla["cumple"] and not regla["critica"]
    assert resultado["verificar_calidad"]["aprobado"]  # informativa: no detiene la carga


def test_gold_vacio_no_pasa_la_compuerta(proyecto):
    pipeline.ejecutar_todo(proyecto)
    cfg = cargar_config(proyecto)
    gold = pd.read_csv(cfg["rutas"]["gold"] / cfg["archivos"]["gold_estudiantes"]).iloc[0:0]
    assert not evaluar_gold(gold, cfg["reglas"])["aprobado"]


def test_creditos_sobre_el_maximo_son_criticos(proyecto):
    pipeline.ejecutar_todo(proyecto)
    cfg = cargar_config(proyecto)
    gold = pd.read_csv(cfg["rutas"]["gold"] / cfg["archivos"]["gold_estudiantes"])
    gold.loc[0, "credits_completed"] = 999
    informe = evaluar_gold(gold, cfg["reglas"])
    assert not informe["aprobado"]


def test_carga_fallida_deja_intacto_el_warehouse(proyecto, monkeypatch):
    pipeline.ejecutar_todo(proyecto)
    db = cargar_config(proyecto)["rutas"]["warehouse"]
    antes = db.read_bytes()
    cfg = cargar_config(proyecto)
    gold = pd.read_csv(cfg["rutas"]["gold"] / cfg["archivos"]["gold_estudiantes"])

    original = pd.DataFrame.to_sql
    llamadas = {"n": 0}

    def falla_en_la_segunda(self, *a, **k):
        llamadas["n"] += 1
        if llamadas["n"] == 2:
            raise RuntimeError("fallo simulado")
        return original(self, *a, **k)

    monkeypatch.setattr(pd.DataFrame, "to_sql", falla_en_la_segunda)
    from src.load.load_datawarehouse import cargar_datos

    with pytest.raises(RuntimeError):
        cargar_datos(gold, db, gold.head(3), gold.head(3))
    assert db.read_bytes() == antes
    assert not Path(str(db) + ".tmp").exists() and not db.with_suffix(".db.tmp").exists()


def test_student_id_se_conserva_como_texto_en_el_warehouse(proyecto):
    pipeline.ejecutar_todo(proyecto)
    db = cargar_config(proyecto)["rutas"]["warehouse"]
    with closing(sqlite3.connect(db)) as con:
        tipo = con.execute("SELECT typeof(student_id) FROM dw_estudiantes LIMIT 1").fetchone()[0]
    assert tipo == "text"


def test_analisis_reproduce_el_efecto_del_999(proyecto):
    from src.analisis import analizar

    pipeline.ejecutar_todo(proyecto)
    informe = analizar(proyecto)
    con, sin = informe["efecto_valor_centinela"]["global_con_999"], informe["efecto_valor_centinela"]["global_sin_999"]
    assert con["maximo"] == 999 and sin["maximo"] == 180
    assert con["media"] > sin["media"]
    assert 0 <= informe["asociaciones"]["estado_por_sede_chi2"]["p"] <= 1


def test_warehouse_abierto_por_otro_programa_da_un_mensaje_claro(proyecto, monkeypatch):
    import os
    import time

    pipeline.ejecutar_todo(proyecto)
    db = cargar_config(proyecto)["rutas"]["warehouse"]
    antes = db.read_bytes()
    gold = pd.read_csv(cargar_config(proyecto)["rutas"]["gold"] / "gold_data.csv")

    def bloqueado(*a, **k):
        raise PermissionError("archivo en uso")

    monkeypatch.setattr(os, "replace", bloqueado)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    from src.load.load_datawarehouse import cargar_datos

    with pytest.raises(PermissionError, match="otro programa"):
        cargar_datos(gold, db)
    assert db.read_bytes() == antes


def test_historial_ilegible_no_llega_al_warehouse(proyecto):
    ruta = proyecto / "data" / "bronze" / "students_historical_gp.csv"
    df = pd.read_csv(ruta, dtype=str)
    df.loc[df.index[: int(len(df) * 0.7)], "historical_gpa"] = "N/D"
    df.to_csv(ruta, index=False)
    with pytest.raises(CalidadError, match="promedio con datos suficientes"):
        pipeline.ejecutar_todo(proyecto)
    assert not cargar_config(proyecto)["rutas"]["warehouse"].exists()


def test_un_bronze_truncado_se_detecta_frente_a_la_carga_anterior(proyecto):
    pipeline.ejecutar_todo(proyecto)  # primera carga completa
    for archivo in ("students_basic.csv", "students_historical_gp.csv"):
        ruta = proyecto / "data" / "bronze" / archivo
        pd.read_csv(ruta, dtype=str).head(20).to_csv(ruta, index=False)
    with pytest.raises(CalidadError, match="sin caida brusca frente a la carga anterior"):
        pipeline.ejecutar_todo(proyecto)
    db = cargar_config(proyecto)["rutas"]["warehouse"]
    with closing(sqlite3.connect(db)) as con:
        assert con.execute("SELECT COUNT(*) FROM dw_estudiantes").fetchone()[0] == 250


def test_la_carga_guarda_el_historial_de_las_reglas_de_calidad(proyecto):
    pipeline.ejecutar_todo(proyecto)
    pipeline.ejecutar_todo(proyecto)
    db = cargar_config(proyecto)["rutas"]["warehouse"]
    with closing(sqlite3.connect(db)) as con:
        filas = con.execute("SELECT COUNT(*) FROM dw_calidad").fetchone()[0]
        reglas = con.execute("SELECT COUNT(DISTINCT regla) FROM dw_calidad").fetchone()[0]
    # la primera corrida tiene 13 reglas (aún no hay carga anterior con la cual comparar) y la segunda 14
    assert reglas == 14 and filas == 13 + 14
