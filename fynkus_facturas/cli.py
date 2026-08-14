"""Interfaz de línea de comandos de la aplicación."""
from __future__ import annotations

import argparse
import logging
from datetime import date

from .config import DIAS_REVISION_POR_DEFECTO
from .processor import Procesador


def _fecha(valor: str) -> date:
    try:
        return date.fromisoformat(valor)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Fecha inválida '{valor}'. Usa el formato AAAA-MM-DD, ej. 2026-08-01."
        ) from exc


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Revisa el correo de Gmail, detecta facturas en los adjuntos y las descarga en "
            "FACTURAS_SUBIR_FYNKUS (Escritorio) renombradas como comunidad-proveedor-numerofactura."
        )
    )
    parser.add_argument(
        "--desde",
        type=_fecha,
        default=None,
        metavar="AAAA-MM-DD",
        help=(
            "Revisa los correos entrados en la bandeja desde esta fecha en adelante. "
            "Tiene prioridad sobre --dias."
        ),
    )
    parser.add_argument(
        "--dias",
        type=int,
        default=None,
        help=(
            "Solo revisar correos de los últimos N días "
            f"(por defecto: {DIAS_REVISION_POR_DEFECTO} si no se indica --desde)."
        ),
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
        desde=args.desde,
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
