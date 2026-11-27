# Análisis de resultados

Las cifras salen de tres informes que genera el propio repositorio: `reports/perfil_bronze_vs_silver.json`, `reports/calidad_gold.json` y `reports/analisis_resultados.json` (lo escribe `python main.py` desde `src/analisis.py`). Los datos son sintéticos, así que lo que decimos vale para estos archivos y no para una institución real.

## Qué cambió con la limpieza

Antes de limpiar, un `GROUP BY programa` devolvía 21 filas; después, 10. Con la sede ocurre algo parecido (9 variantes para 3 sedes) y con el estado (7 para 3). En los datos básicos quedaron 250 estudiantes únicos de 264 filas, y en el historial 235 de 250. Los promedios nulos pasan de 8 a 10 aunque el archivo tiene menos filas: dos valores fuera de la escala (-1,00 y 8,7) se volvieron nulos. Las 15 comas decimales y los 10 créditos escritos con texto se convirtieron sin perder el dato.

## Un solo 999 cambió el panorama de un programa

Un registro traía 999 créditos. Medido con el tope de 250 créditos que lo descarta y sin él:

| | Con el 999 | Sin el 999 |
|---|---|---|
| Estudiantes con créditos | 227 | 226 |
| Media de créditos | 77,3 | 73,2 |
| Desviación estándar | 79,4 | 50,5 |
| Máximo | 999 | 180 |
| Créditos medios de Derecho | 131,8 | 65,1 |

Derecho tiene 16 estudiantes, de los cuales 13 tienen créditos registrados, y el 999 era de uno de ellos. Con ese valor parecía el programa más avanzado, con 131,8 créditos medios contra 90,7 de Economía; sin él queda en 65,1, cerca de Arquitectura (62,1) e Ingeniería de Sistemas (62,5) y por encima de Marketing (56,1). El tope de 250 créditos es una decisión nuestra: el máximo válido en los datos es 180 y un plan de pregrado usual queda por debajo, pero un 200 pasaría sin aviso.

El 0 en períodos tenía un efecto parecido en otro indicador: un estudiante con 90 créditos y 0 períodos daba créditos por período infinitos. Descartado el 0, ese indicador queda entre 12,0 y 21,0, con media de 16,0 y desviación de 1,8.

## La población

Gold tiene 250 estudiantes: 164 activos, 47 suspendidos, 35 graduados y 4 sin estado. El promedio de los 225 estudiantes que tienen dato va de 2,24 a 4,90, con media de 3,55, mediana de 3,58 y desviación de 0,47. Hay 163 estudiantes en la banda media (de 3,0 a menos de 4,0), 34 en la alta, 28 en la baja y 25 sin promedio. El 94,0 % tiene historial. Seis estudiantes no tienen sede y tres no tienen programa, por eso las sedes suman 244 y los programas 247 en los resúmenes; las pruebas que cruzan sede y estado usan 240.

## Qué explica el promedio

Probamos si el promedio se asocia con el estado, el programa, la sede, el género, los créditos y la edad.

| Comparación | Prueba | Estadístico | p |
|---|---|---|---|
| Promedio por estado | Kruskal-Wallis | H = 2,75 | 0,253 |
| Promedio por programa | Kruskal-Wallis | H = 5,05 | 0,830 |
| Promedio por sede | Kruskal-Wallis | H = 0,39 | 0,824 |
| Promedio por género | Kruskal-Wallis | H = 0,38 | 0,535 |
| Promedio y créditos (n = 216) | Spearman | rho = 0,081 | 0,236 |
| Promedio y edad (n = 221) | Spearman | rho = -0,016 | 0,811 |
| Estado por sede | Chi cuadrado, 4 gl | 7,52 | 0,111 |

Ninguna variable explica el promedio: la distancia entre la media más alta y la más baja es de 0,15 por estado, 0,20 por programa, 0,07 por sede y 0,05 por género, frente a una desviación de 0,47, y ninguna prueba llega a significancia. Con grupos de 13 a 30 estudiantes por programa solo detectaríamos diferencias grandes, de modo que esto es falta de evidencia y no prueba de que no haya relación. Tampoco corregimos por hacer siete pruebas, y el p de 0,111 de estado por sede es el más bajo de los siete, algo que con tantas comparaciones puede ocurrir por azar.

## Una consulta sobre el warehouse

Para ver cómo se usaría el Data Warehouse, esta consulta responde en qué sede se concentra la suspensión:

```sql
SELECT campus, COUNT(*) AS estudiantes,
       ROUND(100.0 * SUM(CASE WHEN student_status = 'Suspendido' THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_suspendidos
FROM dw_estudiantes WHERE campus IS NOT NULL
GROUP BY campus ORDER BY pct_suspendidos DESC;
```

El resultado es 28,4 % en Norte (74 estudiantes), 15,9 % en Sur (82) y 13,6 % en Central (88). Norte suspende al doble que las otras dos, aunque la prueba de chi cuadrado sobre los 240 estudiantes con sede y estado no lo confirma, así que sería la primera cifra para vigilar con más datos.

## Los graduados no concuerdan con su avance

La regla informativa de coherencia no se cumple: solo 8 de los 33 graduados con créditos registrados tienen 120 créditos o más. El porcentaje depende del umbral, que es un supuesto nuestro:

| Créditos mínimos | 60 | 80 | 100 | 120 | 140 |
|---|---|---|---|---|---|
| Graduados que lo cumplen | 63,6 % | 48,5 % | 36,4 % | 24,2 % | 18,2 % |

Aun con 60 créditos, uno de cada tres graduados no llega. Entre los activos, el 17,2 % supera los 120 créditos, y la diferencia de créditos entre graduados (media de 84,2) y activos (69,9) no es significativa (Mann-Whitney, p = 0,11). Además, 12 de los 35 graduados ingresaron en 2024 o después. Lo que sacamos de esto es que, en estos datos, la columna de estado no guarda relación con el avance académico y no sirve como filtro para saber quién terminó. No lo corregimos en el pipeline porque exige conocer el plan de estudios. La regla queda como aviso, y por eso sale en cada corrida.

## Cómo se comportó en Airflow

Corrimos el DAG once veces. Nueve terminaron en éxito, con duraciones de entre 7,0 y 18,2 s (las más lentas, de 17 y 18 s, fueron las primeras después de levantar o recrear los contenedores), y dos fallaron a propósito. El detalle de cada una está en `docs/evidencias/ejecuciones.txt` y en `docs/evidencias/fallos_provocados.txt`. El pipeline en Python tarda cerca de 4 segundos con todas las pruebas; el resto del tiempo de una corrida es de arranque de Airflow y no de procesamiento.

En el primer fallo cambiamos 175 de los 250 promedios por "N/D": el control de calidad dio 74,0 % de nulos contra un límite de 25 %, `verificar_calidad` falló sin reintentarse y `cargar_datawarehouse` quedó en `upstream_failed`; el warehouse conservó los 250 estudiantes. En el segundo renombramos `students_basic.csv`: `validar_bronze` falló, se reintentó 31 segundos después, volvió a fallar y las cuatro tareas siguientes quedaron en `upstream_failed`.

Cada carga guarda el resultado de las reglas en `dw_calidad`, lo que permite ver cómo evoluciona la calidad de una corrida a otra.
