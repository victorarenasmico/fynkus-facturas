import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fynkus_facturas.gmail_client as gmail_client  # noqa: E402
from fynkus_facturas.config import Settings  # noqa: E402


def _settings_con_entorno(**overrides) -> Settings:
    base = dict(
        google_client_id="",
        google_client_secret="",
        google_refresh_token="",
        google_credentials_file=Path("credentials.json"),
        gmail_token_file=Path("token.json"),
    )
    base.update(overrides)
    return Settings(**base)


class TestSeleccionDeCredenciales(unittest.TestCase):
    def test_usa_variables_de_entorno_si_estan_completas(self):
        settings = _settings_con_entorno(
            google_client_id="id123",
            google_client_secret="secret123",
            google_refresh_token="refresh123",
        )
        with patch.object(gmail_client, "SETTINGS", settings), \
             patch.object(gmail_client, "_credenciales_desde_entorno") as mock_entorno, \
             patch.object(gmail_client, "_credenciales_desde_archivos") as mock_archivos, \
             patch.object(gmail_client, "build") as mock_build:
            mock_entorno.return_value = MagicMock()
            gmail_client.get_gmail_service()
            mock_entorno.assert_called_once()
            mock_archivos.assert_not_called()
            mock_build.assert_called_once()

    def test_usa_archivos_si_faltan_variables_de_entorno(self):
        settings = _settings_con_entorno()  # las tres vacías
        with patch.object(gmail_client, "SETTINGS", settings), \
             patch.object(gmail_client, "_credenciales_desde_entorno") as mock_entorno, \
             patch.object(gmail_client, "_credenciales_desde_archivos") as mock_archivos, \
             patch.object(gmail_client, "build") as mock_build:
            mock_archivos.return_value = MagicMock()
            gmail_client.get_gmail_service()
            mock_archivos.assert_called_once()
            mock_entorno.assert_not_called()
            mock_build.assert_called_once()

    def test_variables_incompletas_no_activan_modo_entorno(self):
        # Falta el refresh token: no debe considerarse "credenciales por entorno".
        settings = _settings_con_entorno(
            google_client_id="id123",
            google_client_secret="secret123",
        )
        self.assertFalse(settings.tiene_credenciales_por_entorno)

    def test_credenciales_desde_entorno_no_toca_disco(self):
        settings = _settings_con_entorno(
            google_client_id="id123",
            google_client_secret="secret123",
            google_refresh_token="refresh123",
        )
        with patch.object(gmail_client, "SETTINGS", settings), \
             patch.object(gmail_client.Credentials, "refresh") as mock_refresh, \
             patch("pathlib.Path.write_text") as mock_write, \
             patch("pathlib.Path.exists", return_value=False):
            creds = gmail_client._credenciales_desde_entorno()
            mock_refresh.assert_called_once()
            mock_write.assert_not_called()
            self.assertEqual(creds.client_id, "id123")
            self.assertEqual(creds.refresh_token, "refresh123")


if __name__ == "__main__":
    unittest.main()
