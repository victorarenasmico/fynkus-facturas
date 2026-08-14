"""Orquesta la revisión de correos, la detección de facturas y su guardado en disco."""
from __future__ import annotations

import hashlib
import logging
from datetime import date
from typing import Optional

from .config import DIAS_REVISION_POR_DEFECTO, SETTINGS
from .file_naming import construir_nombre, ruta_disponible
from .gmail_client import (
    add_label,
    download_attachment,
    ensure_label,
    get_gmail_service,
    get_message,
    list_attachments,
    search_message_ids,
    tipo_adjunto,
)
from .invoice_analyzer import InvoiceAnalyzer
from .pdf_utils import contar_paginas, extraer_rango, imagen_a_pdf
from .state import Estado

logger = logging.getLogger(__name__)

_UMBRAL_CONFIANZA = {"alta": 3, "media": 2, "baja": 1}


class Procesador:
    def __init__(
        self,
        *,
        desde: Optional[date],
        dias: Optional[int],
        forzar: bool,
        simular: bool,
        confianza_minima: str,
        limite_mensajes: Optional[int],
    ) -> None:
        self.desde = desde
        # Si no se indica ni fecha ni número de días, se revisa la última semana.
        self.dias = dias if (dias or desde) else DIAS_REVISION_POR_DEFECTO
        self.forzar = forzar
        self.simular = simular
        self.confianza_minima = confianza_minima
        self.limite_mensajes = limite_mensajes
        self.analyzer = InvoiceAnalyzer()
        self.estado = Estado(SETTINGS.state_file)
        self.service = get_gmail_service()
        self.label_procesado = ensure_label(self.service, SETTINGS.processed_label)
        self.label_factura = ensure_label(self.service, SETTINGS.invoice_label)

    def _query(self) -> str:
        partes = ["has:attachment"]
        # Las facturas ya descargadas NUNCA se vuelven a revisar, ni siquiera con --forzar.
        partes.append(f'-label:"{SETTINGS.invoice_label}"')
        if not self.forzar:
            partes.append(f'-label:"{SETTINGS.processed_label}"')
        if self.desde:
            partes.append(f"after:{self.desde.strftime('%Y/%m/%d')}")
        elif self.dias:
            partes.append(f"newer_than:{self.dias}d")
        return " ".join(partes)

    def ejecutar(self) -> dict:
        resumen = {"mensajes_revisados": 0, "adjuntos_revisados": 0, "facturas_guardadas": 0}
        for i, message_id in enumerate(search_message_ids(self.service, self._query())):
            if self.limite_mensajes is not None and i >= self.limite_mensajes:
                break
            resumen["mensajes_revisados"] += 1
            try:
                encontro_factura = self._procesar_mensaje(message_id, resumen)
            except Exception:
                logger.exception("Error procesando el mensaje %s", message_id)
                continue
            if not self.simular:
                add_label(self.service, message_id, self.label_procesado)
                if encontro_factura:
                    add_label(self.service, message_id, self.label_factura)
        self.estado.guardar()
        return resumen

    def _procesar_mensaje(self, message_id: str, resumen: dict) -> bool:
        message = get_message(self.service, message_id)
        adjuntos = [
            a
            for a in list_attachments(message)
            if tipo_adjunto(a.mime_type, a.filename) is not None and a.size >= SETTINGS.min_attachment_bytes
        ]

        encontro_factura = False
        for adjunto in adjuntos:
            resumen["adjuntos_revisados"] += 1
            contenido = download_attachment(self.service, adjunto)
            hash_adjunto = hashlib.sha256(contenido).hexdigest()
            if not self.forzar and self.estado.ya_procesado(hash_adjunto):
                logger.info("Adjunto ya procesado anteriormente, se omite: %s", adjunto.filename)
                continue

            tipo = tipo_adjunto(adjunto.mime_type, adjunto.filename)
            try:
                if tipo == "pdf":
                    facturas = self.analyzer.analizar_pdf(contenido, adjunto.filename)
                else:
                    facturas = self.analyzer.analizar_imagen(contenido, adjunto.filename, adjunto.mime_type)
            except Exception:
                logger.exception("Fallo al analizar el adjunto %s", adjunto.filename)
                continue

            umbral = _UMBRAL_CONFIANZA.get(self.confianza_minima, 1)
            facturas_validas = [f for f in facturas if _UMBRAL_CONFIANZA.get(f.confianza, 0) >= umbral]

            if not facturas_validas:
                logger.info("No se detectaron facturas en: %s", adjunto.filename)
                self.estado.marcar_procesado(hash_adjunto)
                continue

            for factura in facturas_validas:
                if tipo == "pdf":
                    total_paginas = contar_paginas(contenido)
                    pdf_final = extraer_rango(
                        contenido, factura.pagina_inicio, min(factura.pagina_fin, total_paginas)
                    )
                else:
                    pdf_final = imagen_a_pdf(contenido, adjunto.mime_type)

                nombre = construir_nombre(factura.comunidad, factura.proveedor, factura.numero_factura, "pdf")
                if self.simular:
                    logger.info("[SIMULACIÓN] Se guardaría: %s", nombre)
                else:
                    destino = ruta_disponible(SETTINGS.output_dir, nombre)
                    destino.write_bytes(pdf_final)
                    logger.info("Factura guardada: %s", destino)
                resumen["facturas_guardadas"] += 1
                encontro_factura = True

            self.estado.marcar_procesado(hash_adjunto)

        return encontro_factura
