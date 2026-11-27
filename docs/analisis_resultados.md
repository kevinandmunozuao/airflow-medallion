# Análisis de resultados

Reunimos aquí lo que medimos al ejecutar el pipeline sobre los dos archivos de estudiantes y cómo lo interpretamos. Las cifras salen de tres informes que genera el propio repositorio: `reports/perfil_bronze_vs_silver.json`, `reports/calidad_gold.json` y `reports/analisis_resultados.json` (este último lo escribe `python main.py` a partir de `src/analisis.py`). Los datos son sintéticos, de modo que las conclusiones describen estos archivos y no a una institución real.

## 1. Efecto de la limpieza

| Medida | Bronze | Silver |
|---|---|---|
| Registros básicos | 264 | 250 |
| Registros de historial | 250 | 235 |
| Variantes de género | 8 | 2 |
| Variantes de programa | 21 | 10 |
| Variantes de campus | 9 | 3 |
| Variantes de estado | 7 | 3 |
| Créditos con texto, negativos o sobre el máximo | 12 | 0 (los textos se convierten a número; los otros dos casos pasan a nulo) |

Con 21 variantes de programa, una consulta agrupada por programa devuelve más del doble de filas que con las 10 reales, cada una con un conteo parcial.

Los promedios nulos pasan de 8 a 10 aunque el archivo se reduce de 250 a 235 filas. Los dos adicionales son valores fuera de la escala de 0 a 5 (uno de ellos -1,00) que descartamos en Silver. Un promedio imposible queda como nulo y no entra en las medias. Además, 15 promedios venían con coma decimal (`3,45`) y se convierten a número sin pérdida.

## 2. Un valor centinela distorsionaba los créditos

Un único registro traía 999 créditos aprobados. Medimos los indicadores con y sin el tope de 250 créditos que lo descarta:

| Indicador | Con el 999 | Sin el 999 |
|---|---|---|
| Registros con créditos | 227 | 226 |
| Media de créditos | 77,3 | 73,2 |
| Desviación estándar | 79,4 | 50,5 |
| Máximo | 999 | 180 |
| Créditos medios de Derecho | 131,8 | 65,1 |

Derecho tiene 16 estudiantes y el 999 pertenecía a uno de ellos. Con ese valor, el programa aparecía con 131,8 créditos medios, 41 más que el siguiente (Economía, con 90,7). Sin él queda en 65,1. Con grupos tan pequeños, un solo 999 basta para alterar el promedio de un programa, por eso lo descartamos en la limpieza.

El valor 0 en períodos también afectaba un indicador: un estudiante con 90 créditos y 0 períodos daba un cociente de créditos por período infinito. Con el 0 descartado, el indicador queda entre 12,0 y 21,0 créditos por período, con media de 16,0 y desviación de 1,8.

## 3. Perfil de la población

Gold contiene 250 estudiantes.

| Estado | Estudiantes | Con promedio | Promedio medio |
|---|---|---|---|
| Activo | 164 | 146 | 3,54 |
| Suspendido | 47 | 44 | 3,64 |
| Graduado | 35 | 33 | 3,49 |
| Sin estado | 4 | | |

El promedio acumulado de los 225 estudiantes con dato tiene media 3,55, mediana 3,58 y desviación estándar 0,47, con valores entre 2,24 y 4,90. Por bandas, 163 estudiantes están en Medio (de 3,0 a menos de 4,0), 34 en Alto, 28 en Bajo y 25 sin dato. El 94,0 % tiene historial académico, por encima del 90 % que fija la regla informativa de cobertura.

Los programas con más estudiantes son Administración de Empresas (33), Marketing (29) e Ingeniería Industrial (28). Por sede, Central tiene 88, Sur 82 y Norte 74.

## 4. Relaciones entre variables

Probamos si el promedio se asocia con el estado, el programa, la sede, el género, los créditos y la edad.

| Comparación | Prueba | Estadístico | p |
|---|---|---|---|
| Promedio por estado | Kruskal-Wallis | | 0,253 |
| Promedio por programa | Kruskal-Wallis | | 0,830 |
| Promedio por sede | Kruskal-Wallis | | 0,824 |
| Promedio por género | Kruskal-Wallis | | 0,535 |
| Promedio y créditos aprobados (n = 216) | Spearman | rho = 0,081 | 0,236 |
| Promedio y edad (n = 221) | Spearman | rho = -0,016 | 0,811 |
| Estado por sede | Chi cuadrado, 4 gl | 7,52 | 0,111 |

Ninguna asociación resulta significativa. La diferencia entre la media más alta y la más baja es de 0,15 por estado, 0,20 por programa, 0,07 por sede y 0,05 por género, frente a una desviación estándar de 0,47. Con 225 registros y datos sintéticos, este resultado no sugiere que la limpieza haya creado relaciones entre variables.

La asociación entre estado y sede es la más cercana al umbral. En Norte el 29,6 % de los estudiantes está suspendido, frente al 13,8 % en Central y el 15,9 % en Sur. Con p = 0,111 no podemos afirmar una diferencia real, pero es la primera cifra que revisaríamos con más datos.

## 5. Hallazgo de coherencia: graduados sin créditos suficientes

La regla informativa de coherencia entre estado y avance académico no se cumple. De los 33 graduados con créditos registrados, 25 tienen menos de 120 créditos aprobados, y solo el 24,2 % supera ese umbral. Además, 12 de los 35 graduados ingresaron en 2024 o después. El promedio de créditos de los graduados (84,2) supera apenas al de los activos (69,9), cuando debería ser claramente superior.

Es una contradicción entre campos y no se puede corregir con una regla de formato: resolverla requiere el plan de estudios o la fuente. Por eso la regla es informativa: deja constancia en cada ejecución sin impedir la carga, y esos registros quedan sin modificar. El umbral de 120 créditos es un supuesto nuestro.

## 6. Comportamiento operativo

| Medida | Resultado |
|---|---|
| Ejecuciones del DAG | 7, todas exitosas, con las 5 tareas en verde |
| Duración | Entre 7,4 y 10,0 s en régimen normal; 18,2 s y 17,4 s en las dos ejecuciones posteriores a levantar o recrear los servicios |
| Pruebas automáticas | 33 en unos 7 s, más una del DAG que se ejecuta en CI con Airflow instalado |
| Carga repetida | No duplica estudiantes; cada carga queda en `dw_cargas` |
| Importación del DAG | Sin errores (`airflow dags list-import-errors`) |

El detalle de cada ejecución está en [evidencias/ejecuciones.txt](evidencias/ejecuciones.txt). Las pruebas confirman que repetir la carga deja 250 estudiantes y suma una fila de auditoría por tabla, por lo que la tarea se puede reintentar sin duplicar estudiantes. Una prueba simula un fallo en la segunda tabla y comprueba que el warehouse anterior queda intacto.
