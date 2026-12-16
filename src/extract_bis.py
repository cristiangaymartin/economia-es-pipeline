"""
Extractor del BIS (Banco de Pagos Internacionales), el "banco de los bancos centrales".
API SDMX oficial: https://stats.bis.org/api-doc/v1/

Usamos dos conjuntos de datos del BIS, comparables entre países:
  - WS_CBPOL:    tipos de interés oficiales de los bancos centrales (fin de mes).
  - WS_LONG_CPI: inflación (IPC). El código 771 = variación interanual en %.
"""

from io import StringIO

import pandas as pd
import requests

from comun import CARPETA_RAW, guardar, procesar_catalogo

URL_BASE = "https://stats.bis.org/api/v1/data"

PAISES = {
    "us": ("US", "EE. UU."),
    "gb": ("GB", "Reino Unido"),
    "cn": ("CN", "China"),
    "jp": ("JP", "Japón"),
}


def _catalogo() -> dict:
    """Genera el catálogo: tipo oficial e inflación para cada país."""
    catalogo = {}
    for sufijo, (codigo, nombre) in PAISES.items():
        catalogo[f"tipo_oficial_{sufijo}"] = {
            "clave": f"WS_CBPOL/M.{codigo}",
            "descripcion": f"Tipo de interés oficial del banco central ({nombre}), fin de mes",
            "unidad": "% anual",
            "rango": (-1.0, 25.0),
            "max_dias": 100,
        }
        catalogo[f"ipc_{sufijo}"] = {
            "clave": f"WS_LONG_CPI/M.{codigo}.771",
            "descripcion": f"Inflación ({nombre}), IPC tasa interanual",
            "unidad": "% interanual",
            "rango": (-10.0, 30.0),
            "max_dias": 130,  # el BIS recopila los IPC nacionales con cierto retraso
        }
    return catalogo


SERIES_BIS = _catalogo()


def descargar(info: dict):
    """Devuelve (fechas, valores) de una serie del BIS."""
    url = f"{URL_BASE}/{info['clave']}/all"
    parametros = {"startPeriod": "2015-01", "format": "csv"}
    respuesta = requests.get(url, params=parametros, timeout=60)
    respuesta.raise_for_status()
    tabla = pd.read_csv(StringIO(respuesta.text))
    if tabla.empty:
        raise ValueError(f"El BIS no devolvió datos para {info['clave']}")
    # Los meses sin dato vienen como "NaN": comun.py los avisa y los descarta.
    return tabla["TIME_PERIOD"].tolist(), tabla["OBS_VALUE"].tolist()


def extraer() -> pd.DataFrame:
    return procesar_catalogo(SERIES_BIS, descargar, "BIS")


if __name__ == "__main__":
    guardar(extraer(), CARPETA_RAW / "bis.csv")
