# Registro de decisiones técnicas

## DEC-001: La lógica vive en `src/` y el DAG coordina

El tutorial del docente ("Apache Airflow en Windows con WSL2 y Docker", octubre de 2026) pone el código de cada capa dentro de las tareas del DAG, lo que obliga a levantar Airflow para probar cualquier cambio. Nosotros dejamos cada paso como una función de `src/pipeline.py`, y las tareas del DAG importan esa función y la ejecutan con la ruta del proyecto montado.

Las 33 pruebas corren en unos 7 segundos sin contenedores, y `main.py` ejecuta el mismo flujo sin Airflow. El costo es una capa de importación que hay que mantener cuando se renombra una función.

## DEC-002: Los valores inválidos pasan a nulo y no se imputan

Los datos traen promedios negativos, años de ingreso 1995 y 2035, 999 créditos, 0 períodos con 90 créditos y fechas imposibles como 31/02/2002. Un valor fuera del rango definido se convierte en nulo en Silver. No lo reemplazamos por la media ni por una estimación.

Un nulo se puede contar y reportar, y un valor imputado se confunde con uno real. Como consecuencia, Gold conserva nulos en `historical_gpa` (25 de 250) y en `credits_completed` (24), y las medias se calculan sobre los datos válidos.

## DEC-003: El formato de las fechas se decide por el separador

Los archivos mezclan cinco formatos de texto. Los más ambiguos son `DD/MM/AAAA` y `MM-DD-AAAA`, porque para los días del 1 al 12 se leen igual.

En las 265 fechas con ese aspecto de los dos archivos, las que llevan barra tienen el primer campo mayor que 12 en 107 casos y nunca el segundo. Las que llevan guion numérico tienen el segundo campo mayor que 12 en 120 casos y nunca el primero. Cada separador corresponde a un orden distinto de campos. Los 6 pares de registros básicos duplicados cuyas fechas están escritas en formatos distintos coinciden con esta regla.

La barra se interpreta como día y mes. El guion numérico se interpreta como mes y día, con respaldo a día y mes si el primero no es válido. Es una inferencia respaldada por los datos y no una garantía: debería confirmarse con la fuente. La función `parsear_fecha` concentra la regla y tiene una prueba por formato.

## DEC-004: Una categoría toma la escritura más frecuente de sus variantes

El programa aparece como `Psicología`, ` psicologia `, `PSICOLOGIA` y otras variantes. Las agrupamos por una clave sin tildes, en mayúsculas y sin espacios repetidos, y la escritura canónica es la más frecuente del grupo. En caso de empate gana la que empieza con mayúscula y conserva las tildes.

Así evitamos mantener un diccionario manual de categorías, que quedaría desactualizado con cada programa nuevo. Sin el desempate, un grupo con dos variantes de frecuencia uno elegía la primera en aparecer, y por eso hay una prueba para ese caso. Si un valor erróneo fuera mayoritario, se volvería el canónico; el perfilado reporta las variantes antes y después, de modo que un cambio inesperado se nota.

## DEC-005: Un solo registro por estudiante

En los datos básicos se conserva la fila con menos nulos. En el historial se conserva la de fecha de actualización más reciente y, en empate, la más completa.

De los 14 duplicados básicos, 6 son copias exactas y 8 difieren en formato (mayúsculas, espacios, teléfono, fecha o correo). Tras la limpieza los 14 coinciden, por lo que el criterio de desempate no cambia el resultado en estos datos. En el historial sí importa, porque ahí los duplicados pueden traer valores distintos.

## DEC-006: La compuerta distingue reglas críticas de informativas

Siete reglas detienen la carga: Gold con filas, identificador único y sin nulos, promedio en rango, créditos en rango, año de ingreso válido y créditos por período plausibles. Tres solo se reportan: cobertura del historial (mínimo 90 %), nulos en categorías (máximo 5 %) y coherencia entre el estado de graduado y los créditos aprobados.

Un identificador repetido o un promedio de 9,5 corrompen cualquier análisis posterior y no deben llegar al Data Warehouse. Una cobertura baja, o un estado que no concuerda con el avance académico, es información que el usuario debe conocer, pero no invalida los datos que sí están ni se puede corregir sin consultar a la fuente. El informe completo se escribe en `reports/calidad_gold.json` aunque la tarea falle.

## DEC-007: Los umbrales de negocio vienen de la configuración

Los rangos de promedio, años, edad, créditos y períodos, las bandas de promedio y los límites de las reglas informativas están en `config/config.yaml`. Las funciones de limpieza, perfilado, integración y calidad reciben esos valores como argumento y no definen valores por defecto. Cambiar la escala de calificaciones o el máximo de créditos no exige tocar código ni reconstruir la imagen, y el perfilado y la limpieza siempre usan el mismo umbral.

## DEC-008: Carga atómica e idempotente con registro de auditoría

La carga escribe el warehouse completo en un archivo temporal y lo reemplaza de una sola vez. Si falla una tabla, el warehouse anterior queda intacto, cosa que verifica una prueba con un fallo simulado en la segunda tabla. Las tablas de datos se reemplazan en cada carga y `dw_cargas` conserva el historial de todas las cargas.

Repetir una ejecución no duplica estudiantes, pero cada intento exitoso agrega sus filas a `dw_cargas`. En Windows el reemplazo del archivo falla si otro programa tiene abierta la base; la carga reintenta cinco veces y, si no lo logra, deja un mensaje claro y el warehouse anterior intacto.

## DEC-009: SQLite como Data Warehouse de laboratorio

El compose de Airflow ya incluye PostgreSQL, pero para sus metadatos. Usamos SQLite en un archivo dentro de `data/warehouse/`, que no necesita un servicio adicional y se puede revisar con cualquier cliente SQL. Para este volumen no vimos ventaja en PostgreSQL.

SQLite no admite escrituras concurrentes. Con más de un proceso escritor habría que migrar, y el cambio queda acotado a `load/load_datawarehouse.py` (DEC-001).

## DEC-010: Imagen extendida y montajes mínimos

La imagen se construye desde `apache/airflow:3.3.2` e instala pandas, numpy y PyYAML con versiones fijas. Las dependencias van en la imagen porque instalarlas en tiempo de ejecución es lento y frágil.

El código y los datos se montan como volúmenes y no se copian a la imagen: un cambio se ve en la siguiente ejecución sin reconstruir. Se montan solo `src` y `config` (de lectura), `data` y `reports`. El resto del repositorio, incluidos `airflow/.env` y `.git`, queda fuera de los contenedores. En un despliegue real copiaríamos el código a la imagen para fijar una versión.

## DEC-011: DAG sin programación y sin recuperación de períodos

`schedule=None` y `catchup=False`. Los datos de entrada son un archivo fijo y no hay períodos que reprocesar, así que la ejecución es manual. Pasar a una ejecución periódica solo requiere cambiar `schedule`.
