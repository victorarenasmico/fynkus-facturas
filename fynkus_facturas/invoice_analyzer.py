"""Analiza adjuntos con Claude para detectar facturas y extraer proveedor/comunidad."""
from __future__ import annotations

import base64
import logging
from dataclasses import dataclass

import anthropic

from .config import SETTINGS
from .image_utils import normalizar_para_claude

logger = logging.getLogger(__name__)

_HERRAMIENTA_EXTRACCION = {
    "name": "reportar_facturas",
    "description": (
        "Reporta las facturas detectadas en el documento analizado. "
        "Si el documento no contiene ninguna factura, devuelve una lista vacía."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "facturas": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "pagina_inicio": {
                            "type": "integer",
                            "description": "Página (empezando en 1) donde empieza esta factura dentro del documento.",
                        },
                        "pagina_fin": {
                            "type": "integer",
                            "description": "Página (empezando en 1) donde termina esta factura dentro del documento.",
                        },
                        "proveedor": {
                            "type": "string",
                            "description": "Nombre de la empresa o profesional que EMITE la factura (el proveedor/vendedor).",
                        },
                        "comunidad": {
                            "type": "string",
                            "description": (
                                "Nombre del cliente o comunidad de propietarios al que va dirigida la "
                                "factura (el destinatario que paga). Ej.: 'CP Avenida del Mar 12'."
                            ),
                        },
                        "numero_factura": {
                            "type": "string",
                            "description": (
                                "Número o identificador de la factura tal como aparece en el documento "
                                "(ej. 'FA-2026-045'). Si el documento no muestra ningún número o "
                                "identificador de factura, usa el texto 'SIN-NUMERO'."
                            ),
                        },
                        "confianza": {
                            "type": "string",
                            "enum": ["alta", "media", "baja"],
                        },
                    },
                    "required": [
                        "pagina_inicio",
                        "pagina_fin",
                        "proveedor",
                        "comunidad",
                        "numero_factura",
                        "confianza",
                    ],
                },
            }
        },
        "required": ["facturas"],
    },
}

_SYSTEM_PROMPT = """Eres un asistente experto en identificar facturas dentro de documentos adjuntos \
de correo electrónico de una empresa de administración de fincas (comunidades de propietarios).

Analiza el documento completo, que puede tener una o varias páginas, y puede contener CERO, UNA o \
VARIAS facturas distintas (por ejemplo, si alguien escaneó varias facturas de proveedores distintos \
en un único PDF).

Para cada factura que identifiques debes indicar el rango de páginas exacto que ocupa, el nombre del \
PROVEEDOR (quien emite y cobra la factura), el nombre de la COMUNIDAD o cliente al que va dirigida \
(quien la recibe y paga) y su NÚMERO DE FACTURA. No confundas proveedor y comunidad.

Ignora documentos que no sean facturas (presupuestos sin datos de cobro, publicidad, contratos, \
albaranes sin importe, capturas de pantalla no relacionadas, firmas de correo, logotipos, etc.). \
Si tienes dudas razonables sobre si es una factura, inclúyela igualmente pero con confianza 'baja' \
en lugar de omitirla.

Responde EXCLUSIVAMENTE llamando a la herramienta 'reportar_facturas'."""


@dataclass
class FacturaDetectada:
    pagina_inicio: int
    pagina_fin: int
    proveedor: str
    comunidad: str
    numero_factura: str
    confianza: str


class InvoiceAnalyzer:
    def __init__(self) -> None:
        if not SETTINGS.anthropic_api_key:
            raise RuntimeError(
                "Falta ANTHROPIC_API_KEY. Configúrala en el archivo .env para poder analizar adjuntos."
            )
        self._client = anthropic.Anthropic(api_key=SETTINGS.anthropic_api_key)

    def _llamar(self, document_block: dict, filename: str) -> list[FacturaDetectada]:
        message = self._client.messages.create(
            model=SETTINGS.anthropic_model,
            max_tokens=4096,
            system=_SYSTEM_PROMPT,
            tools=[_HERRAMIENTA_EXTRACCION],
            tool_choice={"type": "tool", "name": "reportar_facturas"},
            messages=[
                {
                    "role": "user",
                    "content": [
                        document_block,
                        {
                            "type": "text",
                            "text": (
                                f"Archivo adjunto: {filename}. Analiza este documento y reporta las "
                                "facturas que contiene."
                            ),
                        },
                    ],
                }
            ],
        )
        for block in message.content:
            if block.type == "tool_use" and block.name == "reportar_facturas":
                facturas_raw = block.input.get("facturas", [])
                return [FacturaDetectada(**f) for f in facturas_raw]
        logger.warning("Claude no devolvió una llamada a herramienta para %s", filename)
        return []

    def analizar_pdf(self, contenido: bytes, filename: str) -> list[FacturaDetectada]:
        block = {
            "type": "document",
            "source": {
                "type": "base64",
                "media_type": "application/pdf",
                "data": base64.b64encode(contenido).decode("ascii"),
            },
        }
        return self._llamar(block, filename)

    def analizar_imagen(self, contenido: bytes, filename: str, mime_type: str) -> list[FacturaDetectada]:
        contenido_normalizado, media_type = normalizar_para_claude(contenido, mime_type)
        block = {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": media_type,
                "data": base64.b64encode(contenido_normalizado).decode("ascii"),
            },
        }
        return self._llamar(block, filename)
