"""Google Drive + Docs API — OAuth token storage and resume document creation."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse, urlunparse

log = logging.getLogger("resumeforge.google_docs")


def _allow_insecure_localhost_oauth(settings: Any) -> None:
    """
    oauthlib rejects http:// by default. Local dev uses http://localhost — allow it only then.
    Do not set for production HTTPS redirects.
    """
    uri = (getattr(settings, "google_oauth_redirect_uri", None) or "").strip().lower()
    if uri.startswith("http://localhost") or uri.startswith("http://127.0.0.1"):
        os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")

# Docs read/write + create files the app opens (drive.file)
SCOPES = [
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive.file",
]


def _token_path(settings: Any) -> Path:
    settings.ensure_dirs()
    return settings.data_dir / "google_token.json"


def credentials_file_present(settings: Any) -> bool:
    p = Path(settings.google_credentials_path)
    return p.is_file()


def read_oauth_client_id(settings: Any) -> Optional[str]:
    """OAuth client_id from credentials.json (Web client only). None if missing or invalid."""
    path = Path(settings.google_credentials_path)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    web = data.get("web")
    if isinstance(web, dict) and web.get("client_id"):
        return str(web["client_id"])
    return None


def ensure_web_application_oauth_client(settings: Any) -> None:
    """
    Desktop ('installed') OAuth clients use different redirect rules; Google often returns
    redirect_uri_mismatch for http://localhost redirects. Require Web application JSON.
    """
    path = Path(settings.google_credentials_path)
    if not path.is_file():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        raise ValueError(f"credentials.json is not valid JSON: {e}") from e
    if "web" in data and isinstance(data["web"], dict) and data["web"].get("client_id"):
        return
    if "installed" in data:
        raise ValueError(
            'Your credentials.json is for a "Desktop" OAuth client (it contains "installed"). '
            "That type causes redirect_uri_mismatch with this app. Create a new OAuth client in "
            "Google Cloud → Credentials → Create Credentials → OAuth client ID → Application type "
            "**Web application**, add BOTH redirect URIs (localhost and 127.0.0.1), download the "
            "JSON, and replace backend/data/credentials.json ."
        )
    raise ValueError(
        'credentials.json must be a Web application client (top-level "web" key with client_id). '
        "Download the JSON again from Google Cloud for a Web client."
    )


def load_credentials(settings: Any) -> Optional[Any]:
    """Load saved OAuth token; refresh if expired."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
    except ModuleNotFoundError as e:
        log.warning("Google API libraries not installed: %s", e)
        return None

    path = _token_path(settings)
    if not path.is_file():
        return None
    try:
        creds = Credentials.from_authorized_user_file(str(path), SCOPES)
    except Exception as e:
        log.warning("Failed to load Google token: %s", e)
        return None
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                save_credentials(creds, settings)
            except Exception as e:
                log.warning("Google token refresh failed: %s", e)
                return None
        else:
            return None
    return creds


def save_credentials(creds: Any, settings: Any) -> None:
    path = _token_path(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(creds.to_json(), encoding="utf-8")


def build_flow(settings: Any, *, code_verifier: Optional[str] = None) -> Any:
    """
    Create a Google OAuth Flow.

    For the authorization step, omit ``code_verifier`` so :meth:`Flow.authorization_url`
    can auto-generate PKCE values.

    For the token exchange, pass the **same** verifier produced during authorization.
    ``google_auth_oauthlib`` embeds a ``code_challenge`` in the auth URL; Google's token
    endpoint requires the matching ``code_verifier``. A fresh Flow has no verifier, which
    causes ``(invalid_grant) Missing code verifier``.
    """
    try:
        from google_auth_oauthlib.flow import Flow
    except ModuleNotFoundError as e:
        raise ModuleNotFoundError(
            "Install google-api-python-client, google-auth-oauthlib, and google-auth-httplib2 "
            f"(see requirements.txt). Original error: {e}"
        ) from e

    _allow_insecure_localhost_oauth(settings)

    if not credentials_file_present(settings):
        raise FileNotFoundError("Google OAuth client file missing (credentials.json)")
    ensure_web_application_oauth_client(settings)
    flow_kwargs: dict[str, Any] = {
        "redirect_uri": settings.google_oauth_redirect_uri,
    }
    if code_verifier is not None:
        flow_kwargs["code_verifier"] = code_verifier
    return Flow.from_client_secrets_file(
        str(settings.google_credentials_path),
        scopes=SCOPES,
        **flow_kwargs,
    )


def get_authorization_url(settings: Any, state: str) -> tuple[str, str]:
    """
    Build the Google consent URL and return ``(url, code_verifier)``.

    The verifier must be stored server-side (e.g. keyed by OAuth ``state``) and supplied
    again in :func:`exchange_code_for_credentials` on redirect.
    """
    flow = build_flow(settings)
    # Google requires lowercase string "true"|"false" in the query string, not Python True (becomes "True").
    url, _ = flow.authorization_url(
        access_type="offline",
        prompt="consent",
        include_granted_scopes="true",
        state=state,
    )
    verifier = getattr(flow, "code_verifier", None)
    if not verifier:
        raise RuntimeError(
            "Google OAuth Flow did not set code_verifier after authorization_url (PKCE required)."
        )
    return url, verifier


def _redirect_base_from_url(full_url: str) -> str:
    """Scheme + host + path only (no query), normalized trailing slash."""
    u = urlparse(full_url)
    base = urlunparse((u.scheme, u.netloc, u.path, "", "", ""))
    return base.rstrip("/")


def exchange_code_for_credentials(
    settings: Any,
    *,
    authorization_response: str,
    code_verifier: str,
) -> Any:
    """
    Exchange OAuth code using the full redirect URL Google sent the browser to.
    Using this single path avoids invalid_grant from a failed prior token attempt
    (codes are often single-use) and keeps redirect_uri aligned with oauthlib.

    ``code_verifier`` must be the same string returned from :func:`get_authorization_url`
    for this flow (PKCE).
    """
    if not authorization_response:
        raise ValueError("authorization_response is required")
    if not code_verifier:
        raise ValueError("code_verifier is required (PKCE)")

    configured = (settings.google_oauth_redirect_uri or "").rstrip("/")
    actual = _redirect_base_from_url(authorization_response)
    if actual != configured:
        log.warning(
            "OAuth redirect mismatch: browser landed on %r but GOOGLE_OAUTH_REDIRECT_URI is %r. "
            "They must match exactly (scheme, host, port, path). Add the browser URL to Google Cloud "
            "Authorized redirect URIs or fix .env — this commonly causes invalid_grant.",
            actual,
            configured,
        )

    flow = build_flow(settings, code_verifier=code_verifier)
    flow.fetch_token(authorization_response=authorization_response)
    return flow.credentials


def create_document_with_body(
    creds: Any,
    document_title: str,
    body_text: str,
) -> tuple[str, str]:
    """
    Create a new Google Doc, insert body text at index 1, make link shareable (reader).
    Returns (document_id, web_view_link).
    """
    from googleapiclient.discovery import build

    drive = build("drive", "v3", credentials=creds, cache_discovery=False)
    docs = build("docs", "v1", credentials=creds, cache_discovery=False)

    file_meta = {
        "name": document_title,
        "mimeType": "application/vnd.google-apps.document",
    }
    created = (
        drive.files()
        .create(body=file_meta, fields="id")
        .execute()
    )
    doc_id = created["id"]

    if body_text:
        docs.documents().batchUpdate(
            documentId=doc_id,
            body={
                "requests": [
                    {"insertText": {"location": {"index": 1}, "text": body_text}},
                ]
            },
        ).execute()

    try:
        drive.permissions().create(
            fileId=doc_id,
            body={"type": "anyone", "role": "reader"},
            fields="id",
        ).execute()
    except Exception as e:
        log.warning("Could not set anyone reader permission (doc still private): %s", e)

    meta = drive.files().get(fileId=doc_id, fields="webViewLink").execute()
    link = meta.get("webViewLink") or f"https://docs.google.com/document/d/{doc_id}/edit"
    return doc_id, link


def upload_docx_as_google_doc(
    creds: Any,
    document_title: str,
    docx_bytes: bytes,
) -> tuple[str, str]:
    """
    Upload a .docx file to Google Drive with auto-conversion to Google Docs format.
    Preserves formatting (fonts, bold, tables, bullet lists) from the Word document.
    Returns (document_id, web_view_link).
    """
    from io import BytesIO

    from googleapiclient.discovery import build
    from googleapiclient.http import MediaIoBaseUpload

    drive = build("drive", "v3", credentials=creds, cache_discovery=False)

    file_meta = {
        "name": document_title,
        "mimeType": "application/vnd.google-apps.document",  # triggers conversion
    }
    media = MediaIoBaseUpload(
        BytesIO(docx_bytes),
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        resumable=True,
    )
    created = (
        drive.files()
        .create(body=file_meta, media_body=media, fields="id")
        .execute()
    )
    doc_id = created["id"]

    try:
        drive.permissions().create(
            fileId=doc_id,
            body={"type": "anyone", "role": "reader"},
            fields="id",
        ).execute()
    except Exception as e:
        log.warning("Could not set anyone reader permission (doc still private): %s", e)

    meta = drive.files().get(fileId=doc_id, fields="webViewLink").execute()
    link = meta.get("webViewLink") or f"https://docs.google.com/document/d/{doc_id}/edit"
    return doc_id, link
