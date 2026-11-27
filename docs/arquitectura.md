# Arquitectura

## Visión general

El proyecto separa dos responsabilidades. El código de `src/` transforma datos y no conoce a Airflow. El DAG de `airflow/dags/` decide cuándo y en qué orden se ejecuta cada paso, qué pasa si uno falla y cómo queda registrado. Gracias a esa separación, la lógica se prueba con `pytest` sin contenedores y el pipeline completo se ejecuta con `python main.py`.

```
Windows
  |
  +-- Docker Desktop (motor WSL 2)
        |
        +-- postgres              metadatos de Airflow
        +-- redis                 cola de tareas de Celery
        +-- airflow-apiserver     interfaz web y API (puerto 8080)
        +-- airflow-scheduler     planifica las ejecuciones
        +-- airflow-dag-processor lee los archivos de dags/
        +-- airflow-worker        ejecuta las tareas
        +-- airflow-triggerer     tareas diferibles
```

Las carpetas `src`, `config`, `data` y `reports` se montan dentro de los contenedores en `/opt/airflow/medallon`. Por eso el DAG no usa rutas de Windows: todas se resuelven contra esa carpeta.

## Capas de datos

| Capa | Ubicación | Contenido | Quién la escribe |
|---|---|---|---|
| Bronze | `data/bronze/` | Archivos originales, sin modificar | Entrega externa |
| Silver | `data/silver/` | Datos limpios, con tipos y sin duplicados | `transformar_a_silver` |
| Gold | `data/gold/` | Tabla integrada con indicadores y dos resúmenes | `integrar_a_gold` |
| Warehouse | `data/warehouse/warehouse.db` | Tablas `dw_*` consultables con SQL | `cargar_datawarehouse` |

Bronze nunca se modifica. Cualquier error de limpieza se corrige en el código y se vuelve a ejecutar desde el origen, lo que mantiene el proceso reproducible.

## Tareas del DAG

| Tarea | Entrada | Salida | Falla cuando |
|---|---|---|---|
| `validar_bronze` | Dos CSV | Forma de cada archivo | Falta un archivo o está vacío |
| `transformar_a_silver` | Bronze | Dos CSV limpios y `reports/perfil_bronze_vs_silver.json` | El esquema no se reconoce |
| `integrar_a_gold` | Silver | `gold_data.csv` y dos resúmenes | La unión no es uno a uno |
| `verificar_calidad` | Gold | `reports/calidad_gold.json` | Una de las siete reglas críticas no se cumple |
| `cargar_datawarehouse` | Gold | Tablas `dw_*` y registro en `dw_cargas` | Error de escritura en la base |

Las tareas se encadenan de forma lineal. Si una falla, las siguientes no se ejecutan y quedan en estado `upstream_failed`. Cada tarea tiene un reintento con 30 segundos de espera, que cubre errores de lectura pasajeros; un fallo de datos vuelve a fallar.

## Módulos de `src/`

| Módulo | Responsabilidad |
|---|---|
| `config.py` | Lee `config/config.yaml` y resuelve rutas contra la raíz del proyecto |
| `extract/extract_excel.py` | Lee CSV o Excel como texto para no perder información en Bronze |
| `transform/clean_excel.py` | Reglas de limpieza de ambos archivos |
| `transform/gold_data.py` | Integración, variables derivadas y resúmenes |
| `quality/perfilado.py` | Mide los defectos de Bronze y lo que queda en Silver |
| `quality/checks.py` | Reglas de la compuerta de calidad |
| `analisis.py` | Cifras del análisis de resultados (`reports/analisis_resultados.json`) |
| `load/load_datawarehouse.py` | Carga idempotente y registro de cada carga |
| `pipeline.py` | Une los pasos; lo usan por igual `main.py` y el DAG |

## Data Warehouse

La base SQLite contiene tres tablas de datos y una de auditoría:

| Tabla | Filas | Descripción |
|---|---|---|
| `dw_estudiantes` | 250 | Una fila por estudiante, con indicadores |
| `dw_resumen_programa` | 11 | Estudiantes, promedio y créditos medios por programa |
| `dw_resumen_campus_estado` | 13 | Estudiantes y promedio por campus y estado |
| `dw_cargas` | 3 por carga | Fecha, tabla y filas de cada carga |

La carga escribe el warehouse en un archivo temporal y lo reemplaza de una sola vez, de modo que una falla no deja tablas a medias. Cada carga reemplaza las tablas de datos y agrega una fila por tabla en `dw_cargas`. Repetir la ejecución no duplica estudiantes y deja el historial de cuándo se cargó.

## Cambios previstos

- Reemplazar SQLite por PostgreSQL: el cambio queda en `load/load_datawarehouse.py`.
- Programar la ejecución: cambiar `schedule=None` por `"@daily"` o una expresión cron en el DAG.
