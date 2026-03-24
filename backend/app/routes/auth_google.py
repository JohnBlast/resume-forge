"""Google OAuth — authorization URL, callback, connection status."""

from __future__ import annotations

import logging
import secrets
import time
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.config import get_settings
from app.providers import google_docs_provider as gdocs
from app.schemas.export import GoogleAuthUrlResponse, GoogleAuthStatusResponse

log = logging.getLogger("resumeforge.google_auth")

router = APIRouter(prefix="/api/auth/google", tags=["google-auth"])

# state -> (created_unix_ts, pkce_code_verifier from authorization step)
_oauth_states: dict[str, tuple[float, str]] = {}
STATE_TTL_SEC = 600.0


def _cleanup_oauth_states() -> None:
    now = time.time()
    for k in list(_oauth_states.keys()):
        ts = _oauth_states[k][0]
        if now - ts > STATE_TTL_SEC:
            del _oauth_states[k]


@router.get("", response_model=GoogleAuthUrlResponse)
async def google_auth_start():
    """Return Google OAuth URL; frontend opens it in a new tab."""
    settings = get_settings()
    if not gdocs.credentials_file_present(settings):
        raise HTTPException(
            status_code=503,
            detail=(
                "Google OAuth is not configured. Place credentials.json from Google Cloud "
                "(Web application client) in your data folder and restart the backend. "
                "See GOOGLE_DOCS_EXPORT_SETUP.md."
            ),
        )
    _cleanup_oauth_states()
    state = secrets.token_urlsafe(32)
    try:
        url, code_verifier = gdocs.get_authorization_url(settings, state)
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    _oauth_states[state] = (time.time(), code_verifier)
    return GoogleAuthUrlResponse(
        authorization_url=url,
        state=state,
        redirect_uri_used=settings.google_oauth_redirect_uri,
    )


@router.get("/callback")
async def google_auth_callback(
    request: Request,
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
):
    """OAuth redirect target; saves token and redirects to the SPA."""
    settings = get_settings()
    base = settings.google_oauth_success_redirect.split("?")[0]

    def redirect_with(query: str) -> RedirectResponse:
        return RedirectResponse(url=f"{base}?{query}", status_code=302)

    if error:
        return redirect_with(f"google_auth=error&reason={error}")
    if not code or not state:
        return redirect_with("google_auth=error&reason=missing_code_or_state")

    entry = _oauth_states.get(state)
    now = time.time()
    if entry is None or now - entry[0] > STATE_TTL_SEC:
        return redirect_with("google_auth=error&reason=invalid_or_expired_state")
    _oauth_states.pop(state, None)
    _, code_verifier = entry

    try:
        creds = gdocs.exchange_code_for_credentials(
            settings,
            authorization_response=str(request.url),
            code_verifier=code_verifier,
        )
        gdocs.save_credentials(creds, settings)
    except Exception as e:
        log.warning("Google OAuth token exchange failed: %s", e, exc_info=True)
        return redirect_with(
            f"google_auth=error&reason=exchange_failed&message={quote(str(e)[:400])}"
        )

    return RedirectResponse(url=settings.google_oauth_success_redirect, status_code=302)


@router.get("/status", response_model=GoogleAuthStatusResponse)
async def google_auth_status():
    """Whether credentials.json exists and a valid token is stored."""
    settings = get_settings()
    present = gdocs.credentials_file_present(settings)
    creds = gdocs.load_credentials(settings) if present else None
    connected = creds is not None and getattr(creds, "valid", False)
    return GoogleAuthStatusResponse(
        connected=bool(connected),
        credentials_file_present=present,
        oauth_redirect_uri=settings.google_oauth_redirect_uri,
        oauth_client_id=gdocs.read_oauth_client_id(settings),
    )


@router.post("/disconnect")
async def google_auth_disconnect():
    """Remove stored OAuth token (credentials.json is not deleted)."""
    settings = get_settings()
    path = settings.data_dir / "google_token.json"
    if path.is_file():
        path.unlink()
    return {"status": "disconnected"}
