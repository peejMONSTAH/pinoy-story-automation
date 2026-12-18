"""Run ONCE on your PC to get YT_REFRESH_TOKEN.
1. Google Cloud Console -> enable "YouTube Data API v3" -> OAuth client ID (Desktop app) -> download client_secret.json here.
2. pip install google-auth-oauthlib && python pipeline/get_youtube_token.py
"""
from google_auth_oauthlib.flow import InstalledAppFlow

flow = InstalledAppFlow.from_client_secrets_file(
    "client_secret.json", ["https://www.googleapis.com/auth/youtube.upload"])
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
print("\nYT_CLIENT_ID     =", creds.client_id)
print("YT_CLIENT_SECRET =", creds.client_secret)
print("YT_REFRESH_TOKEN =", creds.refresh_token)
