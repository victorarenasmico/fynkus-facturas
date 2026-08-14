"""Configuración de la aplicación, cargada desde variables de entorno (.env)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _default_output_dir() -> Path:
    return Path.home() / "Desktop" / "FACTURAS_SUBIR_FYNKUS"


def _default_state_file() -> Path:
    return Path.home() / ".fynkus_facturas" / "state.json"


def _ruta_desde_env(nombre: str, por_defecto: Path) -> Path:
    valor = os.getenv(nombre, "").strip()
    return Path(valor) if valor else por_defecto


def _entero_desde_env(nombre: str, por_defecto: int) -> int:
    valor = os.getenv(nombre, "").strip()
    return int(valor) if valor else por_defecto


def _booleano_desde_env(nombre: str, por_defecto: bool) -> bool:
    valor = os.getenv(nombre, "").strip().lower()
    if not valor:
        return por_defecto
    return valor in ("1", "true", "si", "sí", "yes")


@dataclass(frozen=True)
class Settings:
    google_credentials_file: Path = _ruta_desde_env("GOOGLE_CREDENTIALS_FILE", Path("credentials.json"))
    gmail_token_file: Path = _ruta_desde_env("GMAIL_TOKEN_FILE", Path("token.json"))
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5")
    output_dir: Path = _ruta_desde_env("OUTPUT_DIR", _default_output_dir())
    state_file: Path = _ruta_desde_env("STATE_FILE", _default_state_file())
    processed_label: str = os.getenv("PROCESSED_LABEL", "Fynkus/Procesado")
    invoice_label: str = os.getenv("INVOICE_LABEL", "Fynkus/Facturas-Descargadas")
    min_attachment_bytes: int = _entero_desde_env("MIN_ATTACHMENT_BYTES", 8 * 1024)
    incluir_fecha_en_nombre: bool = _booleano_desde_env("INCLUIR_FECHA_EN_NOMBRE", False)

    # Alcance de Gmail necesario para leer correos y adjuntos, y para añadir etiquetas.
    SCOPES = ("https://www.googleapis.com/auth/gmail.modify",)


SETTINGS = Settings()
