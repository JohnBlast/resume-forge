"""Schemas for Google Docs export and OAuth."""

from typing import Optional

from pydantic import BaseModel, Field


class ExportToDocsResponse(BaseModel):
    doc_url: str
    document_id: str


class GoogleAuthUrlResponse(BaseModel):
    authorization_url: str
    state: str
    redirect_uri_used: str


class GoogleAuthStatusResponse(BaseModel):
    connected: bool
    credentials_file_present: bool
    oauth_redirect_uri: str = Field(
        description=(
            "Exact redirect_uri this server sends to Google — must match Google Cloud → "
            "Credentials → Web client → Authorized redirect URIs (character-for-character)."
        )
    )
    oauth_client_id: Optional[str] = Field(
        default=None,
        description="Client ID from credentials.json — must match the OAuth client you edit in Google Cloud.",
    )
