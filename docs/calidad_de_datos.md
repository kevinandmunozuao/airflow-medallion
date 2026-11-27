# Calidad de datos

La calidad se trata en dos momentos. Durante la transformación a Silver se corrigen o se descartan los defectos y se mide cuántos había. Antes de la carga, la compuerta de calidad comprueba que el resultado cumple las reglas mínimas para usar los datos.

## Defectos encontrados en Bronze

Medidos por `src/quality/perfilado.py` y guardados en `reports/perfil_bronze_vs_silver.json`.

### Datos básicos de estudiantes

| Defecto | Cantidad | Tratamiento |
|---|---|---|
| Identificadores repetidos | 14 | Se conserva un registro por estudiante |
| Formatos de fecha de nacimiento | 5 (59 con DD/MM/AAAA, 51 con AAAA-MM-DD, 51 con Mes DD, AAAA, 50 con DD-Mes-AAAA y 49 con MM-DD-AAAA) | Se convierten a una fecha única |
| Fecha imposible | 1 (31/02/2002) | Nulo |
| Variantes de género | 8, para 2 valores | `F` o `M` |
| Variantes de programa | 21, para 10 programas | Una escritura por programa |
| Variantes de campus | 9, para 3 sedes | Una escritura por sede |
| Variantes de estado | 7, para 3 estados | Una escritura por estado |
| Años de ingreso fuera de rango | 2 (1995 y 2035) | Nulo |
| Teléfonos sin formato estándar | 25 | `+57 3XX XXX XXXX` o nulo |
| Correos con mayúsculas | 23 | Minúsculas |

### Historial académico

| Defecto | Cantidad | Tratamiento |
|---|---|---|
| Identificadores repetidos | 15 | Se conserva la actualización más reciente |
| Formatos de fecha de actualización | 3 más un texto no fecha | Fecha única; `fecha_desconocida` pasa a nulo |
| Promedios con coma decimal | 15 | Se convierte la coma a punto |
| Promedios fuera de la escala 0 a 5 | 2 | Nulo |
| Créditos con texto | 10 | Se extrae el número |
| Créditos negativos | 1 | Nulo |
| Créditos sobre el máximo (999) | 1 | Nulo |
| Períodos fuera de 1 a 20 | 2 (un 0 y un 35) | Nulo |

El valor 999 en créditos es un código de dato faltante habitual, y el 0 en períodos con 90 créditos aprobados es una combinación imposible. Ninguno de los dos se ve en los estadísticos básicos; aparecieron al revisar Gold, por el valor máximo de créditos y por un cociente de créditos por período infinito.

## Compuerta de calidad

Implementada en `src/quality/checks.py`. Se evalúa sobre Gold antes de cargar el Data Warehouse.

| Regla | Tipo | Criterio | Resultado |
|---|---|---|---|
| Gold con filas | Crítica | Al menos una fila | 250 filas |
| Identificador único | Crítica | Sin repetidos | 0 repetidos |
| Identificador sin nulos | Crítica | Sin nulos | 0 nulos |
| Promedio dentro de rango | Crítica | Entre 0 y 5 | Mínimo 2,24 y máximo 4,90 |
| Créditos dentro de rango | Crítica | Entre 0 y 250 | Máximo 180 |
| Año de ingreso válido | Crítica | Entre 2000 y 2026 | De 2019 a 2025 |
| Créditos por período plausibles | Crítica | Finito y no mayor a 30 | Máximo 21,0 |
| Cobertura del historial | Informativa | Al menos 90 % | 94,0 % |
| Graduados con avance coherente | Informativa | Al menos 90 % de los graduados con 120 créditos o más | 24,2 % de 33 graduados: no se cumple |
| Nulos en categorías | Informativa | Hasta 5 % por columna | Máximo 2,4 % |

Una regla crítica incumplida lanza `CalidadError`, la tarea falla y la carga no se ejecuta. Las reglas informativas quedan en el informe. En ambos casos el informe completo se escribe antes de decidir, por lo que siempre se puede revisar qué ocurrió.

## Pruebas

Las 32 pruebas de `tests/` cubren:

- Cada formato de fecha y los casos que deben devolver nulo.
- Estandarización de categorías, correos, teléfonos y nombres.
- Valores fuera de rango, centinelas y períodos incoherentes.
- Eliminación de duplicados y esquemas no reconocidos.
- Ejecución completa sobre una copia temporal de los datos.
- Carga idempotente y registro de cada ejecución.
- Que la compuerta bloquee un promedio de 9,5, un identificador repetido y un cociente infinito.
- Que falte un archivo de Bronze detenga la validación.
- Que un incumplimiento de una regla informativa se reporte sin detener la carga.
