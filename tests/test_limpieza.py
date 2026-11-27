import pandas as pd
import pytest

from src.config import cargar_config
from src.transform.clean_excel import limpieza_data, parsear_fecha

REGLAS = cargar_config()["reglas"]


@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("2000-09-30", "2000-09-30"),
        ("27/07/1998", "1998-07-27"),
        ("09-18-1999", "1999-09-18"),
        ("24-Oct-1997", "1997-10-24"),
        ("October 12, 1998", "1998-10-12"),
        (" 2003-01-05 ", "2003-01-05"),
    ],
)
def test_parsear_fecha_formatos(texto, esperado):
    assert parsear_fecha(texto) == pd.Timestamp(esperado)


@pytest.mark.parametrize("texto", ["31/02/2002", "fecha_desconocida", "", None])
def test_parsear_fecha_invalida_devuelve_nulo(texto):
    assert pd.isna(parsear_fecha(texto))


def _basico(**cambios):
    fila = {
        "student_id": "1", "first_name": "ana", "last_name": "ROJAS", "gender": "femenino",
        "birth_date": "2000-09-30", "program": " psicologia ", "campus": "CAMPUS SUR",
        "enrollment_year": "2020.0", "student_status": "ACTIVO",
        "institutional_email": "ANA.1@UNI.EDU", "phone_number": "573285321520",
    }
    fila.update(cambios)
    return pd.DataFrame([fila, {**fila, "student_id": "2", "program": "Psicología", "campus": "Campus Sur",
                                "student_status": "Activo"}])


def test_estandariza_categorias_y_texto():
    limpio = limpieza_data(_basico(), REGLAS)
    assert set(limpio["gender"]) == {"F"}
    assert set(limpio["program"]) == {"Psicología"}
    assert set(limpio["campus"]) == {"Campus Sur"}
    assert set(limpio["student_status"]) == {"Activo"}
    assert limpio.loc[0, "first_name"] == "Ana" and limpio.loc[0, "last_name"] == "Rojas"


def test_normaliza_correo_y_telefono():
    limpio = limpieza_data(_basico(), REGLAS)
    assert limpio.loc[0, "institutional_email"] == "ana.1@uni.edu"
    assert limpio.loc[0, "phone_number"] == "+57 328 532 1520"


@pytest.mark.parametrize("anio", ["1995.0", "2035.0"])
def test_anio_de_ingreso_fuera_de_rango_es_nulo(anio):
    limpio = limpieza_data(_basico(enrollment_year=anio), REGLAS)
    assert limpio["enrollment_year"].isna().all()


def test_duplicados_por_student_id():
    df = _basico()
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    assert limpieza_data(df, REGLAS)["student_id"].is_unique


def test_historico_limpia_valores_invalidos():
    df = pd.DataFrame(
        {
            "student_id": ["1", "2", "3", "3"],
            "historical_gpa": ["3.80", "-1.00", "7.2", "3.10"],
            "credits_completed": ["59 créditos", "-20", "10", "10"],
            "academic_periods_completed": ["4", "2", "1", "1"],
            "last_update": ["2026-08-31", "28/02/2026", "06-30-2026", "2026-08-31"],
        }
    )
    limpio = limpieza_data(df, REGLAS).set_index("student_id")
    assert limpio.loc["1", "credits_completed"] == 59
    assert pd.isna(limpio.loc["2", "historical_gpa"]) and pd.isna(limpio.loc["2", "credits_completed"])
    assert limpio.loc["3", "historical_gpa"] == pytest.approx(3.10)
    assert limpio.index.is_unique


def test_esquema_desconocido_lanza_error():
    with pytest.raises(ValueError):
        limpieza_data(pd.DataFrame({"a": [1]}), REGLAS)


def test_historico_descarta_centinelas_y_periodos_incoherentes():
    df = pd.DataFrame(
        {
            "student_id": ["1", "2", "3"],
            "historical_gpa": ["3.5", "3.5", "3.5"],
            "credits_completed": ["999", "90", "60"],
            "academic_periods_completed": ["6", "0", "4 periodos"],
            "last_update": ["2026-08-31"] * 3,
        }
    )
    limpio = limpieza_data(df, REGLAS).set_index("student_id")
    assert pd.isna(limpio.loc["1", "credits_completed"])
    assert pd.isna(limpio.loc["2", "academic_periods_completed"])
    assert limpio.loc["3", "academic_periods_completed"] == 4


def test_promedio_con_coma_decimal():
    df = pd.DataFrame(
        {
            "student_id": ["1"],
            "historical_gpa": ["3,45"],
            "credits_completed": ["10"],
            "academic_periods_completed": ["1"],
            "last_update": ["2026-08-31"],
        }
    )
    assert limpieza_data(df, REGLAS).loc[0, "historical_gpa"] == pytest.approx(3.45)
