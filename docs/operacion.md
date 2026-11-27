# Operación

## Comandos

Todos desde la carpeta `airflow/`.

```bash
docker compose build                         # construir la imagen
docker compose up airflow-init               # inicializar la base de Airflow (solo la primera vez)
docker compose up -d                         # levantar los servicios
docker compose ps                            # ver el estado
docker compose exec airflow-scheduler airflow dags list
docker compose exec airflow-scheduler airflow dags list-import-errors
docker compose exec airflow-scheduler airflow dags unpause medallon_etl_students
docker compose exec airflow-scheduler airflow dags trigger medallon_etl_students
docker compose exec airflow-scheduler airflow dags list-runs medallon_etl_students
docker compose logs -f airflow-scheduler     # registros en vivo
docker compose restart airflow-scheduler
docker compose down                          # detener; con -v borra la base de Airflow
```

## Consultar el Data Warehouse

```bash
python - <<'EOF'
import sqlite3, pandas as pd
con = sqlite3.connect("data/warehouse/warehouse.db")
print(pd.read_sql("SELECT program, estudiantes, promedio_medio FROM dw_resumen_programa", con))
print(pd.read_sql("SELECT cargado_en, tabla, filas FROM dw_cargas ORDER BY cargado_en DESC LIMIT 6", con))
print(pd.read_sql("SELECT regla, cumple, detalle FROM dw_calidad ORDER BY cargado_en DESC LIMIT 14", con))
EOF
```

## Cuando algo falla

- El DAG no aparece: casi siempre es un error de sintaxis o de importación. `airflow dags list-import-errors` lo muestra.
- `ModuleNotFoundError` en una tarea: falta una dependencia en la imagen. Se agrega a `airflow/requirements-airflow.txt` y se ejecuta `docker compose build`, `down` y `up -d`.
- `FileNotFoundError` en una tarea: el DAG corre en un contenedor Linux y las rutas deben salir de `/opt/airflow/medallon`, no de Windows.
- Falla `verificar_calidad`: una regla crítica no se cumple. El detalle está en `reports/calidad_gold.json` y en el registro de la tarea; el warehouse queda como estaba.
- `PermissionError` al cargar en Windows: otro programa (un cliente SQL, por ejemplo) tiene abierto `warehouse.db`. Se cierra la conexión y se repite la corrida; la base anterior queda intacta.
- El puerto 8080 está ocupado: se cambia el puerto publicado en `docker-compose.yaml`.
- Airflow va lento o se detiene: Docker necesita al menos 4 GB de memoria.
- `ls` o `cat` dentro de un contenedor devuelve una ruta de Git en Windows: Git Bash convierte las rutas que empiezan por `/`; se antepone `MSYS_NO_PATHCONV=1` al comando.

## Cambiar el comportamiento

Los umbrales (rangos de promedio y créditos, límites de nulos, pérdida de filas, cobertura) están en `config/config.yaml` y no exigen reconstruir la imagen. Una regla nueva de calidad se agrega con una llamada a `regla(...)` en `src/quality/checks.py` y una prueba en `tests/test_pipeline.py`; el parámetro `critica` decide si detiene la carga, y en el registro de la tarea las informativas incumplidas salen como `AVISO` y las críticas como `FALLA`. Para programar la ejecución se cambia `schedule=None` en `airflow/dags/medallon_etl_dag.py` por `"@daily"` o una expresión cron. Una dependencia de Python nueva va en `airflow/requirements-airflow.txt`, con la imagen reconstruida, y en `requirements.txt` para las pruebas locales.

## Seguridad

`airflow/.env` guarda la clave Fernet y no se versiona; se crea desde `.env.example` en cada equipo. Tampoco se versiona `airflow/config/airflow.cfg`, que Airflow genera con claves propias de cada instalación. El usuario y la contraseña `airflow` y las credenciales de PostgreSQL son los valores por defecto del compose oficial; sirven para un laboratorio local y deben cambiarse en otro entorno.
