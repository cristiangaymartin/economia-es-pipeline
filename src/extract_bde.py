"""
Extractor del Banco de España.
API oficial: https://www.bde.es/webbe/es/estadisticas/recursos/api-estadisticas-bde.html

Petición "listaSeries": devuelve, por cada serie, una lista de "fechas" y otra de "valores".
Los códigos de serie se buscan en la aplicación BIEST del Banco de España.
"""

import pandas as pd
import requests

from comun import CARPETA_RAW, guardar, procesar_catalogo

URL = "https://app.bde.es/bierest/resources/srdatosapp/listaSeries"

SERIES_BDE = {
    "euribor_12m": {
        "clave": "D_1NBAF472",
        "descripcion": "Euríbor a un año (media mensual)",
        "unidad": "% anual",
        "rango": (-1.0, 10.0),
        "max_dias": 100,
    },
    "deuda_pib_es": {
        "clave": "DTNPDE2010_P0000P_PS_APU",
        "descripcion": "Deuda de las Administraciones Públicas según el PDE (% del PIB)",
        "unidad": "% del PIB",
        "rango": (0.0, 200.0),
        "max_dias": 300,
    },
    "deficit_pib_es": {
        "clave": "DTNSEC2010_S0000P_APU_SUMAMOVIL",
        "descripcion": "Déficit de las AAPP, acumulado 4 trimestres (% del PIB)",
        "unidad": "% del PIB",
        "rango": (-20.0, 20.0),
        "max_dias": 300,
    },
}


def descargar(info: dict):
    """Devuelve (fechas, valores) de una serie del Banco de España."""
    parametros = {"idioma": "es", "series": info["clave"], "rango": "MAX"}
    respuesta = requests.get(URL, params=parametros, timeout=60)
    respuesta.raise_for_status()
    series = respuesta.json()
    if not series:
        raise ValueError(f"El Banco de España no devolvió datos para {info['clave']}")
    serie = series[0]
    # Nos quedamos solo con la parte de la fecha (AAAA-MM-DD) para evitar
    # problemas de zona horaria si viene con hora.
    fechas = [str(f)[:10] for f in serie["fechas"]]
    return fechas, serie["valores"]


def extraer() -> pd.DataFrame:
    return procesar_catalogo(SERIES_BDE, descargar, "Banco de España")


if __name__ == "__main__":
    guardar(extraer(), CARPETA_RAW / "bde.csv")
