"""Utilidades para abrir imágenes de adjuntos (incluido HEIC/HEIF opcional)."""
from __future__ import annotations

import io

from PIL import Image

# Tipos de imagen que la API de Claude acepta de forma nativa.
TIPOS_SOPORTADOS_CLAUDE = {"image/jpeg", "image/png", "image/gif", "image/webp"}

_heif_registrado = False


def _registrar_heif_si_hace_falta() -> None:
    global _heif_registrado
    if _heif_registrado:
        return
    try:
        import pillow_heif
    except ImportError as exc:
        raise RuntimeError(
            "Esta imagen es HEIC/HEIF. Instala la dependencia opcional para poder procesarla: "
            "pip install pillow-heif"
        ) from exc
    pillow_heif.register_heif_opener()
    _heif_registrado = True


def cargar_imagen(contenido: bytes, mime_type: str) -> Image.Image:
    if (mime_type or "").lower() in ("image/heic", "image/heif"):
        _registrar_heif_si_hace_falta()
    imagen = Image.open(io.BytesIO(contenido))
    imagen.load()
    return imagen


def normalizar_para_claude(contenido: bytes, mime_type: str) -> tuple[bytes, str]:
    """Devuelve (bytes, media_type) en un formato que la API de Claude acepte."""
    mime_type = (mime_type or "").lower()
    if mime_type in TIPOS_SOPORTADOS_CLAUDE:
        return contenido, mime_type
    imagen = cargar_imagen(contenido, mime_type)
    if imagen.mode not in ("RGB", "RGBA", "L"):
        imagen = imagen.convert("RGB")
    buffer = io.BytesIO()
    imagen.save(buffer, format="PNG")
    return buffer.getvalue(), "image/png"


def imagen_a_pdf(contenido: bytes, mime_type: str) -> bytes:
    imagen = cargar_imagen(contenido, mime_type)
    if imagen.mode not in ("RGB", "L"):
        imagen = imagen.convert("RGB")
    buffer = io.BytesIO()
    imagen.save(buffer, format="PDF")
    return buffer.getvalue()
