# Guía de operación

## Comandos habituales

Todos se ejecutan desde la carpeta `airflow/`.

| Acción | Comando |
|---|---|
| Construir la imagen | `docker compose build` |
| Inicializar la base de Airflow | `docker compose up airflow-init` |
| Levantar los servicios | `docker compose up -d` |
| Ver el estado | `docker compose ps` |
| Listar los DAG | `docker compose exec airflow-scheduler airflow dags list` |
| Ver errores de importación | `docker compose exec airflow-scheduler airflow dags list-import-errors` |
| Activar el DAG | `docker compose exec airflow-scheduler airflow dags unpause medallon_etl_students` |
| Ejecutarlo | `docker compose exec airflow-scheduler airflow dags trigger medallon_etl_students` |
| Ver las ejecuciones | `docker compose exec airflow-scheduler airflow dags list-runs medallon_etl_students` |
| Ver registros | `docker compose logs -f airflow-scheduler` |
| Reiniciar un servicio | `docker compose restart airflow-scheduler` |
| Detener | `docker compose down` |
| Detener y borrar la base de Airflow | `docker compose down -v` |

## Consultar el Data Warehouse

```bash
python - <<'EOF'
import sqlite3, pandas as pd
con = sqlite3.connect("data/warehouse/warehouse.db")
print(pd.read_sql("SELECT program, estudiantes, promedio_medio FROM dw_resumen_programa", con))
print(pd.read_sql("SELECT * FROM dw_cargas ORDER BY cargado_en DESC LIMIT 6", con))
EOF
```

## Qué revisar cuando algo falla

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| El DAG no aparece | Error de sintaxis o de importación | Ejecutar `airflow dags list-import-errors` |
| `ModuleNotFoundError` en una tarea | Falta una dependencia en la imagen | Agregarla a `airflow/requirements-airflow.txt` y ejecutar `docker compose build`, `down` y `up -d` |
| `FileNotFoundError` en una tarea | Se usó una ruta de Windows dentro del contenedor | Usar rutas relativas a `/opt/airflow/medallon` |
| La tarea de calidad falla | Una regla crítica no se cumple | Abrir `reports/calidad_gold.json` y revisar el detalle de la regla |
| `PermissionError` al cargar el warehouse en Windows | Otro programa tiene abierto `warehouse.db` (un cliente SQL, por ejemplo) | Cerrar la conexión y repetir la ejecución; la base anterior queda intacta |
| El puerto 8080 está ocupado | Otro servicio lo usa | Cambiar `"8080:8080"` en `docker-compose.yaml` |
| Airflow arranca lento o se detiene | Poca memoria para Docker | Asignar al menos 4 GB en Docker Desktop |
| `ls` o `cat` dentro del contenedor devuelve una ruta de Git | Git Bash convierte las rutas que empiezan por `/` | Anteponer `MSYS_NO_PATHCONV=1` al comando |

## Modificar el comportamiento

- **Cambiar un umbral** (rango de promedio, máximo de créditos, cobertura mínima): editar `config/config.yaml`. No requiere reconstruir la imagen.
- **Agregar una regla de calidad**: añadir una llamada a `regla(...)` en `src/quality/checks.py` y una prueba en `tests/test_pipeline.py`. El parámetro `critica` decide si detiene la carga. En el registro de la tarea, las reglas informativas incumplidas aparecen como `AVISO` y las críticas como `FALLA`.
- **Programar la ejecución**: en `airflow/dags/medallon_etl_dag.py`, cambiar `schedule=None` por `"@daily"` o por una expresión cron como `"0 6 * * *"`.
- **Agregar dependencias de Python**: editar `airflow/requirements-airflow.txt` y reconstruir la imagen. Para las pruebas locales, editar `requirements.txt`.

## Seguridad

- El archivo `airflow/.env` contiene la clave Fernet y está excluido del repositorio. Se crea a partir de `.env.example` en cada equipo.
- `airflow/config/airflow.cfg` lo genera Airflow con claves propias de cada instalación y también está excluido.
- El usuario y la contraseña `airflow`, y las credenciales de PostgreSQL del compose, son los valores por defecto del compose oficial. Sirven en un laboratorio local y deben cambiarse en cualquier otro entorno.
- Los datos son sintéticos.
