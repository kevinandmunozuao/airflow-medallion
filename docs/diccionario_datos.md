# Diccionario de datos

Los datos son sintéticos y no corresponden a personas reales. Los umbrales se leen de `config/config.yaml`.

## Capa Bronze

### `students_basic.csv` (264 filas)

| Campo | Contenido | Defectos presentes |
|---|---|---|
| `student_id` | Identificador del estudiante | 14 repetidos |
| `first_name`, `last_name` | Nombre y apellidos | Ninguno relevante |
| `gender` | Género | 8 variantes (`F`, `f`, `femenino`, `Femenino`, `M`, `m`, `masculino`, `MASCULINO`) y 5 nulos |
| `birth_date` | Fecha de nacimiento | Cinco formatos, 4 nulos y 1 fecha imposible (31/02/2002) |
| `program` | Programa académico | 21 variantes de 10 programas, por espacios, mayúsculas y falta de tildes |
| `campus` | Sede | 9 variantes de 3 sedes |
| `enrollment_year` | Año de ingreso | Texto con decimal (`2020.0`), un 1995 y un 2035 |
| `student_status` | Estado | 7 variantes de 3 estados |
| `institutional_email` | Correo | 23 con mayúsculas |
| `phone_number` | Teléfono | 25 sin el formato estándar |

### `students_historical_gp.csv` (250 filas)

| Campo | Contenido | Defectos presentes |
|---|---|---|
| `student_id` | Identificador del estudiante | 15 repetidos |
| `historical_gpa` | Promedio acumulado | 8 nulos, 15 con coma decimal (`3,45`) y 2 fuera de la escala 0 a 5 (por ejemplo, -1,00) |
| `credits_completed` | Créditos aprobados | 10 con texto (`59 créditos`), 1 negativo y 1 con 999 |
| `academic_periods_completed` | Períodos cursados | Texto (`4 periodos`), un 0 y un 35 |
| `last_update` | Fecha de la última actualización | Tres formatos, 3 nulos y 1 texto (`fecha_desconocida`) |

## Capa Silver

Mismos campos que Bronze, con estas reglas aplicadas:

| Campo | Regla |
|---|---|
| `student_id` | Texto sin espacios; un registro por estudiante |
| Nombres | Capitalización de palabras cuando venían todo en mayúsculas o minúsculas |
| `gender` | `F`, `M` o nulo |
| `program`, `campus`, `student_status` | Una sola escritura por categoría (DEC-004) |
| `birth_date` | Fecha; nulo si no es interpretable o la edad queda fuera de 15 a 80 años |
| `enrollment_year` | Entero entre 2000 y 2026; nulo fuera de ese rango |
| `institutional_email` | Minúsculas; nulo si no cumple el patrón de correo |
| `phone_number` | `+57 3XX XXX XXXX`; nulo si no tiene diez dígitos móviles |
| `historical_gpa` | Decimal entre 0 y 5; la coma decimal se convierte en punto; nulo fuera de rango |
| `credits_completed` | Entero entre 0 y 250; se extrae el número de textos como `59 créditos` |
| `academic_periods_completed` | Entero entre 1 y 20 |
| `last_update` | Fecha; en duplicados se conserva la más reciente |

## Capa Gold

`gold_data.csv` conserva todos los campos de Silver y agrega:

| Campo | Cálculo |
|---|---|
| `edad` | Años entre `birth_date` y la fecha de referencia (2026-08-31), con un decimal |
| `anios_desde_ingreso` | Año de referencia menos `enrollment_year` |
| `tiene_historial` | Verdadero si el estudiante tiene fila en el historial |
| `creditos_por_periodo` | `credits_completed` entre `academic_periods_completed`, con dos decimales |
| `banda_promedio` | Bajo (menor a 3,0), Medio (de 3,0 a menos de 4,0), Alto (4,0 o más) o Sin dato |

Resúmenes:

- `gold_resumen_programa.csv`: estudiantes, promedio medio, créditos medios y estudiantes activos por programa.
- `gold_resumen_campus_estado.csv`: estudiantes y promedio medio por sede y estado.

## Data Warehouse

Las tablas `dw_estudiantes`, `dw_resumen_programa` y `dw_resumen_campus_estado` replican los tres archivos de Gold. La tabla `dw_cargas` registra para cada carga la fecha en UTC, la tabla y el número de filas, y `dw_calidad` guarda en cada carga el resultado de cada regla de calidad (regla, si se cumplió, si era crítica y el detalle). Las dos conservan el historial de todas las cargas.

## Informes generados

| Archivo | Contenido |
|---|---|
| `reports/perfil_bronze_vs_silver.json` | Defectos medidos en Bronze y su estado en Silver |
| `reports/calidad_gold.json` | Resultado de cada regla del control de calidad en la última corrida |
| `reports/analisis_resultados.json` | Cifras del análisis de resultados: pruebas de asociación, efecto del 999, graduados y duplicados del historial |
