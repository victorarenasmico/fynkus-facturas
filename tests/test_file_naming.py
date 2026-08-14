import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fynkus_facturas.file_naming import construir_nombre, ruta_disponible, sanitizar  # noqa: E402


class TestSanitizar(unittest.TestCase):
    def test_quita_caracteres_invalidos(self):
        self.assertEqual(sanitizar('Prove/edor: "S.A."'), "Prove edor S.A.")

    def test_vacio_usa_desconocido(self):
        self.assertEqual(sanitizar("   "), "DESCONOCIDO")

    def test_recorta_longitud(self):
        self.assertEqual(len(sanitizar("a" * 200)), 80)

    def test_conserva_acentos(self):
        self.assertEqual(sanitizar("Comunidad Núñez"), "Comunidad Núñez")


class TestConstruirNombre(unittest.TestCase):
    def test_formato_basico(self):
        self.assertEqual(
            construir_nombre("Iberdrola", "CP Rosales 4", "pdf"),
            "Iberdrola-CP Rosales 4.pdf",
        )

    def test_con_fecha(self):
        nombre = construir_nombre("Iberdrola", "CP Rosales 4", "pdf", fecha="2026-08-14")
        self.assertEqual(nombre, "Iberdrola-CP Rosales 4-2026-08-14.pdf")


class TestRutaDisponible(unittest.TestCase):
    def test_evita_sobrescribir(self):
        with tempfile.TemporaryDirectory() as tmp:
            directorio = Path(tmp)
            primero = ruta_disponible(directorio, "factura.pdf")
            primero.write_bytes(b"1")
            segundo = ruta_disponible(directorio, "factura.pdf")
            self.assertEqual(segundo.name, "factura (2).pdf")
            segundo.write_bytes(b"2")
            tercero = ruta_disponible(directorio, "factura.pdf")
            self.assertEqual(tercero.name, "factura (3).pdf")


if __name__ == "__main__":
    unittest.main()
