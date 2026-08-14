"""Utilidades para dividir PDFs con varias facturas y convertir imágenes a PDF."""
from __future__ import annotations

import io

from pypdf import PdfReader, PdfWriter

from .image_utils import imagen_a_pdf as _imagen_a_pdf

# Reexportado para que el resto de la app solo dependa de este módulo para PDFs.
imagen_a_pdf = _imagen_a_pdf


def contar_paginas(pdf_bytes: bytes) -> int:
    return len(PdfReader(io.BytesIO(pdf_bytes)).pages)


def extraer_rango(pdf_bytes: bytes, pagina_inicio: int, pagina_fin: int) -> bytes:
    """Extrae las páginas [pagina_inicio, pagina_fin] (1-indexadas, inclusive) a un PDF nuevo.

    Si el rango recibido es inválido (por ejemplo, si el modelo se equivocó), se usa
    el documento completo como salvaguarda en lugar de generar un PDF vacío.
    """
    reader = PdfReader(io.BytesIO(pdf_bytes))
    writer = PdfWriter()
    total = len(reader.pages)
    inicio = max(1, pagina_inicio or 1)
    fin = min(total, pagina_fin or total)
    if fin < inicio:
        inicio, fin = 1, total
    for i in range(inicio - 1, fin):
        writer.add_page(reader.pages[i])
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()
