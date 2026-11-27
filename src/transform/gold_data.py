"""Capa Gold: integra estudiantes e historial academico y calcula indicadores."""
from __future__ import annotations

import pandas as pd


def integrar_datos(
    estudiantes: pd.DataFrame,
    historico: pd.DataFrame,
    fecha_referencia: str,
    promedio_bajo: float,
    promedio_alto: float,
) -> pd.DataFrame:
    """Une ambas tablas por student_id y agrega variables derivadas."""
    est = estudiantes.copy()
    his = historico.copy()
    est["student_id"] = est["student_id"].astype(str)
    his["student_id"] = his["student_id"].astype(str)
    est["birth_date"] = pd.to_datetime(est["birth_date"])
    his["last_update"] = pd.to_datetime(his["last_update"])
    df = est.merge(his, on="student_id", how="left", validate="one_to_one", indicator=True)
    ref = pd.Timestamp(fecha_referencia)
    df["edad"] = ((ref - df["birth_date"]).dt.days / 365.25).round(1)
    df["anios_desde_ingreso"] = ref.year - df["enrollment_year"].astype("float")
    df["tiene_historial"] = df["_merge"] == "both"
    df = df.drop(columns="_merge")
    df["creditos_por_periodo"] = (
        df["credits_completed"].astype("float") / df["academic_periods_completed"].astype("float")
    ).round(2)

    def banda(valor):
        if pd.isna(valor):
            return "Sin dato"
        if valor < promedio_bajo:
            return "Bajo"
        return "Alto" if valor >= promedio_alto else "Medio"

    df["banda_promedio"] = df["historical_gpa"].map(banda)
    return df.sort_values("student_id").reset_index(drop=True)


def resumen_por_programa(gold: pd.DataFrame) -> pd.DataFrame:
    return (
        gold.groupby("program", dropna=False)
        .agg(
            estudiantes=("student_id", "count"),
            promedio_medio=("historical_gpa", "mean"),
            creditos_medios=("credits_completed", "mean"),
            activos=("student_status", lambda s: (s == "Activo").sum()),
        )
        .round(2)
        .reset_index()
        .sort_values("estudiantes", ascending=False)
    )


def resumen_campus_estado(gold: pd.DataFrame) -> pd.DataFrame:
    return (
        gold.groupby(["campus", "student_status"], dropna=False)
        .agg(estudiantes=("student_id", "count"), promedio_medio=("historical_gpa", "mean"))
        .round(2)
        .reset_index()
    )
