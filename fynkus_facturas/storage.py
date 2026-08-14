"""Backend de almacenamiento de las facturas descargadas y del estado persistente.

Se elige automáticamente, igual que la autenticación de Gmail:

- Si hay `BLOB_READ_WRITE_TOKEN` configurado, se usa **Vercel Blob** (para
  producción/Vercel, cuyo sistema de archivos es efímero y de solo lectura
  salvo `/tmp`).
- Si no, se usa el **disco local** (para desarrollo, escribiendo en
  `~/Desktop/FACTURAS_SUBIR_FYNKUS` como hasta ahora).

Este módulo es el único punto de la aplicación que decide DÓNDE se guardan
los archivos; el resto del código solo llama a `guardar_factura`,
`cargar_estado` y `guardar_estado` sin saber cuál de los dos backends está
activo.
"""
from __future__ import annotations

import json
import logging

from .config import SETTINGS
from .file_naming import ruta_disponible

logger = logging.getLogger(__name__)

# Pathname fijo del archivo de estado dentro del Blob store.
_PATHNAME_ESTADO = "estado/state.json"
_ESTADO_VACIO = {"hashes_procesados": []}


def guardar_factura(nombre_archivo: str, contenido: bytes) -> str:
    """Guarda una factura ya generada y devuelve dónde ha quedado (ruta local o URL)."""
    if SETTINGS.tiene_almacenamiento_en_la_nube:
        return _guardar_factura_blob(nombre_archivo, contenido)
    destino = ruta_disponible(SETTINGS.output_dir, nombre_archivo)
    destino.write_bytes(contenido)
    return str(destino)


def cargar_estado() -> dict:
    """Carga el registro de adjuntos ya procesados (para evitar duplicados)."""
    if SETTINGS.tiene_almacenamiento_en_la_nube:
        return _cargar_estado_blob()
    ruta = SETTINGS.state_file
    if ruta.exists():
        try:
            return json.loads(ruta.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            logger.warning("El archivo de estado local está corrupto, se ignora: %s", ruta)
    return dict(_ESTADO_VACIO)


def guardar_estado(datos: dict) -> None:
    """Persiste el registro de adjuntos ya procesados."""
    if SETTINGS.tiene_almacenamiento_en_la_nube:
        _guardar_estado_blob(datos)
        return
    ruta = SETTINGS.state_file
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")


# --- Backend de Vercel Blob -------------------------------------------------


def _pathname_disponible_blob(nombre_archivo: str) -> str:
    """Igual que `ruta_disponible` en local, pero para Vercel Blob: si el nombre
    ya existe se añade ' (2)', ' (3)'... en vez de sobrescribir una factura distinta."""
    import vercel_blob

    carpeta = SETTINGS.blob_folder
    stem = nombre_archivo[: -len(".pdf")] if nombre_archivo.lower().endswith(".pdf") else nombre_archivo
    prefijo = f"{carpeta}/{stem}" if carpeta else stem
    existentes = {b["pathname"] for b in vercel_blob.list({"prefix": prefijo}).get("blobs", [])}

    candidato = f"{carpeta}/{nombre_archivo}" if carpeta else nombre_archivo
    if candidato not in existentes:
        return candidato
    contador = 2
    while True:
        candidato = f"{carpeta}/{stem} ({contador}).pdf" if carpeta else f"{stem} ({contador}).pdf"
        if candidato not in existentes:
            return candidato
        contador += 1


def _guardar_factura_blob(nombre_archivo: str, contenido: bytes) -> str:
    import vercel_blob

    pathname = _pathname_disponible_blob(nombre_archivo)
    # Nombre determinista (sin sufijo aleatorio): la unicidad ya la garantiza
    # _pathname_disponible_blob, igual que en el backend local.
    resultado = vercel_blob.put(pathname, contenido, {"addRandomSuffix": False})
    return resultado["url"]


def _cargar_estado_blob() -> dict:
    import requests
    import vercel_blob

    try:
        blobs = vercel_blob.list({"prefix": _PATHNAME_ESTADO}).get("blobs", [])
    except Exception:
        logger.exception("No se pudo listar el estado en Vercel Blob; se empieza de cero.")
        return dict(_ESTADO_VACIO)

    coincidencia = next((b for b in blobs if b["pathname"] == _PATHNAME_ESTADO), None)
    if not coincidencia:
        return dict(_ESTADO_VACIO)

    try:
        resp = requests.get(coincidencia["url"], timeout=10)
        resp.raise_for_status()
        return resp.json()
    except Exception:
        logger.exception("No se pudo leer el estado desde Vercel Blob; se empieza de cero.")
        return dict(_ESTADO_VACIO)


def _guardar_estado_blob(datos: dict) -> None:
    import vercel_blob

    contenido = json.dumps(datos, indent=2, ensure_ascii=False).encode("utf-8")
    # Aquí SÍ se sobrescribe siempre: es un único archivo de estado con un
    # pathname fijo, no facturas distintas que puedan chocar de nombre.
    vercel_blob.put(_PATHNAME_ESTADO, contenido, {"allowOverwrite": True})
