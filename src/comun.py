"""
Funciones comunes a todos los extractores.

Idea clave: cada fuente (BCE, INE, Banco de España, Eurostat) devuelve los datos
en un formato distinto. Cada extractor solo se ocupa de "traducir" su fuente;
todo lo demás (formato final, validación, guardado) se hace aquí, igual para todos.
Así, si mañana cambiamos una regla de validación, se cambia en un solo sitio.
"""

from pathlib import Path

import pandas as pd

# Raíz del repositorio (la carpeta que contiene a src/)
RAIZ = Path(__file__).resolve().parents[1]
CARPETA_RAW = RAIZ / "data" / "raw"
CARPETA_PROCESSED = RAIZ / "data" / "processed"

FECHA_INICIO = "2015-01-01"

# Avisos de "frescura": series que han dejado de actualizarse.
# No paran el programa (los datos se guardan), pero run_all.py los muestra
# al final y termina con error para que nos enteremos.
AVISOS = []

# Columnas del formato común, en este orden.
# La fecha de descarga NO va aquí: si fuera en cada fila, el CSV cambiaría
# entero cada día aunque los datos fueran iguales. Va en data/processed/metadata.json.
COLUMNAS = [
    "fecha", "serie_id", "valor", "unidad", "descripcion",
    "fuente", "clave_origen",
]


def construir_tabla(fechas, valores, serie_id: str, info: dict, fuente: str) -> pd.DataFrame:
    """Recibe fechas y valores ya extraídos de la fuente y devuelve la tabla en formato común."""
    tabla = pd.DataFrame({
        "fecha": pd.to_datetime(pd.Series(fechas)),
        "valor": pd.to_numeric(pd.Series(valores), errors="coerce"),
    })
    tabla["serie_id"] = serie_id
    tabla["unidad"] = info["unidad"]
    tabla["descripcion"] = info["descripcion"]
    tabla["fuente"] = fuente
    tabla["clave_origen"] = info["clave"]

    # No borramos datos en silencio: si falta algún valor, lo avisamos.
    nulos = tabla["valor"].isna().sum()
    if nulos:
        print(f"  Aviso: {nulos} periodos sin valor en {serie_id}; se descartan.")
        tabla = tabla.dropna(subset=["valor"])

    tabla = tabla[tabla["fecha"] >= FECHA_INICIO]
    return tabla[COLUMNAS].sort_values("fecha").reset_index(drop=True)


def validar(tabla: pd.DataFrame, serie_id: str, rango: tuple, dias_futuro: int = 0) -> None:
    """
    Comprueba que los datos tienen sentido. Si algo falla, lanza un error.
    `dias_futuro`: cuántos días por delante de hoy se admiten. Normalmente 0,
    pero algunas series publican cambios ya decididos que entran en vigor más
    adelante (por ejemplo, un tipo del BCE que se aplica la semana siguiente).
    """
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
        limite = pd.Timestamp.now() + pd.Timedelta(days=dias_futuro)
        if tabla["fecha"].max() > limite:
            problemas.append(f"hay fechas en el futuro (más allá de {dias_futuro} días)")
    if problemas:
        raise ValueError(f"{serie_id}: " + "; ".join(problemas))


def comprobar_frescura(tabla: pd.DataFrame, serie_id: str, max_dias) -> None:
    """
    Detecta series "muertas": las que la fuente ha dejado de actualizar
    (por ejemplo, por un cambio de base o de código). Sin esta comprobación,
    el pipeline seguiría funcionando con datos viejos sin avisar.
    """
    if max_dias is None:  # series que solo cambian a veces (p. ej. tipos del BCE)
        return
    dias = (pd.Timestamp.now() - tabla["fecha"].max()).days
    if dias > max_dias:
        aviso = (f"{serie_id}: el último dato tiene {dias} días "
                 f"(máximo esperado: {max_dias}). ¿Ha cambiado el código de la serie?")
        print(f"  AVISO DE FRESCURA: {aviso}")
        AVISOS.append(aviso)


def resumen(tabla: pd.DataFrame, serie_id: str) -> None:
    """Imprime una línea de control con el último dato, para compararlo con la web oficial."""
    ultimo = tabla.iloc[-1]
    print(
        f"  OK {serie_id}: {len(tabla)} observaciones. Último dato: "
        f"{ultimo['fecha']:%Y-%m-%d} = {ultimo['valor']} {ultimo['unidad']}"
    )


def procesar_catalogo(catalogo: dict, descargar, fuente: str) -> pd.DataFrame:
    """
    Recorre el catálogo de una fuente. Para cada serie:
    descarga -> formato común -> validación -> resumen.
    `descargar` es la función propia de cada fuente: recibe la info de la serie
    y devuelve dos listas (fechas, valores).
    """
    tablas = []
    for serie_id, info in catalogo.items():
        print(f"Descargando {serie_id} ({fuente}: {info['clave']})...")
        fechas, valores = descargar(info)
        tabla = construir_tabla(fechas, valores, serie_id, info, fuente)
        validar(tabla, serie_id, info["rango"], info.get("dias_futuro", 0))
        comprobar_frescura(tabla, serie_id, info.get("max_dias"))
        resumen(tabla, serie_id)
        tablas.append(tabla)
    return pd.concat(tablas, ignore_index=True)


def guardar(tabla: pd.DataFrame, ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(ruta, index=False, date_format="%Y-%m-%d")
    print(f"Guardado en {ruta} ({len(tabla)} filas)")
