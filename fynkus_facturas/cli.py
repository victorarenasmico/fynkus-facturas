"""Interfaz de línea de comandos de la aplicación."""
from __future__ import annotations

import argparse
import logging

from .processor import Procesador


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Revisa el correo de Gmail, detecta facturas en los adjuntos y las descarga en "
            "FACTURAS_SUBIR_FYNKUS (Escritorio) renombradas como proveedor-comunidad."
        )
    )
    parser.add_argument(
        "--dias",
        type=int,
        default=None,
        help="Solo revisar correos de los últimos N días (por defecto: todo el histórico).",
    )
    parser.add_argument(
        "--max-mensajes",
        type=int,
        default=None,
        help="Límite de mensajes a revisar en esta ejecución.",
    )
    parser.add_argument(
        "--forzar",
        action="store_true",
        help="Reprocesa correos y adjuntos aunque ya estén marcados o guardados previamente.",
    )
    parser.add_argument(
        "--simular",
        action="store_true",
        help="No descarga archivos ni etiqueta correos, solo muestra qué haría.",
    )
    parser.add_argument(
        "--confianza-minima",
        choices=["alta", "media", "baja"],
        default="media",
        help="Confianza mínima del modelo para guardar una factura detectada (por defecto: media).",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Muestra logs detallados.")
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    procesador = Procesador(
        dias=args.dias,
        forzar=args.forzar,
        simular=args.simular,
        confianza_minima=args.confianza_minima,
        limite_mensajes=args.max_mensajes,
    )
    resumen = procesador.ejecutar()
    logging.info(
        "Terminado. Mensajes revisados: %s | Adjuntos revisados: %s | Facturas guardadas: %s",
        resumen["mensajes_revisados"],
        resumen["adjuntos_revisados"],
        resumen["facturas_guardadas"],
    )


if __name__ == "__main__":
    main()
