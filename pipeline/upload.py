"""Upload today's video as PRIVATE (YouTube) and UNPUBLISHED (Facebook Page) for review.

Set PUBLISH_MODE=public in the workflow env later to post publicly.
Each platform is skipped if its secrets are missing.
"""
import datetime as dt, json, os, sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / (os.getenv("SHORTS_OUTPUT_DIR") or f"out/{dt.date.today().isoformat()}")
PUBLIC = os.getenv("PUBLISH_MODE", "draft") == "public"
meta = json.loads((OUT / "meta.json").read_text("utf-8"))
video = OUT / "final.mp4"
ok = True


def youtube():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    creds = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"],
                        client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
                        token_uri="https://oauth2.googleapis.com/token",
                        scopes=["https://www.googleapis.com/auth/youtube.upload"])
    yt = build("youtube", "v3", credentials=creds)
    body = {"snippet": {"title": meta["title"], "description": meta["description"], "tags": meta["tags"],
                        "categoryId": "1", "defaultLanguage": "tl"},
            "status": {"privacyStatus": "public" if PUBLIC else "private", "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": True}}
    r = yt.videos().insert(part="snippet,status", body=body,
                           media_body=MediaFileUpload(str(video), resumable=True)).execute()
    print("YouTube:", "https://youtu.be/" + r["id"], "(public)" if PUBLIC else "(private)")


def facebook():
    page, token = os.environ["FB_PAGE_ID"], os.environ["FB_PAGE_TOKEN"]
    with open(video, "rb") as f:
        r = requests.post(f"https://graph-video.facebook.com/v21.0/{page}/videos",
                          data={"access_token": token, "title": meta["title"], "description": meta["description"],
                                "published": "true" if PUBLIC else "false"},
                          files={"source": f}, timeout=600)
    r.raise_for_status()
    print("Facebook video id:", r.json().get("id"), "(published)" if PUBLIC else "(unpublished draft)")


for name, fn, keys in [("YouTube", youtube, ["YT_REFRESH_TOKEN", "YT_CLIENT_ID", "YT_CLIENT_SECRET"]),
                       ("Facebook", facebook, ["FB_PAGE_ID", "FB_PAGE_TOKEN"])]:
    if not all(os.getenv(k) for k in keys):
        print(f"{name}: secrets not set, skipping")
        continue
    try:
        fn()
    except Exception as e:
        ok = False
        print(f"{name} upload failed: {e}", file=sys.stderr)

sys.exit(0 if ok else 1)
