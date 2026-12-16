"""
Extractor del INE (Instituto Nacional de Estadística).
API JSON oficial: https://www.ine.es/dyngs/DAB/index.htm?cid=1099

Formato de petición: https://servicios.ine.es/wstempus/js/{idioma}/DATOS_SERIE/{codigo}
La respuesta trae una lista "Data" con, para cada periodo, el año ("Anyo"),
el periodo ("FK_Periodo": el número de mes en series mensuales) y el "Valor".
"""

import pandas as pd
import requests

from comun import CARPETA_RAW, guardar, procesar_catalogo

URL_BASE = "https://servicios.ine.es/wstempus/js/ES/DATOS_SERIE"

SERIES_INE = {
    "ipc_es": {
        # Serie enlazada "desde enero de 1961" (tabla 76134): sobrevive a los
        # cambios de base. La anterior (IPC251856, base 2021) se cortó en dic-2025.
        "clave": "IPC290750",  # "Nacional. Índice general. Variación anual."
        "descripcion": "Inflación en España (IPC general, tasa interanual)",
        "unidad": "% interanual",
        "rango": (-5.0, 25.0),
        "max_dias": 100,
        "frecuencia": "M",
    },
}


def descargar(info: dict):
    """Devuelve (fechas, valores) de una serie del INE."""
    url = f"{URL_BASE}/{info['clave']}"
    # date=AAAAMMDD: -> datos desde esa fecha en adelante
    respuesta = requests.get(url, params={"date": "20150101:"}, timeout=60)
    respuesta.raise_for_status()
    datos = respuesta.json().get("Data", [])
    if not datos:
        raise ValueError(f"El INE no devolvió datos para {info['clave']}")
    if info["frecuencia"] != "M":
        raise NotImplementedError("Por ahora solo series mensuales del INE")

    # Construimos la fecha a partir de año y mes (más fiable que el campo "Fecha",
    # que viene en milisegundos y con desfase horario).
    fechas = [pd.Timestamp(year=d["Anyo"], month=d["FK_Periodo"], day=1) for d in datos]
    valores = [d.get("Valor") for d in datos]
    return fechas, valores


def extraer() -> pd.DataFrame:
    return procesar_catalogo(SERIES_INE, descargar, "INE")


if __name__ == "__main__":
    guardar(extraer(), CARPETA_RAW / "ine.csv")
