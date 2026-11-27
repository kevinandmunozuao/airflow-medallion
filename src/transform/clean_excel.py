"""Transformacion Bronze a Silver: limpieza y estandarizacion de los datos de estudiantes."""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime

import pandas as pd

GENEROS = {"f": "F", "femenino": "F", "m": "M", "masculino": "M"}
COLUMNAS_BASICO = {"student_id", "first_name", "birth_date", "program"}
COLUMNAS_HISTORICO = {"student_id", "historical_gpa", "credits_completed"}


def _texto(valor):
    """Quita espacios sobrantes y convierte vacios en nulos."""
    if pd.isna(valor):
        return pd.NA
    limpio = re.sub(r"\s+", " ", str(valor)).strip()
    return limpio if limpio else pd.NA


def _clave(valor) -> str:
    """Clave de comparacion: sin tildes, mayusculas y espacios colapsados."""
    sin_tildes = unicodedata.normalize("NFKD", str(valor)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sin_tildes).strip().upper()


def _estandarizar_categoria(serie: pd.Series) -> pd.Series:
    """Unifica variantes de una categoria usando la escritura mas frecuente de cada clave."""
    serie = serie.map(_texto)
    claves = serie.map(lambda v: _clave(v) if pd.notna(v) else pd.NA)
    canonico = {}
    for clave in claves.dropna().unique():
        variantes = serie[claves == clave].value_counts()
        # mayor frecuencia; en empate, la variante con inicial en mayuscula y con tildes
        canonico[clave] = max(
            variantes.index,
            key=lambda v: (variantes[v], v[0].isupper() and not v.isupper(), v != _clave(v).title()),
        )
    return claves.map(lambda c: canonico.get(c, pd.NA) if pd.notna(c) else pd.NA)


def parsear_fecha(valor):
    """Convierte los cinco formatos de fecha presentes en los archivos a Timestamp."""
    valor = _texto(valor)
    if pd.isna(valor):
        return pd.NaT
    patrones = []
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", valor):
        patrones = ["%Y-%m-%d"]
    elif re.fullmatch(r"\d{2}/\d{2}/\d{4}", valor):
        patrones = ["%d/%m/%Y"]
    elif re.fullmatch(r"\d{2}-\d{2}-\d{4}", valor):
        patrones = ["%m-%d-%Y", "%d-%m-%Y"]
    elif re.fullmatch(r"\d{2}-[A-Za-z]{3}-\d{4}", valor):
        patrones = ["%d-%b-%Y"]
    elif re.fullmatch(r"[A-Za-z]+ \d{1,2}, \d{4}", valor):
        patrones = ["%B %d, %Y"]
    for patron in patrones:
        try:
            return pd.Timestamp(datetime.strptime(valor, patron))
        except ValueError:
            continue
    return pd.NaT


def _telefono(valor):
    valor = _texto(valor)
    if pd.isna(valor):
        return pd.NA
    digitos = re.sub(r"\D", "", valor)
    if len(digitos) == 10 and digitos.startswith("3"):
        digitos = "57" + digitos
    if len(digitos) == 12 and digitos.startswith("573"):
        return f"+57 {digitos[2:5]} {digitos[5:8]} {digitos[8:]}"
    return pd.NA


def _correo(valor):
    valor = _texto(valor)
    if pd.isna(valor):
        return pd.NA
    valor = valor.lower()
    return valor if re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", valor) else pd.NA


def extraer_numero(valor, entero=False):
    """Extrae el numero de textos como '59 creditos'; devuelve nulo si no hay."""
    valor = _texto(valor)
    if pd.isna(valor):
        return pd.NA
    m = re.search(r"-?\d+(?:[.,]\d+)?", valor)
    if not m:
        return pd.NA
    numero = float(m.group().replace(",", "."))
    return int(numero) if entero else numero


def _quitar_duplicados(df: pd.DataFrame, columna_orden: str | None = None) -> pd.DataFrame:
    """Un registro por estudiante: el mas reciente si hay fecha, si no el mas completo."""
    df = df.copy()
    df["_nulos"] = df.isna().sum(axis=1)
    claves = ["_nulos"] if columna_orden is None else [columna_orden, "_nulos"]
    asc = [True] if columna_orden is None else [False, True]
    df = df.sort_values(claves, ascending=asc, na_position="last", kind="stable")
    df = df.drop_duplicates("student_id", keep="first").drop(columns="_nulos")
    return df.sort_values("student_id").reset_index(drop=True)


def limpiar_estudiantes(df: pd.DataFrame, r: dict) -> pd.DataFrame:
    df = df.copy()
    n_entrada = len(df)
    df["student_id"] = df["student_id"].map(_texto)
    df = df.dropna(subset=["student_id"])
    for col in ["first_name", "last_name"]:
        df[col] = df[col].map(_texto)
        df[col] = df[col].map(
            lambda v: v.title() if pd.notna(v) and (v.isupper() or v.islower()) else v
        )
    df["gender"] = df["gender"].map(_texto).map(
        lambda v: GENEROS.get(str(v).lower(), pd.NA) if pd.notna(v) else pd.NA
    )
    for col in ["program", "campus", "student_status"]:
        df[col] = _estandarizar_categoria(df[col])
    referencia = pd.Timestamp(r["fecha_referencia"])
    nacimiento = df["birth_date"].map(parsear_fecha)
    edad = (referencia - nacimiento).dt.days / 365.25
    df["birth_date"] = nacimiento.where(edad.between(r["edad_min"], r["edad_max"]))
    anio = df["enrollment_year"].map(lambda v: extraer_numero(v, entero=True))
    anio = pd.to_numeric(anio, errors="coerce")
    df["enrollment_year"] = anio.where(anio.between(r["anio_ingreso_min"], r["anio_ingreso_max"]))
    df["enrollment_year"] = df["enrollment_year"].astype("Int64")
    df["institutional_email"] = df["institutional_email"].map(_correo)
    df["phone_number"] = df["phone_number"].map(_telefono)
    df = _quitar_duplicados(df)
    df.attrs["resumen"] = {"filas_entrada": n_entrada, "filas_salida": len(df)}
    return df


def limpiar_historico(df: pd.DataFrame, r: dict) -> pd.DataFrame:
    df = df.copy()
    n_entrada = len(df)
    df["student_id"] = df["student_id"].map(_texto)
    df = df.dropna(subset=["student_id"])
    promedio = pd.to_numeric(df["historical_gpa"].map(extraer_numero), errors="coerce")
    df["historical_gpa"] = promedio.where(promedio.between(r["promedio_min"], r["promedio_max"]))
    creditos = pd.to_numeric(df["credits_completed"].map(lambda v: extraer_numero(v, True)), errors="coerce")
    df["credits_completed"] = creditos.where(creditos.between(r["creditos_min"], r["creditos_max"])).astype("Int64")
    periodos = pd.to_numeric(
        df["academic_periods_completed"].map(lambda v: extraer_numero(v, True)), errors="coerce"
    )
    df["academic_periods_completed"] = periodos.where(
        periodos.between(r["periodos_min"], r["periodos_max"])
    ).astype("Int64")
    df["last_update"] = df["last_update"].map(parsear_fecha)
    df = _quitar_duplicados(df, columna_orden="last_update")
    df.attrs["resumen"] = {"filas_entrada": n_entrada, "filas_salida": len(df)}
    return df


def limpieza_data(df: pd.DataFrame, reglas: dict) -> pd.DataFrame:
    """Elige la limpieza segun las columnas del archivo."""
    columnas = set(df.columns)
    if COLUMNAS_BASICO <= columnas:
        return limpiar_estudiantes(df, reglas)
    if COLUMNAS_HISTORICO <= columnas:
        return limpiar_historico(df, reglas)
    raise ValueError(f"Esquema no reconocido: {sorted(columnas)}")
