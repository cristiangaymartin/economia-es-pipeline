"""
Extractor del BCE (Banco Central Europeo).
API SDMX oficial: https://data.ecb.europa.eu/help/api/overview
"""

from io import StringIO

import pandas as pd
import requests

from comun import CARPETA_RAW, FECHA_INICIO, guardar, procesar_catalogo

URL_BASE = "https://data-api.ecb.europa.eu/service/data"

SERIES_BCE = {
    "bce_tipo_deposito": {
        "clave": "FM/B.U2.EUR.4F.KR.DFR.LEV",
        "descripcion": "Tipo de interés de la facilidad de depósito del BCE (fila solo cuando cambia)",
        "unidad": "% anual",
        "rango": (-1.0, 10.0),
        "max_dias": None,  # solo tiene fila cuando el BCE cambia el tipo
        # El BCE publica el nuevo tipo el día de la decisión, con la fecha en que
        # ENTRA EN VIGOR (unos días después). Esa fecha futura es correcta.
        "dias_futuro": 45,
    },
    "eur_usd": {
        "clave": "EXR/D.USD.EUR.SP00.A",
        "descripcion": "Tipo de cambio de referencia del BCE: dólares por euro",
        "unidad": "USD por EUR",
        "rango": (0.5, 2.0),
        "max_dias": 10,
    },
    "eur_gbp": {
        "clave": "EXR/D.GBP.EUR.SP00.A",
        "descripcion": "Tipo de cambio de referencia del BCE: libras por euro",
        "unidad": "GBP por EUR",
        "rango": (0.5, 1.5),
        "max_dias": 10,
    },
    "eur_cny": {
        "clave": "EXR/D.CNY.EUR.SP00.A",
        "descripcion": "Tipo de cambio de referencia del BCE: yuanes por euro",
        "unidad": "CNY por EUR",
        "rango": (4.0, 12.0),
        "max_dias": 10,
    },
    "eur_jpy": {
        "clave": "EXR/D.JPY.EUR.SP00.A",
        "descripcion": "Tipo de cambio de referencia del BCE: yenes por euro",
        "unidad": "JPY por EUR",
        "rango": (80.0, 300.0),
        "max_dias": 10,
    },
    "ipca_zona_euro": {
        "clave": "HICP/M.U2.N.000000.4D0.ANR",
        "descripcion": "Inflación de la zona euro (IPCA general, tasa interanual)",
        "unidad": "% interanual",
        "rango": (-5.0, 20.0),
        "max_dias": 100,
    },
    # Rentabilidad del bono a 10 años "a efectos de convergencia" (media mensual).
    # La diferencia entre España y Alemania es la prima de riesgo.
    "bono10_es": {
        "clave": "IRS/M.ES.L.L40.CI.0000.EUR.N.Z",
        "descripcion": "Rentabilidad del bono español a 10 años (media mensual)",
        "unidad": "% anual",
        "rango": (-1.0, 15.0),
        "max_dias": 100,
    },
    "bono10_de": {
        "clave": "IRS/M.DE.L.L40.CI.0000.EUR.N.Z",
        "descripcion": "Rentabilidad del bono alemán a 10 años (media mensual)",
        "unidad": "% anual",
        "rango": (-2.0, 15.0),
        "max_dias": 100,
    },
}


def descargar(info: dict):
    """Devuelve (fechas, valores) de una serie del BCE."""
    url = f"{URL_BASE}/{info['clave']}"
    parametros = {"format": "csvdata", "startPeriod": FECHA_INICIO}
    respuesta = requests.get(url, params=parametros, timeout=60)
    respuesta.raise_for_status()
    if not respuesta.text.strip():
        raise ValueError(f"El BCE devolvió una respuesta vacía para {info['clave']}")
    tabla = pd.read_csv(StringIO(respuesta.text))
    return tabla["TIME_PERIOD"].tolist(), tabla["OBS_VALUE"].tolist()


def extraer() -> pd.DataFrame:
    return procesar_catalogo(SERIES_BCE, descargar, "BCE")


if __name__ == "__main__":
    guardar(extraer(), CARPETA_RAW / "bce.csv")
