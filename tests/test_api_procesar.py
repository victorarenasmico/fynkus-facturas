import io
import json
import sys
from datetime import date
from email.message import Message
from pathlib import Path
from unittest.mock import MagicMock, patch

import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

import procesar  # noqa: E402
from fynkus_facturas.config import Settings  # noqa: E402


def _handler_de_prueba(path: str, authorization: str = "") -> procesar.handler:
    """Crea una instancia de `handler` sin abrir un socket real, para poder
    probar su lógica directamente (autorización, parseo de parámetros)."""
    h = object.__new__(procesar.handler)
    h.path = path
    h.headers = Message()
    if authorization:
        h.headers["Authorization"] = authorization
    h.wfile = io.BytesIO()
    h.send_response = MagicMock()
    h.send_header = MagicMock()
    h.end_headers = MagicMock()
    return h


class TestAutorizacion(unittest.TestCase):
    def test_rechaza_sin_cron_secret_configurado(self):
        settings = Settings(cron_secret="")
        h = _handler_de_prueba("/api/procesar", authorization="Bearer lo-que-sea")
        with patch.object(procesar, "SETTINGS", settings):
            self.assertFalse(h._autorizado())

    def test_rechaza_token_incorrecto(self):
        settings = Settings(cron_secret="secreto-correcto")
        h = _handler_de_prueba("/api/procesar", authorization="Bearer secreto-incorrecto")
        with patch.object(procesar, "SETTINGS", settings):
            self.assertFalse(h._autorizado())

    def test_acepta_token_correcto(self):
        settings = Settings(cron_secret="secreto-correcto")
        h = _handler_de_prueba("/api/procesar", authorization="Bearer secreto-correcto")
        with patch.object(procesar, "SETTINGS", settings):
            self.assertTrue(h._autorizado())


class TestEjecucionEndpoint(unittest.TestCase):
    def test_peticion_no_autorizada_devuelve_401(self):
        settings = Settings(cron_secret="secreto")
        h = _handler_de_prueba("/api/procesar", authorization="")
        with patch.object(procesar, "SETTINGS", settings):
            h._procesar()
        h.send_response.assert_called_once_with(401)
        cuerpo = json.loads(h.wfile.getvalue())
        self.assertIn("error", cuerpo)

    def test_peticion_autorizada_parsea_parametros_y_llama_al_procesador(self):
        settings = Settings(cron_secret="secreto")
        h = _handler_de_prueba(
            "/api/procesar?desde=2026-01-01&max_mensajes=5&simular=true&confianza_minima=alta",
            authorization="Bearer secreto",
        )
        mock_resumen = {"mensajes_revisados": 0, "adjuntos_revisados": 0, "facturas_guardadas": 0}
        with patch.object(procesar, "SETTINGS", settings), \
             patch.object(procesar, "Procesador") as mock_procesador_cls:
            mock_instancia = MagicMock()
            mock_instancia.ejecutar.return_value = mock_resumen
            mock_procesador_cls.return_value = mock_instancia
            h._procesar()

        mock_procesador_cls.assert_called_once_with(
            desde=date(2026, 1, 1),
            dias=None,
            forzar=False,
            simular=True,
            confianza_minima="alta",
            limite_mensajes=5,
        )
        h.send_response.assert_called_once_with(200)
        self.assertEqual(json.loads(h.wfile.getvalue()), mock_resumen)

    def test_usa_limite_por_defecto_si_no_se_indica(self):
        settings = Settings(cron_secret="secreto")
        h = _handler_de_prueba("/api/procesar", authorization="Bearer secreto")
        with patch.object(procesar, "SETTINGS", settings), \
             patch.object(procesar, "Procesador") as mock_procesador_cls:
            mock_instancia = MagicMock()
            mock_instancia.ejecutar.return_value = {}
            mock_procesador_cls.return_value = mock_instancia
            h._procesar()

        _, kwargs = mock_procesador_cls.call_args
        self.assertEqual(kwargs["limite_mensajes"], procesar.LIMITE_MENSAJES_POR_DEFECTO)

    def test_error_del_procesador_devuelve_500(self):
        settings = Settings(cron_secret="secreto")
        h = _handler_de_prueba("/api/procesar", authorization="Bearer secreto")
        with patch.object(procesar, "SETTINGS", settings), \
             patch.object(procesar, "Procesador", side_effect=RuntimeError("boom")):
            h._procesar()
        h.send_response.assert_called_once_with(500)
        cuerpo = json.loads(h.wfile.getvalue())
        self.assertIn("boom", cuerpo["error"])


if __name__ == "__main__":
    unittest.main()
