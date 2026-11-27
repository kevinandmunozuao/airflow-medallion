from pathlib import Path

import pytest

pytest.importorskip("airflow.sdk")

DAGS = Path(__file__).resolve().parents[1] / "airflow" / "dags"


def test_el_dag_se_importa_sin_errores_y_tiene_el_orden_esperado():
    from airflow.dag_processing.dagbag import DagBag

    bolsa = DagBag(str(DAGS))
    assert bolsa.import_errors == {}
    dag = bolsa.dags["medallon_etl_students"]
    assert [t.task_id for t in dag.topological_sort()] == [
        "validar_bronze",
        "transformar_a_silver",
        "integrar_a_gold",
        "verificar_calidad",
        "cargar_datawarehouse",
    ]
