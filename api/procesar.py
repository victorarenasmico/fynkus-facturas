"""Endpoint de Vercel Functions: dispara la revisión de Gmail y la descarga
de facturas.

Pensado para ejecutarse mediante el Vercel Cron Job definido en
`vercel.json`, o mediante una petición manual autenticada con `CRON_SECRET`
(por ejemplo, para forzar una ejecución fuera de horario). Ver el README,
sección "Despliegue en Vercel", para la configuración completa.

Parámetros de query admitidos (todos opcionales):
    ?desde=AAAA-MM-DD    Revisa correos desde esta fecha en adelante.
    ?dias=N              Revisa los últimos N días (por defecto 7 si no hay ?desde).
    ?max_mensajes=N      Límite de mensajes por invocación (por defecto 15,
                         para no superar el maxDuration configurado en Vercel).
    ?forzar=true         Reprocesa aunque ya esté marcado/guardado (nunca
                         reprocesa correos con la etiqueta de facturas ya
                         descargadas: ver Procesador._query).
    ?simular=true        No descarga ni etiqueta nada, solo informa.
    ?confianza_minima=alta|media|baja
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import date
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fynkus_facturas.config import SETTINGS  # noqa: E402
from fynkus_facturas.processor import Procesador  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("fynkus_facturas.api")

# Límite prudente de mensajes por invocación para no superar el maxDuration
# configurado en vercel.json. Súbelo con ?max_mensajes=N si tu plan de
# Vercel permite invocaciones más largas (ver README).
LIMITE_MENSAJES_POR_DEFECTO = 15


class handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # Vercel Cron dispara con GET.
        self._procesar()

    def do_POST(self) -> None:  # Para disparos manuales (curl, etc.).
        self._procesar()

    def _procesar(self) -> None:
        if not self._autorizado():
            self._responder(401, {"error": "No autorizado."})
            return
        try:
            params = parse_qs(urlparse(self.path).query)
            resumen = self._ejecutar(params)
            self._responder(200, resumen)
        except Exception as exc:  # noqa: BLE001 - queremos capturar y devolver cualquier fallo
            logger.exception("Error ejecutando el procesador de facturas")
            self._responder(500, {"error": str(exc)})

    def _autorizado(self) -> bool:
        if not SETTINGS.cron_secret:
            # Sin CRON_SECRET configurado se rechaza SIEMPRE: si no, cualquiera
            # con la URL del endpoint podría disparar el análisis de tu correo
            # y consumir tus créditos de la API de Anthropic.
            logger.warning("CRON_SECRET no está configurado; se rechaza la petición.")
            return False
        return self.headers.get("Authorization", "") == f"Bearer {SETTINGS.cron_secret}"

    def _ejecutar(self, params: dict) -> dict:
        def _param(nombre, conversor, por_defecto):
            valores = params.get(nombre)
            if not valores or not valores[0]:
                return por_defecto
            return conversor(valores[0])

        procesador = Procesador(
            desde=_param("desde", date.fromisoformat, None),
            dias=_param("dias", int, None),
            forzar=_param("forzar", lambda v: v.lower() == "true", False),
            simular=_param("simular", lambda v: v.lower() == "true", False),
            confianza_minima=_param("confianza_minima", str, "media"),
            limite_mensajes=_param("max_mensajes", int, LIMITE_MENSAJES_POR_DEFECTO),
        )
        return procesador.ejecutar()

    def _responder(self, status: int, cuerpo: dict) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(cuerpo, ensure_ascii=False).encode("utf-8"))
