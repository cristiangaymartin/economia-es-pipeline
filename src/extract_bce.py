"""
Extractor del BCE (Banco Central Europeo) — Fase 1 del pipeline.

Qué hace, paso a paso:
  1. Recorre un pequeño catálogo de series (SERIES_BCE).
  2. Pide cada serie a la API oficial del BCE (estándar SDMX) en formato CSV.
  3. La transforma a un formato común "largo" (una fila = una fecha de una serie).
  4. Valida los datos (no vacíos, sin fechas duplicadas ni futuras, valores en un rango razonable).
  5. Guarda todo en data/raw/bce.csv.

Fuente: https://data.ecb.europa.eu/help/api/overview
"""

from datetime import datetime, timezone
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

# --- Configuración -----------------------------------------------------------

URL_BASE = "https://data-api.ecb.europa.eu/service/data"
FECHA_INICIO = "2015-01-01"  # 10+ años de historia: suficiente para ver tendencias

# Ruta del CSV de salida, relativa a la raíz del repositorio
# (parents[1] = la carpeta que contiene a src/)
RUTA_SALIDA = Path(__file__).resolve().parents[1] / "data" / "raw" / "bce.csv"

# Catálogo de series.
#   clave  -> "dataset/clave_de_la_serie" tal como la publica el BCE
#   rango  -> valores mínimo y máximo razonables; si un dato cae fuera,
#             es más probable un error que un dato real, así que paramos.
SERIES_BCE = {
    "bce_tipo_deposito": {
        "clave": "FM/B.U2.EUR.4F.KR.DFR.LEV",
        "descripcion": "Tipo de interés de la facilidad de depósito del BCE",
        "unidad": "% anual",
        "rango": (-1.0, 10.0),
    },
    "eur_usd": {
        "clave": "EXR/D.USD.EUR.SP00.A",
        "descripcion": "Tipo de cambio de referencia del BCE: dólares por euro",
        "unidad": "USD por EUR",
        "rango": (0.5, 2.0),
    },
    "ipca_zona_euro": {
        "clave": "HICP/M.U2.N.000000.4D0.ANR",
        "descripcion": "Inflación de la zona euro (IPCA general, tasa interanual)",
        "unidad": "% interanual",
        "rango": (-5.0, 20.0),
    },
}


# --- Funciones ---------------------------------------------------------------

def descargar_serie(clave: str) -> pd.DataFrame:
    """Pide una serie a la API del BCE y devuelve la tabla tal cual llega."""
    url = f"{URL_BASE}/{clave}"
    parametros = {"format": "csvdata", "startPeriod": FECHA_INICIO}
    respuesta = requests.get(url, params=parametros, timeout=60)
    respuesta.raise_for_status()  # si el BCE responde con error (404, 500...), paramos aquí
    if not respuesta.text.strip():
        raise ValueError(f"El BCE devolvió una respuesta vacía para {clave}")
    return pd.read_csv(StringIO(respuesta.text))


def normalizar(bruto: pd.DataFrame, serie_id: str, info: dict) -> pd.DataFrame:
    """Convierte la tabla del BCE a nuestro formato común."""
    tabla = pd.DataFrame({
        "fecha": pd.to_datetime(bruto["TIME_PERIOD"]),  # "2026-11" -> 2026-11-01
        "serie_id": serie_id,
        "valor": pd.to_numeric(bruto["OBS_VALUE"], errors="coerce"),
        "unidad": info["unidad"],
        "descripcion": info["descripcion"],
        "fuente": "BCE",
        "clave_origen": info["clave"],
        "fecha_descarga": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    })

    # No borramos datos en silencio: si falta algún valor, lo avisamos.
    nulos = tabla["valor"].isna().sum()
    if nulos:
        print(f"  Aviso: {nulos} observaciones sin valor en {serie_id}; se descartan.")
        tabla = tabla.dropna(subset=["valor"])
    return tabla


def validar(tabla: pd.DataFrame, serie_id: str, rango: tuple) -> None:
    """Comprueba que los datos tienen sentido. Si algo falla, detiene el programa."""
    problemas = []
    if tabla.empty:
        problemas.append("no hay datos")
    else:
        minimo, maximo = rango
        fuera = tabla[(tabla["valor"] < minimo) | (tabla["valor"] > maximo)]
        if not fuera.empty:
            problemas.append(f"{len(fuera)} valores fuera del rango {rango}")
        if tabla["fecha"].duplicated().any():
            problemas.append("hay fechas duplicadas")
        if tabla["fecha"].max() > pd.Timestamp.now():
            problemas.append("hay fechas en el futuro")
    if problemas:
        raise ValueError(f"{serie_id}: " + "; ".join(problemas))


def main() -> None:
    tablas = []
    for serie_id, info in SERIES_BCE.items():
        print(f"Descargando {serie_id} ({info['clave']})...")
        bruto = descargar_serie(info["clave"])
        limpio = normalizar(bruto, serie_id, info)
        validar(limpio, serie_id, info["rango"])
        ultimo = limpio.sort_values("fecha").iloc[-1]
        print(
            f"  OK: {len(limpio)} observaciones. Último dato: "
            f"{ultimo['fecha']:%Y-%m-%d} = {ultimo['valor']} {info['unidad']}"
        )
        tablas.append(limpio)

    resultado = (
        pd.concat(tablas, ignore_index=True)
        .sort_values(["serie_id", "fecha"])
        .reset_index(drop=True)
    )
    RUTA_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    resultado.to_csv(RUTA_SALIDA, index=False, date_format="%Y-%m-%d")
    print(f"\nGuardado en {RUTA_SALIDA} ({len(resultado)} filas)")


if __name__ == "__main__":
    main()
