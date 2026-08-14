"""Registro en memoria de los adjuntos ya procesados, para evitar duplicados.

La persistencia real (disco local o Vercel Blob) la resuelve el módulo
`storage`; esta clase solo mantiene los datos en memoria durante una
ejecución y sabe cuándo pedir que se guarden.
"""
from __future__ import annotations

from . import storage


class Estado:
    def __init__(self) -> None:
        self._datos = storage.cargar_estado()

    def guardar(self) -> None:
        storage.guardar_estado(self._datos)

    def ya_procesado(self, hash_adjunto: str) -> bool:
        return hash_adjunto in self._datos.setdefault("hashes_procesados", [])

    def marcar_procesado(self, hash_adjunto: str) -> None:
        hashes = self._datos.setdefault("hashes_procesados", [])
        if hash_adjunto not in hashes:
            hashes.append(hash_adjunto)
