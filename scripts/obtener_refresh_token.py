#!/usr/bin/env python3
"""Utilidad de un solo uso: obtiene un refresh_token de Gmail para producción.

Ejecuta esto UNA VEZ en tu ordenador (no en Vercel) para generar los valores
que luego pegarás como variables de entorno en Vercel. Necesita el archivo
`credentials.json` (ver README, sección "Credenciales de Google") en la
carpeta desde la que lo ejecutes, o la ruta indicada por
GOOGLE_CREDENTIALS_FILE.

Uso:
    python scripts/obtener_refresh_token.py

Se abrirá el navegador para iniciar sesión con la cuenta de Gmail que quieras
que use la aplicación en producción. Al terminar, imprime por pantalla:

    GOOGLE_CLIENT_ID=...
    GOOGLE_CLIENT_SECRET=...
    GOOGLE_REFRESH_TOKEN=...

Copia esos tres valores tal cual a las variables de entorno del proyecto en
Vercel. No los subas nunca a git ni los compartas: dan acceso completo de
lectura/etiquetado a la cuenta de Gmail indicada.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google_auth_oauthlib.flow import InstalledAppFlow  # noqa: E402

from fynkus_facturas.config import SETTINGS  # noqa: E402


def main() -> None:
    credentials_file = SETTINGS.google_credentials_file
    if not credentials_file.exists():
        print(
            f"No se encontró '{credentials_file}'. Descárgalo desde Google Cloud "
            "Console (ver README, sección de credenciales de Google) y colócalo "
            "en esta carpeta antes de ejecutar este script.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    flow = InstalledAppFlow.from_client_secrets_file(str(credentials_file), SETTINGS.SCOPES)
    # access_type=offline pide un refresh_token; prompt=consent obliga a
    # Google a devolverlo siempre, incluso si esta app ya se autorizó antes.
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")

    if not creds.refresh_token:
        print(
            "Google no devolvió un refresh_token. Revoca el acceso de esta app en "
            "https://myaccount.google.com/permissions y vuelve a ejecutar este script.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    print("\nCopia estas variables de entorno en tu proyecto de Vercel:\n")
    print(f"GOOGLE_CLIENT_ID={creds.client_id}")
    print(f"GOOGLE_CLIENT_SECRET={creds.client_secret}")
    print(f"GOOGLE_REFRESH_TOKEN={creds.refresh_token}")
    print()


if __name__ == "__main__":
    main()
