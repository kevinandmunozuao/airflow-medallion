"""Perfilado de calidad: mide los defectos de Bronze y lo que queda en Silver."""
from __future__ import annotations

import re

import pandas as pd

from src.transform.clean_excel import extraer_numero, parsear_fecha

FORMATOS_FECHA = {
    "AAAA-MM-DD": r"\d{4}-\d{2}-\d{2}",
    "DD/MM/AAAA": r"\d{2}/\d{2}/\d{4}",
    "MM-DD-AAAA": r"\d{2}-\d{2}-\d{4}",
    "DD-Mes-AAAA": r"\d{2}-[A-Za-z]{3}-\d{4}",
    "Mes DD, AAAA": r"[A-Za-z]+ \d{1,2}, \d{4}",
}


def _formato_fecha(valor) -> str:
    if pd.isna(valor):
        return "nulo"
    texto = str(valor).strip()
    for nombre, patron in FORMATOS_FECHA.items():
        if re.fullmatch(patron, texto):
            return nombre
    return "otro"


def _variantes(serie: pd.Series) -> int:
    return int(serie.dropna().astype(str).nunique())


def _con_espacios_o_caso(serie: pd.Series) -> int:
    s = serie.dropna().astype(str)
    return int(((s != s.str.strip()) | (s.str.strip().str.isupper())).sum())


def perfilar_basico(bronze: pd.DataFrame, silver: pd.DataFrame, reglas: dict) -> dict:
    return {
        "filas_bronze": int(len(bronze)),
        "filas_silver": int(len(silver)),
        "ids_repetidos_bronze": int(bronze["student_id"].duplicated().sum()),
        "formatos_fecha_nacimiento": bronze["birth_date"].map(_formato_fecha).value_counts().to_dict(),
        "fechas_nacimiento_nulas_bronze": int(bronze["birth_date"].isna().sum()),
        "fechas_nacimiento_no_interpretables": int(
            bronze["birth_date"].dropna().map(parsear_fecha).isna().sum()
        ),
        "fechas_nacimiento_nulas_silver": int(silver["birth_date"].isna().sum()),
        "variantes_distintas": {
            col: {"bronze": _variantes(bronze[col]), "silver": _variantes(silver[col])}
            for col in ["gender", "program", "campus", "student_status"]
        },
        "valores_con_espacios_o_mayusculas": {
            col: _con_espacios_o_caso(bronze[col]) for col in ["program", "campus", "student_status"]
        },
        "anios_fuera_de_rango_enviados_a_nulo": int(
            silver["enrollment_year"].isna().sum() - bronze["enrollment_year"].isna().sum()
        ),
        "telefonos_sin_formato_estandar_bronze": int(
            (~bronze["phone_number"].dropna().str.fullmatch(r"\+57 3\d{2} \d{3} \d{4}")).sum()
        ),
        "correos_con_mayusculas_bronze": int(
            bronze["institutional_email"].dropna().str.contains(r"[A-Z]").sum()
        ),
    }


def perfilar_historico(bronze: pd.DataFrame, silver: pd.DataFrame, reglas: dict) -> dict:
    gpa = pd.to_numeric(bronze["historical_gpa"].map(extraer_numero), errors="coerce")
    creditos = pd.to_numeric(bronze["credits_completed"].map(extraer_numero), errors="coerce")
    periodos = pd.to_numeric(bronze["academic_periods_completed"].map(extraer_numero), errors="coerce")
    texto_creditos = bronze["credits_completed"].dropna().str.contains(r"[A-Za-z]")
    coma_decimal = bronze["historical_gpa"].dropna().str.contains(",")
    return {
        "filas_bronze": int(len(bronze)),
        "filas_silver": int(len(silver)),
        "ids_repetidos_bronze": int(bronze["student_id"].duplicated().sum()),
        "formatos_fecha_actualizacion": bronze["last_update"].map(_formato_fecha).value_counts().to_dict(),
        "fechas_actualizacion_no_interpretables": int(
            bronze["last_update"].dropna().map(parsear_fecha).isna().sum()
        ),
        "promedios_con_coma_decimal_bronze": int(coma_decimal.sum()),
        "promedios_fuera_de_rango_bronze": int(
            (~gpa.dropna().between(reglas["promedio_min"], reglas["promedio_max"])).sum()
        ),
        "creditos_con_texto_bronze": int(texto_creditos.sum()),
        "creditos_negativos_bronze": int((creditos < reglas["creditos_min"]).sum()),
        "creditos_sobre_el_maximo_bronze": int((creditos > reglas["creditos_max"]).sum()),
        "periodos_fuera_de_rango_bronze": int(
            (~periodos.dropna().between(reglas["periodos_min"], reglas["periodos_max"])).sum()
        ),
        "promedios_nulos": {
            "bronze": int(bronze["historical_gpa"].isna().sum()),
            "silver": int(silver["historical_gpa"].isna().sum()),
        },
    }
