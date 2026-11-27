# Arquitectura

La lógica de transformación está en `src/` y no conoce a Airflow. El DAG decide cuándo y en qué orden corre cada paso, qué pasa si uno falla y cómo queda registrado. Esa separación nos permite probar todo con `pytest` sin contenedores y correr el flujo completo con `python main.py` para depurar.

Docker Desktop (con el motor de WSL 2 en Windows) levanta siete contenedores: PostgreSQL para los metadatos de Airflow, Redis como cola de Celery, y el servidor de la interfaz (puerto 8080, publicado solo en `127.0.0.1`), el planificador, el procesador de DAG, un trabajador y el disparador de tareas diferibles. Los montajes son mínimos: `src` y `config` en solo lectura, y `data` y `reports` para que el pipeline escriba sus resultados. Dentro de los contenedores el proyecto está en `/opt/airflow/medallon`, y por eso el DAG no usa rutas de Windows.

## Capas

Bronze son los archivos originales y nunca se modifican: un error de limpieza se corrige en el código y se vuelve a correr desde el origen. Silver (`data/silver/`) tiene los datos limpios y sin duplicados. Gold (`data/gold/`) integra estudiantes e historial y agrega edad, años desde el ingreso, créditos por período y la banda del promedio, además de dos resúmenes. El Data Warehouse (`data/warehouse/warehouse.db`) guarda Gold y los resúmenes en las tablas `dw_estudiantes`, `dw_resumen_programa` y `dw_resumen_campus_estado`, y dos tablas de historial: `dw_cargas`, con la fecha y el número de filas de cada carga, y `dw_calidad`, con el resultado de cada regla de calidad en cada carga.

## Tareas

Las cinco tareas se encadenan en línea recta; si una falla, las siguientes quedan en `upstream_failed`.

- `validar_bronze` comprueba que existan los dos archivos y que no estén vacíos. Se reintenta una vez a los 30 segundos, porque un archivo que aún se está copiando es un error pasajero.
- `transformar_a_silver` limpia y unifica los dos archivos y escribe `reports/perfil_bronze_vs_silver.json` con los defectos que encontró.
- `integrar_a_gold` une las dos tablas (uno a uno) y calcula los indicadores.
- `verificar_calidad` evalúa catorce reglas sobre Gold, escribe `reports/calidad_gold.json` y falla si una regla crítica no se cumple. No se reintenta: un dato degradado vuelve a fallar igual.
- `cargar_datawarehouse` escribe el warehouse en un archivo temporal y lo reemplaza de una vez, de modo que una falla a medias deja intacto el anterior. Se reintenta una vez.

El DAG permite una sola ejecución a la vez (`max_active_runs=1`). Silver y Gold se escriben en rutas fijas, y dos corridas simultáneas las pisarían; la atomicidad cubre solo la carga al warehouse.

## Módulos de `src/`

`config.py` lee `config/config.yaml`; `extract/` lee los archivos como texto; `transform/clean_excel.py` limpia y `transform/gold_data.py` integra; `quality/perfilado.py` cuenta los defectos de Bronze y `quality/checks.py` define las reglas de control; `load/load_datawarehouse.py` escribe el warehouse; `pipeline.py` une los pasos y lo usan por igual `main.py` y el DAG; y `analisis.py` calcula las cifras del análisis de resultados.
