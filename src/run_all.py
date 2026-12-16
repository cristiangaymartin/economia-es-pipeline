"""
Ejecuta todos los extractores y une los resultados en un único archivo:
data/processed/series.csv  (es el que leerá Power BI y la IA).

Si una fuente falla, las demás siguen adelante (sus datos se guardan igual),
pero al final el programa termina con error para que nos enteremos.
En la fase 3, GitHub Actions marcará la ejecución en rojo en ese caso.
"""

import sys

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


def main() -> int:
    tablas, errores = [], {}
    for nombre, modulo in FUENTES.items():
        print(f"\n===== {nombre.upper()} =====")
        try:
            tabla = modulo.extraer()
            guardar(tabla, CARPETA_RAW / f"{nombre}.csv")
            tablas.append(tabla)
        except Exception as error:  # una fuente caída no debe tumbar a las demás
            errores[nombre] = error
            print(f"  ERROR en {nombre}: {error}")

    if tablas:
        print("\n===== UNIÓN =====")
        todo = pd.concat(tablas, ignore_index=True).sort_values(["serie_id", "fecha"])
        guardar(todo, CARPETA_PROCESSED / "series.csv")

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
