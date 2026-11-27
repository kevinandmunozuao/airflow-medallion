# Calidad de los datos

La calidad se trata en dos momentos. Al pasar a Silver se corrigen o se descartan los defectos y se cuenta cuántos había; antes de cargar, el control de calidad comprueba que el resultado sirve y que no se degradó. Los conteos de Bronze salen de `reports/perfil_bronze_vs_silver.json`.

## Qué traían los archivos

En los datos básicos hay 14 identificadores repetidos, cinco formatos de fecha de nacimiento (59 con `DD/MM/AAAA`, 51 con `AAAA-MM-DD`, 51 con `Mes DD, AAAA`, 50 con `DD-Mes-AAAA` y 49 con `MM-DD-AAAA`), una fecha imposible (31/02/2002), 8 formas de escribir el género, 21 de escribir el programa, 9 la sede y 7 el estado, dos años de ingreso fuera de rango (1995 y 2035), 25 teléfonos sin el formato estándar y 23 correos con mayúsculas. Todo se corrige o pasa a nulo.

En el historial hay 15 identificadores repetidos, tres formatos de fecha de actualización más un texto (`fecha_desconocida`), 15 promedios con coma decimal (`3,45`) que se convierten sin pérdida, dos promedios fuera de la escala de 0 a 5 (-1,00 y 8,7), 10 créditos escritos con texto (`59 créditos`), uno negativo y uno de 999, y períodos de 0 y de 35 cuando lo normal es de 1 a 12. El 999 parece un código de dato faltante y el 0 con 90 créditos aprobados es imposible. El 999 apareció al ver el máximo de créditos en Gold, y el 0 porque los créditos por período daban infinito.

## El control antes de cargar

Se evalúa sobre Gold en `src/quality/checks.py`. Son catorce reglas: once críticas, que detienen la carga, y tres informativas, que quedan en el informe y en la tabla `dw_calidad` del warehouse.

Las críticas piden que Gold tenga filas; que no se pierdan más de 5 % de los estudiantes de Bronze; que no caigan más de 30 % frente a la carga anterior (esta regla aparece desde la segunda carga); que no falte más de 25 % de los promedios ni de los créditos; que el identificador sea único y sin nulos; que el promedio esté entre 0 y 5, los créditos entre 0 y 250 y el año de ingreso entre 2000 y 2026; y que los créditos por período no pasen de 30 ni sean infinitos.

Las informativas miden la cobertura del historial (al menos 90 %, hoy 94,0 %), los nulos en programa, sede y estado (hasta 5 %, hoy 2,4 %) y la coherencia de los graduados: que al menos 90 % tenga 120 créditos o más. Esta última no se cumple (24,2 % de 33 graduados) y aparece como aviso en cada corrida; la analizamos en el documento de resultados.

Las reglas de rango casi no pueden fallar con los datos reales, porque la limpieza ya pasa a nulo todo lo que está fuera de esos mismos rangos. Sirven como defensa si alguien cambia la limpieza, y lo que sí detecta datos degradados son las reglas de nulos, de pérdida de filas y de caída frente a la carga anterior. Lo comprobamos de dos maneras: con 70 % de los promedios ilegibles el control falla y la carga no se hace, y con los archivos de Bronze recortados a 20 filas, después de una carga completa, falla por la caída frente a la carga anterior. Las dos situaciones están en las pruebas y la primera se ejecutó también en Airflow.

## Pruebas

Hay 36 pruebas en `tests/`, más una del DAG que necesita Airflow instalado. Cubren cada formato de fecha y los casos que deben dar nulo; la unificación de categorías, correos, teléfonos y nombres; los valores fuera de rango y los que representan dato faltante; los duplicados; la ejecución completa sobre una copia de los datos; que la carga repetida no duplique estudiantes; que un fallo a mitad de la carga deje intacto el warehouse; y que el control bloquee un promedio de 9,5, un identificador repetido, un cociente infinito, un historial ilegible y un Bronze truncado.
