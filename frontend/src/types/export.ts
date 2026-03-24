export interface ExportToDocsResponse {
  doc_url: string;
  document_id: string;
}

export interface GoogleAuthUrlResponse {
  authorization_url: string;
  state: string;
  redirect_uri_used: string;
}

export interface GoogleAuthStatusResponse {
  connected: boolean;
  credentials_file_present: boolean;
  /** Copy this into Google Cloud Authorized redirect URIs (must match exactly). */
  oauth_redirect_uri: string;
  /** Must match the OAuth 2.0 Client ID row you edit in Google Cloud (not a secret). */
  oauth_client_id: string | null;
}
