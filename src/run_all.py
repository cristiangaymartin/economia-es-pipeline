"""
Ejecuta todos los extractores y une los resultados.

Salidas:
  data/raw/<fuente>.csv          -> datos de cada fuente por separado
  data/processed/series.csv      -> todas las series juntas (lo que leen Power BI y la IA)
  data/processed/metadata.json   -> cuándo se ejecutó, último dato de cada serie y avisos

Si una fuente falla, las demás siguen adelante (sus datos se guardan igual),
pero al final el programa termina con error para que nos enteremos.
En GitHub Actions eso marca la ejecución en rojo.
"""

import json
import sys
from datetime import datetime, timezone

import pandas as pd

import extract_bce
import extract_bde
import extract_bis
import extract_eurostat
import extract_fred
import extract_ine
from comun import AVISOS, CARPETA_PROCESSED, CARPETA_RAW, guardar

FUENTES = {
    "bce": extract_bce,
    "ine": extract_ine,
    "bde": extract_bde,
    "eurostat": extract_eurostat,
    "bis": extract_bis,
    "fred": extract_fred,
}


def guardar_metadatos(todo: pd.DataFrame, errores: dict) -> None:
    """Resumen de la ejecución: útil para Power BI, para la IA y para depurar."""
    resumen_series = {}
    for serie_id, grupo in todo.groupby("serie_id"):
        ultimo = grupo.sort_values("fecha").iloc[-1]
        resumen_series[serie_id] = {
            "fuente": ultimo["fuente"],
            "descripcion": ultimo["descripcion"],
            "unidad": ultimo["unidad"],
            "observaciones": int(len(grupo)),
            "ultima_fecha": ultimo["fecha"].strftime("%Y-%m-%d"),
            "ultimo_valor": float(ultimo["valor"]),
        }
    metadatos = {
        "ultima_ejecucion_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        # Si una fuente aparece aquí, sus datos son los de la última ejecución buena.
        "fuentes_con_error": {nombre: str(error) for nombre, error in errores.items()},
        "avisos_frescura": AVISOS,
        "series": resumen_series,
    }
    ruta = CARPETA_PROCESSED / "metadata.json"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(metadatos, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Guardado en {ruta}")


def main() -> int:
    tablas, errores = [], {}
    for nombre, modulo in FUENTES.items():
        print(f"\n===== {nombre.upper()} =====")
        ruta_raw = CARPETA_RAW / f"{nombre}.csv"
        try:
            tabla = modulo.extraer()
            guardar(tabla, ruta_raw)
            tablas.append(tabla)
        except Exception as error:  # una fuente caída no debe tumbar a las demás
            errores[nombre] = error
            print(f"  ERROR en {nombre}: {error}")
            # No perdemos lo que ya teníamos: usamos los datos de la última
            # ejecución buena de esta fuente (su CSV no se ha sobrescrito).
            if ruta_raw.exists():
                anterior = pd.read_csv(ruta_raw, parse_dates=["fecha"])
                tablas.append(anterior)
                print(f"  Se mantienen los datos anteriores de {nombre} ({len(anterior)} filas).")

    if tablas:
        print("\n===== UNIÓN =====")
        todo = (
            pd.concat(tablas, ignore_index=True)
            .sort_values(["serie_id", "fecha"], kind="stable")  # orden fijo: el CSV solo cambia si cambian los datos
            .reset_index(drop=True)
        )
        guardar(todo, CARPETA_PROCESSED / "series.csv")
        guardar_metadatos(todo, errores)

    if AVISOS:
        print("\nAVISOS DE FRESCURA (los datos se han guardado, pero revisa estas series):")
        for aviso in AVISOS:
            print(f"  - {aviso}")
    if errores:
        print(f"\nTerminado CON ERRORES en: {', '.join(errores)}")
        return 1
    if AVISOS:
        return 1
    print("\nTerminado sin errores.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
