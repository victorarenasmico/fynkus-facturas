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


# Si no se indica --desde ni --dias en la CLI, se revisan los correos de los
# últimos N días (por defecto, la última semana).
DIAS_REVISION_POR_DEFECTO = 7


@dataclass(frozen=True)
class Settings:
    # --- Autenticación de Gmail en producción (Vercel u otro entorno serverless) ---
    # Si las tres están definidas, se usan estas credenciales por variables de
    # entorno y NUNCA se toca el disco para autenticar.
    google_client_id: str = os.getenv("GOOGLE_CLIENT_ID", "")
    google_client_secret: str = os.getenv("GOOGLE_CLIENT_SECRET", "")
    google_refresh_token: str = os.getenv("GOOGLE_REFRESH_TOKEN", "")

    # --- Autenticación de Gmail en local (solo se usa si faltan las de arriba) ---
    google_credentials_file: Path = _ruta_desde_env("GOOGLE_CREDENTIALS_FILE", Path("credentials.json"))
    gmail_token_file: Path = _ruta_desde_env("GMAIL_TOKEN_FILE", Path("token.json"))

    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5")

    # --- Almacenamiento de las facturas y del estado en producción (Vercel) ---
    # Si hay token de Vercel Blob, se usa como backend en vez del disco local
    # (necesario en Vercel: su sistema de archivos es efímero/de solo lectura).
    blob_read_write_token: str = os.getenv("BLOB_READ_WRITE_TOKEN", "")
    blob_folder: str = os.getenv("BLOB_FOLDER", "facturas").strip("/")

    # Token que Vercel envía en la cabecera Authorization al disparar el cron
    # (ver vercel.json). El endpoint /api/procesar lo exige para no permitir
    # que cualquiera con la URL dispare el análisis de tu correo.
    cron_secret: str = os.getenv("CRON_SECRET", "")

    # --- Almacenamiento de las facturas y del estado en local (fallback) ---
    output_dir: Path = _ruta_desde_env("OUTPUT_DIR", _default_output_dir())
    state_file: Path = _ruta_desde_env("STATE_FILE", _default_state_file())

    processed_label: str = os.getenv("PROCESSED_LABEL", "Fynkus/Procesado")
    invoice_label: str = os.getenv("INVOICE_LABEL", "Fynkus/Facturas-Descargadas")
    min_attachment_bytes: int = _entero_desde_env("MIN_ATTACHMENT_BYTES", 8 * 1024)

    # Alcance de Gmail necesario para leer correos y adjuntos, y para añadir etiquetas.
    SCOPES = ("https://www.googleapis.com/auth/gmail.modify",)

    @property
    def tiene_credenciales_por_entorno(self) -> bool:
        """True si hay credenciales de Gmail completas vía variables de entorno."""
        return bool(self.google_client_id and self.google_client_secret and self.google_refresh_token)

    @property
    def tiene_almacenamiento_en_la_nube(self) -> bool:
        """True si hay que guardar facturas/estado en Vercel Blob en vez de en disco."""
        return bool(self.blob_read_write_token)


SETTINGS = Settings()
