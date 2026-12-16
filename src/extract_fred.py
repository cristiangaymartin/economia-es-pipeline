"""
Extractor de FRED (Reserva Federal de St. Louis), API versión 1.
Documentación: https://fred.stlouisfed.org/docs/api/fred/series_observations.html

Necesita una clave (API key):
  - En tu PC: en el archivo .env (que Git ignora) como FRED_API_KEY=...
  - En GitHub Actions: en un "Secret" del repositorio con el mismo nombre.

SEGURIDAD: FRED exige la clave dentro de la dirección web. Si una petición falla,
el mensaje de error estándar de 'requests' incluye esa dirección completa... con
la clave. Como el repositorio es público, sus registros de GitHub Actions también
lo son. Por eso aquí NUNCA mostramos la URL: solo el código de error.
"""

import os

import pandas as pd
import requests
from dotenv import load_dotenv

from comun import CARPETA_RAW, FECHA_INICIO, guardar, procesar_catalogo

URL = "https://api.stlouisfed.org/fred/series/observations"

SERIES_FRED = {
    "bono10_us": {
        "clave": "DGS10",
        "descripcion": "Rentabilidad del bono del Tesoro de EE. UU. a 10 años (diaria)",
        "unidad": "% anual",
        "rango": (-1.0, 15.0),
        "max_dias": 10,
    },
    "paro_us": {
        "clave": "UNRATE",
        "descripcion": "Tasa de paro en EE. UU. (mensual, desestacionalizada)",
        "unidad": "% población activa",
        "rango": (0.0, 30.0),
        "max_dias": 100,
    },
    "brent": {
        "clave": "DCOILBRENTEU",
        "descripcion": "Precio del petróleo Brent (diario, fuente original: EIA)",
        "unidad": "USD por barril",
        "rango": (5.0, 300.0),
        "max_dias": 20,  # la EIA publica con una o dos semanas de retraso
    },
}


def obtener_clave() -> str:
    load_dotenv()  # lee el .env si existe; en GitHub Actions la clave ya viene del Secret
    clave = os.getenv("FRED_API_KEY")
    if not clave:
        raise RuntimeError(
            "Falta FRED_API_KEY. En tu PC: añádela al archivo .env. "
            "En GitHub: créala como Secret del repositorio."
        )
    return clave


def descargar(info: dict):
    """Devuelve (fechas, valores) de una serie de FRED."""
    parametros = {
        "series_id": info["clave"],
        "api_key": obtener_clave(),
        "file_type": "json",
        "observation_start": FECHA_INICIO,
    }
    respuesta = requests.get(URL, params=parametros, timeout=60)
    if not respuesta.ok:
        # Mensaje SIN la URL, para no filtrar la clave en los registros.
        raise RuntimeError(f"FRED respondió con el código {respuesta.status_code} para {info['clave']}")
    observaciones = respuesta.json().get("observations", [])
    if not observaciones:
        raise ValueError(f"FRED no devolvió datos para {info['clave']}")
    # FRED marca los días sin dato (festivos) con "."; comun.py los avisa y descarta.
    fechas = [o["date"] for o in observaciones]
    valores = [o["value"] for o in observaciones]
    return fechas, valores


def extraer() -> pd.DataFrame:
    return procesar_catalogo(SERIES_FRED, descargar, "FRED")


if __name__ == "__main__":
    guardar(extraer(), CARPETA_RAW / "fred.csv")
