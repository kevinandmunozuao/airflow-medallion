"""Cifras del analisis de resultados: efecto del valor centinela y pruebas de asociacion.

Se ejecuta despues del pipeline (`python -m src.analisis`) y escribe
reports/analisis_resultados.json, que es la fuente de las cifras de docs/analisis_resultados.md.
"""
from __future__ import annotations

import json

import pandas as pd
from scipy import stats

from src.config import cargar_config
from src.extract.extract_excel import extraer_datos
from src.transform.clean_excel import extraer_numero, limpiar_historico


def _redondear(x, n=3):
    return None if pd.isna(x) else round(float(x), n)


def _descriptivos(serie: pd.Series) -> dict:
    s = serie.dropna().astype(float)
    return {
        "n": int(len(s)),
        "media": _redondear(s.mean(), 1),
        "desviacion": _redondear(s.std(), 1),
        "maximo": _redondear(s.max(), 0),
    }


def efecto_valor_centinela(gold: pd.DataFrame, cfg: dict) -> dict:
    """Compara los creditos con y sin el limite superior, que descarta el 999."""
    crudo = extraer_datos(cfg["rutas"]["bronze"] / cfg["archivos"]["bronze_historico"])
    sin_tope = limpiar_historico(crudo, {**cfg["reglas"], "creditos_max": 10**6})
    sin_tope["student_id"] = sin_tope["student_id"].astype(str)
    programas = gold[["student_id", "program"]]
    con = sin_tope.merge(programas, on="student_id", how="left")
    sin = gold[["student_id", "program", "credits_completed"]]
    por_programa = pd.DataFrame(
        {
            "con_999": con.groupby("program")["credits_completed"].mean(),
            "sin_999": sin.groupby("program")["credits_completed"].mean(),
            "estudiantes": sin.groupby("program").size(),
            "con_creditos": sin.groupby("program")["credits_completed"].count(),
        }
    ).round(1)
    return {
        "global_con_999": _descriptivos(con["credits_completed"]),
        "global_sin_999": _descriptivos(gold["credits_completed"]),
        "por_programa": por_programa.reset_index().to_dict(orient="records"),
    }


def pruebas_de_asociacion(gold: pd.DataFrame) -> dict:
    con_promedio = gold.dropna(subset=["historical_gpa"])
    resultado = {}
    for col in ["student_status", "program", "campus", "gender"]:
        grupos = [
            g["historical_gpa"].to_numpy()
            for _, g in con_promedio.dropna(subset=[col]).groupby(col)
            if len(g) >= 3
        ]
        kw = stats.kruskal(*grupos)
        resultado[f"promedio_por_{col}_kruskal"] = {
            "grupos": len(grupos),
            "h": _redondear(kw.statistic, 2),
            "p": _redondear(kw.pvalue),
        }
    for col in ["credits_completed", "edad"]:
        par = con_promedio.dropna(subset=[col])
        rho = stats.spearmanr(par["historical_gpa"], par[col])
        resultado[f"promedio_y_{col}_spearman"] = {
            "n": int(len(par)),
            "rho": _redondear(rho.statistic),
            "p": _redondear(rho.pvalue),
        }
    tabla = pd.crosstab(gold["campus"], gold["student_status"])
    chi = stats.chi2_contingency(tabla)
    resultado["estado_por_sede_chi2"] = {
        "chi2": _redondear(chi.statistic),
        "gl": int(chi.dof),
        "p": _redondear(chi.pvalue),
    }
    resultado["suspendidos_por_sede"] = {
        sede: _redondear(fila.get("Suspendido", 0) / fila.sum(), 3) for sede, fila in tabla.iterrows()
    }
    return resultado


def coherencia_graduados(gold: pd.DataFrame, minimo_creditos: int, anio_reciente: int) -> dict:
    graduados = gold[gold["student_status"] == "Graduado"]
    con_creditos = graduados.dropna(subset=["credits_completed"])
    activos = gold[gold["student_status"] == "Activo"].dropna(subset=["credits_completed"])
    sensibilidad = {
        str(u): _redondear((con_creditos["credits_completed"] >= u).mean(), 3) for u in (60, 80, 100, 120, 140)
    }
    mw = stats.mannwhitneyu(con_creditos["credits_completed"], activos["credits_completed"])
    return {
        "sensibilidad_del_umbral": sensibilidad,
        "activos_con_creditos_suficientes": _redondear((activos["credits_completed"] >= minimo_creditos).mean(), 3),
        "graduados_contra_activos_mann_whitney_p": _redondear(mw.pvalue),
        "graduados": int(len(graduados)),
        "graduados_con_creditos": int(len(con_creditos)),
        "con_creditos_suficientes": int((con_creditos["credits_completed"] >= minimo_creditos).sum()),
        "ingresaron_desde_el_anio_reciente": int((graduados["enrollment_year"] >= anio_reciente).sum()),
        "anio_reciente": anio_reciente,
        "creditos_medios_graduados": _redondear(con_creditos["credits_completed"].mean(), 1),
        "creditos_medios_activos": _redondear(activos["credits_completed"].mean(), 1),
    }


def perfil_poblacion(gold: pd.DataFrame, cfg: dict) -> dict:
    prom = gold["historical_gpa"].dropna()
    return {
        "estudiantes": int(len(gold)),
        "con_historial": int(gold["tiene_historial"].sum()),
        "promedio": {
            "n": int(len(prom)),
            "media": _redondear(prom.mean(), 2),
            "mediana": _redondear(prom.median(), 2),
            "desviacion": _redondear(prom.std(), 2),
            "minimo": _redondear(prom.min(), 2),
            "maximo": _redondear(prom.max(), 2),
        },
        "bandas": gold["banda_promedio"].value_counts().to_dict(),
        "estados": gold["student_status"].value_counts(dropna=False).rename(index=str).to_dict(),
        "promedio_por_estado": gold.groupby("student_status")["historical_gpa"].agg(["count", "mean"]).round(2).to_dict("index"),
        "creditos_por_periodo": {
            k: _redondear(v, 1)
            for k, v in gold["creditos_por_periodo"].describe()[["mean", "std", "min", "max"]].items()
        },
    }


def duplicados_historial(cfg: dict) -> dict:
    """Los identificadores repetidos del historial: cuántos traen valores distintos."""
    crudo = extraer_datos(cfg["rutas"]["bronze"] / cfg["archivos"]["bronze_historico"])
    repetidos = crudo[crudo["student_id"].duplicated(keep=False)].copy()
    for col in ("historical_gpa", "credits_completed"):
        repetidos[col] = repetidos[col].map(extraer_numero)
    distintos = sum(
        1
        for _, g in repetidos.groupby("student_id")
        if g["historical_gpa"].nunique(dropna=False) > 1 or g["credits_completed"].nunique(dropna=False) > 1
    )
    return {
        "identificadores_repetidos": int(repetidos["student_id"].nunique()),
        "con_promedio_o_creditos_distintos": int(distintos),
    }


def analizar(base_dir=None) -> dict:
    cfg = cargar_config(base_dir)
    gold = pd.read_csv(
        cfg["rutas"]["gold"] / cfg["archivos"]["gold_estudiantes"], dtype={"student_id": str}
    )
    informe = {
        "poblacion": perfil_poblacion(gold, cfg),
        "efecto_valor_centinela": efecto_valor_centinela(gold, cfg),
        "asociaciones": pruebas_de_asociacion(gold),
        "duplicados_historial": duplicados_historial(cfg),
        "graduados": coherencia_graduados(
            gold, cfg["reglas"]["creditos_graduacion_min"], cfg["reglas"]["anio_ingreso_reciente"]
        ),
    }
    reportes = cfg["rutas"]["reportes"]
    reportes.mkdir(parents=True, exist_ok=True)
    (reportes / "analisis_resultados.json").write_text(
        json.dumps(informe, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return informe


if __name__ == "__main__":
    print(json.dumps(analizar(), indent=2, ensure_ascii=False))
