import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fynkus_facturas import storage  # noqa: E402
from fynkus_facturas.config import Settings  # noqa: E402


def _settings_local(tmp_dir: Path) -> Settings:
    return Settings(
        blob_read_write_token="",
        output_dir=tmp_dir / "facturas",
        state_file=tmp_dir / "state.json",
    )


def _settings_nube(**overrides) -> Settings:
    base = dict(blob_read_write_token="fake-token", blob_folder="facturas")
    base.update(overrides)
    return Settings(**base)


class TestAlmacenamientoLocal(unittest.TestCase):
    def test_guardar_factura_escribe_en_disco(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = _settings_local(Path(tmp))
            with patch.object(storage, "SETTINGS", settings):
                ubicacion = storage.guardar_factura("CP X-Iberdrola-FA1.pdf", b"contenido")
            self.assertTrue(Path(ubicacion).exists())
            self.assertEqual(Path(ubicacion).read_bytes(), b"contenido")

    def test_estado_persiste_entre_llamadas(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = _settings_local(Path(tmp))
            with patch.object(storage, "SETTINGS", settings):
                datos = storage.cargar_estado()
                self.assertEqual(datos, {"hashes_procesados": []})
                datos["hashes_procesados"].append("abc123")
                storage.guardar_estado(datos)
                recargado = storage.cargar_estado()
            self.assertEqual(recargado["hashes_procesados"], ["abc123"])


class TestAlmacenamientoEnLaNube(unittest.TestCase):
    def test_guardar_factura_usa_vercel_blob_sin_colision(self):
        settings = _settings_nube()
        with patch.object(storage, "SETTINGS", settings), \
             patch("vercel_blob.list", return_value={"blobs": []}) as mock_list, \
             patch(
                 "vercel_blob.put",
                 return_value={"url": "https://x.public.blob.vercel-storage.com/facturas/CP%20X-Iberdrola-FA1.pdf"},
             ) as mock_put:
            ubicacion = storage.guardar_factura("CP X-Iberdrola-FA1.pdf", b"contenido")

        mock_list.assert_called_once()
        mock_put.assert_called_once()
        args, _ = mock_put.call_args
        self.assertEqual(args[0], "facturas/CP X-Iberdrola-FA1.pdf")
        self.assertEqual(args[1], b"contenido")
        self.assertTrue(ubicacion.startswith("https://"))

    def test_evita_sobrescribir_facturas_distintas_en_la_nube(self):
        settings = _settings_nube()
        existentes = {"blobs": [{"pathname": "facturas/CP X-Iberdrola-FA1.pdf"}]}
        with patch.object(storage, "SETTINGS", settings), \
             patch("vercel_blob.list", return_value=existentes), \
             patch("vercel_blob.put", return_value={"url": "https://x/facturas/CP%20X-Iberdrola-FA1%20(2).pdf"}) as mock_put:
            storage.guardar_factura("CP X-Iberdrola-FA1.pdf", b"contenido")

        args, _ = mock_put.call_args
        self.assertEqual(args[0], "facturas/CP X-Iberdrola-FA1 (2).pdf")

    def test_cargar_estado_vacio_si_no_hay_blob_de_estado(self):
        settings = _settings_nube()
        with patch.object(storage, "SETTINGS", settings), \
             patch("vercel_blob.list", return_value={"blobs": []}):
            datos = storage.cargar_estado()
        self.assertEqual(datos, {"hashes_procesados": []})

    def test_cargar_estado_existente_lee_su_contenido(self):
        settings = _settings_nube()
        existentes = {"blobs": [{"pathname": "estado/state.json", "url": "https://x/estado/state.json"}]}
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"hashes_procesados": ["y"]}
        with patch.object(storage, "SETTINGS", settings), \
             patch("vercel_blob.list", return_value=existentes), \
             patch("requests.get", return_value=mock_resp) as mock_get:
            datos = storage.cargar_estado()
        mock_get.assert_called_once_with("https://x/estado/state.json", timeout=10)
        self.assertEqual(datos, {"hashes_procesados": ["y"]})

    def test_guardar_estado_permite_sobrescribir_el_pathname_fijo(self):
        settings = _settings_nube()
        with patch.object(storage, "SETTINGS", settings), \
             patch("vercel_blob.put") as mock_put:
            storage.guardar_estado({"hashes_procesados": ["x"]})
        args, _ = mock_put.call_args
        self.assertEqual(args[0], "estado/state.json")
        self.assertEqual(args[2], {"allowOverwrite": True})


if __name__ == "__main__":
    unittest.main()
