# Decisiones

Las que discutimos de verdad y lo que descartamos en cada caso. Lo demás (SQLite como warehouse, `schedule=None` mientras la entrada es un archivo fijo, la imagen extendida con versiones fijas de pandas, numpy y PyYAML) está explicado en la arquitectura y en los archivos de configuración.

## La lógica en `src/` y no dentro de las tareas

El tutorial del curso arma un proyecto con `src/extract`, `transform` y `load` y un DAG con una tarea por capa. Seguimos esa estructura, pero cada tarea importa una función de `src/pipeline.py` en lugar de contener el código, para poder probar la limpieza con `pytest` sin levantar Airflow. Un solo `main.py` corre el mismo flujo cuando solo queremos depurar.

## Valores inválidos a nulo, sin imputar

Hay promedios de -1,00 y de 8,7, años de ingreso 1995 y 2035, 999 créditos y fechas imposibles como el 31/02/2002. Pensamos en reemplazarlos por la media del programa y lo descartamos: un valor imputado se confunde con uno real, mientras que un nulo se puede contar. Por eso Gold conserva 25 promedios y 24 créditos nulos, y las medias se calculan con los datos válidos.

## Las fechas se interpretan por el separador

`DD/MM/AAAA` y `MM-DD-AAAA` se leen igual para los días del 1 al 12. Revisamos las 265 fechas con ese aspecto: con barra, el primer campo supera 12 en 107 casos y el segundo nunca; con guion numérico ocurre lo contrario, 120 veces el segundo y ninguna el primero. Cada separador corresponde a un orden de campos, así que la barra es día y mes, y el guion es mes y día. Los seis registros básicos repetidos que traen la fecha en dos formatos coinciden con esa regla. Es una inferencia y habría que confirmarla con quien generó los archivos.

## Las categorías toman la forma que más se repite

Descartamos un diccionario manual de programas porque cada programa nuevo lo rompería. Agrupamos las variantes por una clave sin tildes ni mayúsculas, y la forma correcta es la más frecuente del grupo; en empate, la que empieza en mayúscula y conserva las tildes. Ese desempate salió de una prueba: con dos variantes de frecuencia uno, el código elegía la primera que aparecía.

## Un solo registro por estudiante

En los datos básicos nos quedamos con la fila con menos nulos. En el historial, con la fecha de actualización más reciente. De los 14 identificadores repetidos de los datos básicos, 6 son copias exactas y 8 difieren solo en el formato; en el historial, 10 de 15 traen promedio o créditos distintos: son fotografías del mismo estudiante en fechas diferentes. Al quedarnos con la última perdemos la evolución. Si el warehouse tuviera que responder cómo cambió el promedio de un estudiante, habría que guardar una fila por fecha, y eso no lo hicimos.

## Un control de calidad que mire la degradación y no solo los rangos

Nuestra primera versión del control exigía sobre Gold los mismos rangos que la limpieza ya aplicaba en Silver: no podía fallar. Con 70 % de los promedios ilegibles, aprobaba y cargaba. Ahora, además de los rangos, las reglas críticas miran la degradación: un máximo de 25 % de nulos en promedio y en créditos, que no se pierdan más de 5 % de los estudiantes de Bronze, y que el número de estudiantes no caiga más de 30 % frente a la carga anterior. Las reglas informativas (cobertura del historial, nulos en categorías y la coherencia de los graduados) no frenan la carga y quedan registradas en cada corrida.

## La carga al warehouse es un reemplazo atómico

`to_sql` hace una transacción por tabla; si fallaba la segunda, quedaban datos nuevos con resúmenes viejos. Escribimos el warehouse completo en un archivo temporal y lo reemplazamos de una vez. En Windows el reemplazo falla si otro programa tiene abierta la base, así que reintenta cinco veces antes de dar un mensaje claro y dejar la base anterior intacta.
