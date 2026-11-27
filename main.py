"""Ejecuta el pipeline completo y el analisis de resultados sin Airflow."""
from __future__ import annotations

import json

from src.analisis import analizar
from src.pipeline import ejecutar_todo

if __name__ == "__main__":
    print(json.dumps(ejecutar_todo(), indent=2, ensure_ascii=False, default=str))
    analizar()
    print("Analisis escrito en reports/analisis_resultados.json")
