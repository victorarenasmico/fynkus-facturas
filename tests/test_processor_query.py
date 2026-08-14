import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fynkus_facturas.config import SETTINGS  # noqa: E402
from fynkus_facturas.processor import Procesador  # noqa: E402


def _procesador_sin_init(**kwargs) -> Procesador:
    """Crea un Procesador sin ejecutar __init__ (evita necesitar credenciales reales)
    para poder probar la lógica de construcción de la query de Gmail de forma aislada."""
    p = object.__new__(Procesador)
    p.desde = kwargs.get("desde")
    p.dias = kwargs.get("dias")
    p.forzar = kwargs.get("forzar", False)
    return p


class TestQuery(unittest.TestCase):
    def test_por_defecto_excluye_etiquetas_y_usa_dias(self):
        p = _procesador_sin_init(dias=7)
        query = p._query()
        self.assertIn("has:attachment", query)
        self.assertIn(f'-label:"{SETTINGS.invoice_label}"', query)
        self.assertIn(f'-label:"{SETTINGS.processed_label}"', query)
        self.assertIn("newer_than:7d", query)

    def test_desde_tiene_prioridad_sobre_dias(self):
        p = _procesador_sin_init(desde=date(2026, 8, 1), dias=7)
        query = p._query()
        self.assertIn("after:2026/08/01", query)
        self.assertNotIn("newer_than:", query)

    def test_forzar_no_reincluye_facturas_ya_descargadas(self):
        p = _procesador_sin_init(dias=7, forzar=True)
        query = p._query()
        # La etiqueta de facturas ya descargadas se excluye SIEMPRE, incluso con --forzar.
        self.assertIn(f'-label:"{SETTINGS.invoice_label}"', query)
        self.assertNotIn(f'-label:"{SETTINGS.processed_label}"', query)


if __name__ == "__main__":
    unittest.main()
