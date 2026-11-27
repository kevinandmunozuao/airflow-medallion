# Pipeline Medallion orquestado con Apache Airflow

Laboratorio de DataOps del curso Gestión de Proyectos en IA y Ciencia de Datos (Maestría en Inteligencia Artificial y Ciencia de Datos, Universidad Autónoma de Occidente).

Autores: Kevin Andrés Muñoz, Javier Eduardo Terán, Miguel Ángel Lozano y Howard Osorio.

## De qué se trata

Partimos del tutorial del curso, que pasa un proceso ETL de un script Python a un flujo en Airflow 3.3.2 con Docker, y lo aplicamos a los dos archivos de estudiantes que trae el laboratorio: `students_basic.csv` (264 filas) y `students_historical_gp.csv` (250). Son datos sintéticos y están sucios a propósito: identificadores repetidos, cinco formatos de fecha, programas escritos de veintiún maneras, promedios con coma decimal, créditos como "59 créditos" y valores como 999 que representan dato faltante. El pipeline los limpia en tres capas (Bronze, Silver y Gold), revisa la calidad del resultado antes de cargarlo y lo deja en un Data Warehouse de SQLite con 250 estudiantes únicos.

```
Bronze (CSV originales)
   |  validar_bronze          existencia y contenido de los archivos
   v
Silver (datos limpios, con el tipo de dato correcto)
   |  transformar_a_silver    fechas, categorías, rangos, duplicados
   v
Gold (tabla integrada e indicadores)
   |  integrar_a_gold         unión por student_id, edad, banda de promedio, resúmenes
   v
   |  verificar_calidad       catorce reglas; las once críticas detienen la carga
   v
Data Warehouse (SQLite)
      cargar_datawarehouse    se carga completo o no se carga, y repetir no duplica
```

La lógica vive en `src/` y el DAG solo la coordina, así que las pruebas corren sin levantar Airflow. Lo que más nos interesó del laboratorio fue ver qué hace Airflow cuando algo sale mal. Por eso provocamos dos fallos y guardamos la evidencia: con 175 de 250 promedios ilegibles, el control de calidad frena la carga y `cargar_datawarehouse` queda en `upstream_failed`; con un archivo de Bronze ausente, `validar_bronze` se reintenta una vez a los 30 segundos y falla (ver `docs/evidencias/fallos_provocados.txt`).

Antes y después de limpiar:

| | Bronze | Silver y Gold |
|---|---|---|
| Filas de datos básicos | 264 | 250 (14 identificadores repetidos) |
| Filas de historial | 250 | 235 (15 identificadores repetidos) |
| Variantes de programa, sede y estado | 21, 9 y 7 | 10, 3 y 3 |
| Fechas de nacimiento (cinco formatos) | 260 con valor | 259 interpretadas y una imposible, 31/02/2002 |

## Cómo ejecutarlo

Requisitos: Docker Desktop (en Windows, con WSL 2) con al menos 4 GB de memoria, y Python 3.11 o superior para las pruebas.

Sin Airflow, para depurar:

```bash
python -m venv .venv
source .venv/bin/activate       # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py                  # pipeline y análisis; deja los resultados en data/ y reports/
python -m pytest tests -q
```

Con Airflow:

```bash
cd airflow
cp .env.example .env
# generar una clave Fernet y pegarla en FERNET_KEY, dentro de .env:
docker run --rm apache/airflow:3.3.2 python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
docker compose build
docker compose up airflow-init     # termina con "exited with code 0"
docker compose up -d
```

La interfaz queda en http://localhost:8080, con usuario y contraseña `airflow` (los valores por defecto del compose oficial, solo para el laboratorio). Se activa el DAG `medallon_etl_students` y se ejecuta desde el botón Trigger, o por terminal:

```bash
docker compose exec airflow-scheduler airflow dags unpause medallon_etl_students
docker compose exec airflow-scheduler airflow dags trigger medallon_etl_students
docker compose exec airflow-scheduler airflow dags list-import-errors
```

`docker compose down` detiene los servicios; con `-v` también borra la base de metadatos de Airflow.

## Evidencias

![DAG con el historial de ejecuciones](docs/evidencias/01_dag_grafo_y_ejecuciones.png)

![Fallo del control de calidad: verificar_calidad en rojo y la carga en upstream_failed](docs/evidencias/03_fallo_de_calidad.png)

También están el [grafo de dependencias](docs/evidencias/02_grafo_dag.png), el [fallo por archivo ausente](docs/evidencias/04_fallo_archivo_ausente.png), la [duración de cada corrida](docs/evidencias/ejecuciones.txt), el [registro de las reglas de calidad](docs/evidencias/log_verificar_calidad.txt) y el [detalle de los fallos](docs/evidencias/fallos_provocados.txt).

## Estructura y documentación

```
airflow/    DAG, imagen y docker-compose
config/     rutas, nombres de archivo y reglas
data/       bronze (versionado); silver, gold y warehouse se generan
reports/    informes de la última ejecución, versionados como evidencia
src/        lógica del pipeline, sin dependencia de Airflow
tests/      pruebas con pytest
docs/       arquitectura, decisiones, diccionario, calidad, resultados y operación
```

- [docs/arquitectura.md](docs/arquitectura.md): capas, tareas y warehouse.
- [docs/decisiones.md](docs/decisiones.md): decisiones y alternativas que descartamos.
- [docs/diccionario_datos.md](docs/diccionario_datos.md): campos de cada capa.
- [docs/calidad_de_datos.md](docs/calidad_de_datos.md): defectos encontrados y reglas de control.
- [docs/analisis_resultados.md](docs/analisis_resultados.md): resultados y su lectura.
- [docs/operacion.md](docs/operacion.md): comandos y solución de problemas.

La prueba del DAG (`tests/test_dag.py`) solo corre donde está instalado Airflow: en la imagen del compose y en el segundo trabajo de la integración continua. En un entorno con solo `requirements.txt` aparece como omitida.

Licencia MIT, ver [LICENSE](LICENSE). El archivo `airflow/docker-compose.yaml` parte del compose oficial de Apache Airflow (licencia Apache 2.0) y conserva su encabezado.
