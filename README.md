# Pipeline Medallion orquestado con Apache Airflow

Laboratorio de DataOps del curso Gestión de Proyectos en IA y Ciencia de Datos (Maestría en Inteligencia Artificial y Ciencia de Datos, Universidad Autónoma de Occidente). Orquestamos con Apache Airflow 3.3.2 un pipeline de arquitectura Medallion (Bronze, Silver y Gold) que limpia dos archivos de estudiantes con defectos de calidad, valida el resultado y lo carga en un Data Warehouse.

Autores: Kevin Andrés Muñoz, Javier Eduardo Terán, Miguel Ángel Lozano y Howard Osorio.

## Qué hace

```
Bronze (CSV originales)
   |  validar_bronze          existencia y contenido de los archivos
   v
Silver (datos limpios y tipados)
   |  transformar_a_silver    fechas, categorías, rangos, duplicados, perfilado
   v
Gold (tabla integrada e indicadores)
   |  integrar_a_gold         unión por student_id, edad, banda de promedio, resúmenes
   v
Compuerta de calidad
   |  verificar_calidad       diez reglas; las siete críticas detienen la carga
   v
Data Warehouse (SQLite)
      cargar_datawarehouse    carga atómica, idempotente, con registro de cada ejecución
```

Los datos de entrada son dos archivos sintéticos de estudiantes: `students_basic.csv` (264 filas) y `students_historical_gp.csv` (250 filas). Contienen identificadores duplicados, cinco formatos de fecha, categorías escritas de varias maneras, promedios con coma decimal, valores fuera de rango, valores centinela y números mezclados con texto. El resultado es una tabla de 250 estudiantes únicos, 235 de ellos con historial académico.

Cifras de la ejecución completa (detalle en [docs/analisis_resultados.md](docs/analisis_resultados.md)):

| Medida | Bronze | Silver / Gold |
|---|---|---|
| Filas de datos básicos | 264 | 250 (14 identificadores repetidos) |
| Filas de historial | 250 | 235 (15 identificadores repetidos) |
| Variantes de programa académico | 21 | 10 |
| Variantes de campus | 9 | 3 |
| Variantes de estado | 7 | 3 |
| Fechas de nacimiento (5 formatos de texto) | 260 con valor | 259 interpretadas y 1 imposible (31/02/2002) |
| Reglas de calidad aprobadas | | 9 de 10 (la restante es informativa y reporta un hallazgo) |

## Estructura del repositorio

```
airflow/                 Orquestación: DAG, imagen, docker-compose
  dags/medallon_etl_dag.py
  Dockerfile
  docker-compose.yaml
config/config.yaml       Rutas, nombres de archivo y reglas de negocio
data/                    bronze (versionado); silver, gold y warehouse se generan
docs/                    Arquitectura, decisiones, diccionario, calidad, resultados, operación
reports/                 Informes JSON de cada ejecución (se versionan como evidencia)
src/                     Lógica del pipeline, independiente de Airflow
  extract/  transform/  quality/  load/  pipeline.py  analisis.py
tests/                   Pruebas con pytest
main.py                  Pipeline y análisis completos, sin Airflow
```

## Cómo ejecutarlo

Requisitos: Docker Desktop (en Windows, con el motor WSL 2) con al menos 4 GB de memoria asignados, y Python 3.11 o superior para las pruebas.

Ejecución sin Airflow, útil para depurar:

```bash
python -m venv .venv
source .venv/bin/activate       # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
python -m pytest tests -q
```

`main.py` ejecuta el pipeline y deja los resultados en `data/silver`, `data/gold` y `data/warehouse/warehouse.db`, junto con los informes de `reports/`.

Ejecución con Airflow:

```bash
cd airflow
cp .env.example .env
# Generar una clave Fernet y pegarla en FERNET_KEY dentro de .env:
docker run --rm apache/airflow:3.3.2 python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
docker compose build
docker compose up airflow-init     # espera a que termine con "exited with code 0"
docker compose up -d
```

La primera construcción de la imagen tarda un par de minutos. La interfaz queda en http://localhost:8080 con usuario y contraseña `airflow`, los valores por defecto del compose oficial, que deben cambiarse fuera de un entorno de laboratorio. Se activa el DAG `medallon_etl_students` y se ejecuta con el botón Trigger, o desde la terminal:

```bash
docker compose exec airflow-scheduler airflow dags unpause medallon_etl_students
docker compose exec airflow-scheduler airflow dags trigger medallon_etl_students
docker compose exec airflow-scheduler airflow dags list-import-errors
```

Para detener los servicios: `docker compose down`. Con la opción `-v` también se elimina la base de metadatos de Airflow.

## Evidencias

- [Interfaz del DAG: historial por tarea y las seis ejecuciones exitosas](docs/evidencias/01_dag_grafo_y_ejecuciones.png)
- [Grafo de dependencias](docs/evidencias/02_grafo_dag.png)
- [Duración de cada ejecución](docs/evidencias/ejecuciones.txt)
- [Registro de la tarea de calidad](docs/evidencias/log_verificar_calidad.txt)

## Documentación

| Documento | Contenido |
|---|---|
| [docs/arquitectura.md](docs/arquitectura.md) | Capas, componentes y flujo de datos |
| [docs/decisiones.md](docs/decisiones.md) | Registro de decisiones técnicas con su motivo |
| [docs/diccionario_datos.md](docs/diccionario_datos.md) | Campos de cada capa y reglas aplicadas |
| [docs/calidad_de_datos.md](docs/calidad_de_datos.md) | Defectos encontrados y reglas de la compuerta |
| [docs/analisis_resultados.md](docs/analisis_resultados.md) | Resultados medidos y su interpretación |
| [docs/operacion.md](docs/operacion.md) | Guía de operación y solución de problemas |

## Licencia

MIT, ver [LICENSE](LICENSE). El archivo `airflow/docker-compose.yaml` parte del compose oficial de Apache Airflow, publicado con licencia Apache 2.0, y conserva su encabezado.
