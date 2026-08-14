"""Construcción de nombres de archivo seguros para las facturas descargadas."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Optional

_CARACTERES_INVALIDOS = re.compile(r'[\\/:*?"<>|]')
_ESPACIOS_MULTIPLES = re.compile(r"\s+")


def sanitizar(texto: str, *, max_len: int = 80) -> str:
    """Deja un texto listo para usarse como parte de un nombre de archivo."""
    texto = (texto or "").strip()
    texto = unicodedata.normalize("NFC", texto)
    texto = _CARACTERES_INVALIDOS.sub(" ", texto)
    texto = _ESPACIOS_MULTIPLES.sub(" ", texto).strip()
    if not texto:
        texto = "DESCONOCIDO"
    return texto[:max_len].strip()


def construir_nombre(proveedor: str, comunidad: str, extension: str, *, fecha: Optional[str] = None) -> str:
    """Genera el nombre 'proveedor-comunidad.ext' (o con fecha añadida si se pide)."""
    base = f"{sanitizar(proveedor)}-{sanitizar(comunidad)}"
    if fecha:
        base = f"{base}-{fecha}"
    return f"{base}.{extension.lstrip('.')}"


def ruta_disponible(directorio: Path, nombre_archivo: str) -> Path:
    """Devuelve una ruta libre en `directorio`, añadiendo ' (2)', ' (3)'... si ya existe."""
    directorio.mkdir(parents=True, exist_ok=True)
    destino = directorio / nombre_archivo
    if not destino.exists():
        return destino
    stem = destino.stem
    suffix = destino.suffix
    contador = 2
    while True:
        candidato = directorio / f"{stem} ({contador}){suffix}"
        if not candidato.exists():
            return candidato
        contador += 1
