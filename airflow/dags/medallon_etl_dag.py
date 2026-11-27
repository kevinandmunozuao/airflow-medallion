"""DAG del pipeline Medallion de estudiantes: Bronze, Silver, Gold, calidad y Data Warehouse."""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow.sdk import DAG, task

PROJECT_DIR = Path("/opt/airflow/medallon")
sys.path.insert(0, str(PROJECT_DIR))

with DAG(
    dag_id="medallon_etl_students",
    description="Pipeline ETL Medallion: Bronze -> Silver -> Gold -> Calidad -> Data Warehouse",
    start_date=datetime(2026, 1, 1),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={"owner": "grupo", "retries": 0},
    tags=["etl", "medallion", "students"],
) as dag:

    @task(retries=1, retry_delay=timedelta(seconds=30))
    def validar_bronze():
        from src.pipeline import validar_bronze as paso

        forma = paso(PROJECT_DIR)
        print(f"Bronze validado: {forma}")
        return {k: list(v) for k, v in forma.items()}

    @task
    def transformar_a_silver():
        from src.pipeline import transformar_a_silver as paso

        resumen = paso(PROJECT_DIR)
        print(f"Silver generado: {resumen}")
        return resumen

    @task
    def integrar_a_gold():
        from src.pipeline import integrar_a_gold as paso

        resumen = paso(PROJECT_DIR)
        print(f"Gold generado: {resumen}")
        return resumen

    @task
    def verificar_calidad():
        from src.pipeline import verificar_calidad as paso

        informe = paso(PROJECT_DIR)
        for regla in informe["reglas"]:
            estado = "OK" if regla["cumple"] else ("FALLA" if regla["critica"] else "AVISO")
            print(f"[{estado}] {regla['regla']}: {regla['detalle']}")
        return informe["aprobado"]

    @task(retries=1, retry_delay=timedelta(seconds=30))
    def cargar_datawarehouse():
        from src.pipeline import cargar_datawarehouse as paso

        filas = paso(PROJECT_DIR)
        print(f"Carga terminada: {filas}")
        return filas

    bronze = validar_bronze()
    silver = transformar_a_silver()
    gold = integrar_a_gold()
    calidad = verificar_calidad()
    carga = cargar_datawarehouse()
    bronze >> silver >> gold >> calidad >> carga
