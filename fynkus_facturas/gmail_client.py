"""Cliente de Gmail: autenticación OAuth y utilidades para leer mensajes y adjuntos.

Este módulo solo LEE mensajes/adjuntos y AÑADE etiquetas. Deliberadamente no
implementa ninguna operación de borrado o modificación del contenido de los
correos (nunca se llama a `trash`, `delete` ni `batchDelete`).
"""
from __future__ import annotations

import base64
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from .config import SETTINGS

logger = logging.getLogger(__name__)

_EXTENSIONES_PDF = {".pdf"}
_EXTENSIONES_IMAGEN = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".heic", ".heif", ".bmp"}


@dataclass
class Attachment:
    message_id: str
    part_id: str
    attachment_id: Optional[str]
    filename: str
    mime_type: str
    size: int
    inline_data: Optional[bytes] = None


def tipo_adjunto(mime_type: str, filename: str) -> Optional[str]:
    """Clasifica un adjunto como 'pdf', 'imagen' o None (ni un dato ni el otro coinciden)."""
    ext = Path(filename).suffix.lower()
    mime_type = (mime_type or "").lower()
    if mime_type == "application/pdf" or ext in _EXTENSIONES_PDF:
        return "pdf"
    if mime_type.startswith("image/") or ext in _EXTENSIONES_IMAGEN:
        return "imagen"
    return None


_GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"


def get_gmail_service():
    """Construye el cliente de Gmail autenticado.

    En producción (Vercel u otro entorno serverless) las credenciales se leen
    de variables de entorno y no se toca el disco en ningún momento — el
    sistema de archivos de esas plataformas es efímero/de solo lectura, así
    que depender de `credentials.json`/`token.json` no funcionaría ahí.

    En desarrollo local, si no hay credenciales por variables de entorno, se
    usa el flujo clásico basado en archivos (`credentials.json` + `token.json`)
    para no tener que hacer el login por navegador en cada ejecución.
    """
    if SETTINGS.tiene_credenciales_por_entorno:
        creds = _credenciales_desde_entorno()
    else:
        creds = _credenciales_desde_archivos()
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def _credenciales_desde_entorno() -> Credentials:
    creds = Credentials(
        token=None,
        refresh_token=SETTINGS.google_refresh_token,
        token_uri=_GOOGLE_TOKEN_URI,
        client_id=SETTINGS.google_client_id,
        client_secret=SETTINGS.google_client_secret,
        scopes=list(SETTINGS.SCOPES),
    )
    try:
        creds.refresh(Request())
    except Exception as exc:
        raise RuntimeError(
            "No se pudo obtener un token de acceso de Gmail a partir de "
            "GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET / GOOGLE_REFRESH_TOKEN. "
            "Comprueba que las tres variables de entorno son correctas y que el "
            "refresh token no ha sido revocado (habría que generarlo de nuevo)."
        ) from exc
    return creds


def _credenciales_desde_archivos() -> Credentials:
    creds = None
    token_file = SETTINGS.gmail_token_file
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), SETTINGS.SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not SETTINGS.google_credentials_file.exists():
                raise FileNotFoundError(
                    "No se encontró el archivo de credenciales de Google en "
                    f"'{SETTINGS.google_credentials_file}', y tampoco hay credenciales "
                    "configuradas por variables de entorno (GOOGLE_CLIENT_ID / "
                    "GOOGLE_CLIENT_SECRET / GOOGLE_REFRESH_TOKEN). Consulta el README."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(SETTINGS.google_credentials_file), SETTINGS.SCOPES
            )
            creds = flow.run_local_server(port=0)
        token_file.parent.mkdir(parents=True, exist_ok=True)
        token_file.write_text(creds.to_json(), encoding="utf-8")
    return creds


def ensure_label(service, name: str) -> str:
    """Devuelve el id de una etiqueta de Gmail, creándola si no existe."""
    labels = service.users().labels().list(userId="me").execute().get("labels", [])
    for label in labels:
        if label["name"] == name:
            return label["id"]
    creado = (
        service.users()
        .labels()
        .create(
            userId="me",
            body={
                "name": name,
                "labelListVisibility": "labelShow",
                "messageListVisibility": "show",
            },
        )
        .execute()
    )
    return creado["id"]


def search_message_ids(service, query: str) -> Iterator[str]:
    page_token = None
    while True:
        resp = (
            service.users()
            .messages()
            .list(userId="me", q=query, pageToken=page_token, maxResults=500)
            .execute()
        )
        for msg in resp.get("messages", []):
            yield msg["id"]
        page_token = resp.get("nextPageToken")
        if not page_token:
            break


def get_message(service, message_id: str) -> dict:
    return service.users().messages().get(userId="me", id=message_id, format="full").execute()


def _walk_parts(parts, message_id: str) -> Iterator[Attachment]:
    for part in parts:
        filename = part.get("filename") or ""
        body = part.get("body", {}) or {}
        mime_type = part.get("mimeType", "") or ""
        if filename and (body.get("attachmentId") or body.get("data")):
            size = int(body.get("size") or 0)
            inline_data = None
            if body.get("data") and not body.get("attachmentId"):
                inline_data = base64.urlsafe_b64decode(body["data"] + "==")
                size = size or len(inline_data)
            yield Attachment(
                message_id=message_id,
                part_id=part.get("partId", ""),
                attachment_id=body.get("attachmentId"),
                filename=filename,
                mime_type=mime_type,
                size=size,
                inline_data=inline_data,
            )
        if part.get("parts"):
            yield from _walk_parts(part["parts"], message_id)


def list_attachments(message: dict) -> list[Attachment]:
    payload = message.get("payload", {}) or {}
    parts = payload.get("parts") or []
    if not parts and payload.get("filename"):
        parts = [payload]
    return list(_walk_parts(parts, message["id"]))


def download_attachment(service, attachment: Attachment) -> bytes:
    if attachment.inline_data is not None:
        return attachment.inline_data
    data = (
        service.users()
        .messages()
        .attachments()
        .get(userId="me", messageId=attachment.message_id, id=attachment.attachment_id)
        .execute()
    )
    return base64.urlsafe_b64decode(data["data"] + "==")


def add_label(service, message_id: str, label_id: str) -> None:
    service.users().messages().modify(
        userId="me", id=message_id, body={"addLabelIds": [label_id]}
    ).execute()
