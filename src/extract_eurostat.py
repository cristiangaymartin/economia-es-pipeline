"""
Extractor de Eurostat.
API oficial (formato JSON-stat): https://ec.europa.eu/eurostat/web/user-guides/data-browser/api-data-access/api-getting-started/api

Cómo funciona JSON-stat, en sencillo: Eurostat devuelve una "tabla de varias
dimensiones" (país, sexo, edad, tiempo...). Si filtramos todas las dimensiones
a un solo valor salvo el tiempo, nos queda una lista simple: un valor por periodo.
"""

import pandas as pd
import requests

from comun import CARPETA_RAW, guardar, procesar_catalogo

URL_BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"

SERIES_EUROSTAT = {
    "paro_es": {
        "clave": "une_rt_m",
        "filtros": {"geo": "ES", "sex": "T", "age": "TOTAL", "unit": "PC_ACT", "s_adj": "SA"},
        "descripcion": "Tasa de paro en España (mensual, desestacionalizada)",
        "unidad": "% población activa",
        "rango": (0.0, 40.0),
        "max_dias": 120,
    },
    "vivienda_precio_es": {
        "clave": "prc_hpi_q",
        "filtros": {"geo": "ES", "purchase": "TOTAL", "unit": "RCH_A"},
        "descripcion": "Precio de la vivienda en España (índice armonizado HPI, tasa anual)",
        "unidad": "% interanual",
        "rango": (-30.0, 40.0),
        "max_dias": 330,
    },
}


def periodo_a_fecha(etiqueta: str) -> pd.Timestamp:
    """'2026-06' -> 2026-06-01 ; '2026-Q2' -> 2026-04-01 (primer día del trimestre)."""
    if "Q" in etiqueta:
        return pd.Period(etiqueta.replace("-", ""), freq="Q").start_time
    return pd.Timestamp(etiqueta)


def descargar(info: dict):
    """Devuelve (fechas, valores) de una serie de Eurostat."""
    url = f"{URL_BASE}/{info['clave']}"
    parametros = {**info["filtros"], "sinceTimePeriod": "2015", "lang": "EN"}
    respuesta = requests.get(url, params=parametros, timeout=60)
    respuesta.raise_for_status()
    datos = respuesta.json()

    # Seguridad: todas las dimensiones salvo el tiempo deben quedar en un solo valor.
    tamanos = dict(zip(datos["id"], datos["size"]))
    sobrantes = {dim: n for dim, n in tamanos.items() if dim != "time" and n != 1}
    if sobrantes:
        raise ValueError(f"Filtros incompletos en {info['clave']}: {sobrantes}")

    # "index" asigna a cada periodo su posición; "value" guarda los valores por posición.
    # Los periodos sin dato simplemente no aparecen en "value".
    posiciones = datos["dimension"]["time"]["category"]["index"]
    valores_por_posicion = datos.get("value", {})
    fechas, valores = [], []
    for etiqueta, pos in sorted(posiciones.items(), key=lambda par: par[1]):
        fechas.append(periodo_a_fecha(etiqueta))
        valores.append(valores_por_posicion.get(str(pos)))
    return fechas, valores


def extraer() -> pd.DataFrame:
    return procesar_catalogo(SERIES_EUROSTAT, descargar, "Eurostat")


if __name__ == "__main__":
    guardar(extraer(), CARPETA_RAW / "eurostat.csv")
