"""Reglas de calidad de datos que se evaluan antes de cargar el Data Warehouse."""
from __future__ import annotations

import numpy as np
import pandas as pd


class CalidadError(Exception):
    """Se lanza cuando una regla critica de calidad no se cumple."""


def evaluar_gold(
    gold: pd.DataFrame, reglas: dict, ids_bronze: int | None = None, filas_anteriores: int | None = None
) -> dict:
    """Devuelve el detalle de cada regla; marca como criticas las que detienen la carga."""
    resultados = []

    def regla(nombre, cumple, detalle, critica=True):
        resultados.append(
            {"regla": nombre, "cumple": bool(cumple), "detalle": detalle, "critica": critica}
        )

    regla("gold con filas", len(gold) >= reglas["filas_minimas_gold"], f"{len(gold)} filas")
    if ids_bronze:
        perdida = 1 - len(gold) / ids_bronze
        regla(
            "sin perdida de estudiantes respecto a Bronze",
            perdida <= reglas["perdida_filas_max"],
            f"{len(gold)} de {ids_bronze} estudiantes ({perdida:.1%} de perdida, limite {reglas['perdida_filas_max']:.0%})",
        )
    if filas_anteriores:
        caida = 1 - len(gold) / filas_anteriores
        regla(
            "sin caida brusca frente a la carga anterior",
            caida <= reglas["caida_vs_carga_anterior_max"],
            f"{len(gold)} estudiantes contra {filas_anteriores} en la carga anterior "
            f"(limite de caida {reglas['caida_vs_carga_anterior_max']:.0%})",
        )
    for columna, etiqueta, limite in (
        ("historical_gpa", "promedio con datos suficientes", reglas["promedio_nulos_max"]),
        ("credits_completed", "creditos con datos suficientes", reglas["creditos_nulos_max"]),
    ):
        nulos = gold[columna].isna().mean() if len(gold) else 1.0
        regla(etiqueta, nulos <= limite, f"{nulos:.1%} de nulos (limite {limite:.0%})")
    regla("student_id unico", gold["student_id"].is_unique, f"{gold['student_id'].duplicated().sum()} repetidos")
    regla("student_id sin nulos", gold["student_id"].notna().all(), f"{gold['student_id'].isna().sum()} nulos")
    prom = gold["historical_gpa"].dropna()
    regla(
        "promedio dentro de rango",
        len(prom) > 0 and prom.between(reglas["promedio_min"], reglas["promedio_max"]).all(),
        f"min={prom.min():.2f} max={prom.max():.2f}" if len(prom) else "sin datos",
    )
    anios = gold["enrollment_year"].dropna().astype(float)
    regla(
        "anio de ingreso valido",
        len(anios) > 0 and anios.between(reglas["anio_ingreso_min"], reglas["anio_ingreso_max"]).all(),
        f"min={anios.min():.0f} max={anios.max():.0f}" if len(anios) else "sin datos",
    )
    cred = gold["credits_completed"].dropna()
    regla(
        "creditos dentro de rango",
        len(cred) > 0 and cred.between(reglas["creditos_min"], reglas["creditos_max"]).all(),
        f"max={cred.max():.0f} (limite {reglas['creditos_max']})" if len(cred) else "sin datos",
    )
    cpp = gold["creditos_por_periodo"].dropna()
    regla(
        "creditos por periodo plausibles",
        bool(np.isfinite(cpp).all() and (cpp <= reglas["creditos_por_periodo_max"]).all()),
        f"max={cpp.max():.1f} (limite {reglas['creditos_por_periodo_max']})",
    )
    cobertura = gold["tiene_historial"].mean()
    regla(
        "cobertura del historial",
        cobertura >= reglas["cobertura_historico_minima"],
        f"{cobertura:.1%} con historial (minimo {reglas['cobertura_historico_minima']:.0%})",
        critica=False,
    )
    graduados = gold[(gold["student_status"] == "Graduado") & gold["credits_completed"].notna()]
    if len(graduados):
        coherentes = (graduados["credits_completed"] >= reglas["creditos_graduacion_min"]).mean()
        regla(
            "graduados con avance coherente",
            coherentes >= reglas["graduados_coherentes_minimo"],
            f"{coherentes:.1%} de {len(graduados)} graduados con al menos "
            f"{reglas['creditos_graduacion_min']} creditos (minimo {reglas['graduados_coherentes_minimo']:.0%})",
            critica=False,
        )
    else:
        regla("graduados con avance coherente", True, "sin graduados con creditos registrados", critica=False)
    nulos = gold[["program", "campus", "student_status"]].isna().mean().max()
    regla(
        "nulos en categorias",
        nulos <= reglas["nulos_categorias_max"],
        f"maximo {nulos:.1%} por columna (limite {reglas['nulos_categorias_max']:.0%})",
        critica=False,
    )
    return {
        "filas": int(len(gold)),
        "reglas": resultados,
        "aprobado": all(r["cumple"] for r in resultados if r["critica"]),
    }


def exigir_calidad(informe: dict) -> None:
    fallidas = [r for r in informe["reglas"] if r["critica"] and not r["cumple"]]
    if fallidas:
        detalle = "; ".join(f"{r['regla']} ({r['detalle']})" for r in fallidas)
        raise CalidadError(f"Reglas criticas incumplidas: {detalle}")
