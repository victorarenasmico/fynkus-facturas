"""Persistencia local para evitar volver a descargar la misma factura dos veces."""
from __future__ import annotations

import json
from pathlib import Path


class Estado:
    def __init__(self, ruta: Path) -> None:
        self._ruta = ruta
        self._datos = self._cargar()

    def _cargar(self) -> dict:
        if self._ruta.exists():
            try:
                return json.loads(self._ruta.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass
        return {"hashes_procesados": []}

    def guardar(self) -> None:
        self._ruta.parent.mkdir(parents=True, exist_ok=True)
        self._ruta.write_text(json.dumps(self._datos, indent=2, ensure_ascii=False), encoding="utf-8")

    def ya_procesado(self, hash_adjunto: str) -> bool:
        return hash_adjunto in self._datos.setdefault("hashes_procesados", [])

    def marcar_procesado(self, hash_adjunto: str) -> None:
        hashes = self._datos.setdefault("hashes_procesados", [])
        if hash_adjunto not in hashes:
            hashes.append(hash_adjunto)
