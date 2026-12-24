"""Official YouTube Data API v3 uploader with OAuth2 token caching and ToS synthetic-media disclosure."""

import logging
import os
import time
from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

logger = logging.getLogger("yaadein")

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
BASE_DIR = Path(__file__).parent
CLIENT_SECRETS = BASE_DIR / "client_secrets.json"
TOKEN_FILE = BASE_DIR / "token.json"


def _get_youtube_service(interactive: bool = False):
    """Authenticate via OAuth2 and return a YouTube Data API v3 client."""
    if not CLIENT_SECRETS.exists():
        raise FileNotFoundError(
            f"Missing {CLIENT_SECRETS}. Download your OAuth 2.0 Desktop client JSON from Google Cloud Console."
        )

    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except RefreshError as exc:
                if not interactive:
                    raise RuntimeError(
                        "YouTube OAuth token expired or revoked (7-day expiry if Google Cloud app is in 'Testing' mode). "
                        "Run `python youtube_uploader.py --auth` once interactively to re-authorize, and publish the "
                        "OAuth consent screen to 'In production' in Google Cloud Console to prevent expiry."
                    ) from exc
                flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS), SCOPES)
                creds = flow.run_local_server(port=0)
        else:
            if not interactive:
                raise RuntimeError(
                    "Missing valid YouTube OAuth token. Run `python youtube_uploader.py --auth` once interactively."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")

    return build("youtube", "v3", credentials=creds)


def _verify_channel(youtube) -> None:
    """Confirm the authenticated channel matches EXPECTED_CHANNEL_NAME (e.g. YADEEIN)."""
    expected = os.getenv("EXPECTED_CHANNEL_NAME", "").strip().lower()
    last_err = None
    for attempt in range(1, 4):
        try:
            resp = youtube.channels().list(part="snippet", mine=True).execute()
            break
        except (TimeoutError, OSError) as exc:
            last_err = exc
            logger.warning("Channel verify attempt %d/3 failed (%s); retrying...", attempt, exc)
            time.sleep(5 * attempt)
    else:
        raise last_err
    items = resp.get("items", [])
    if not items:
        raise RuntimeError("No YouTube channel found on this OAuth token.")
    title = items[0]["snippet"]["title"]
    channel_id = items[0]["id"]
    print(f"Authenticated YouTube channel: {title} ({channel_id})")
    if expected and expected not in title.lower():
        raise RuntimeError(
            f"Wrong YouTube channel selected ('{title}'). Expected '{expected}'. "
            "Delete token.json and re-run to select the YADEEIN Brand Account."
        )


def upload_video(
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    category_id: str = "27",
    publish_at_iso: str | None = None,
) -> str:
    """Upload a video to YouTube and return the uploaded video ID.

    If `publish_at_iso` is provided (RFC 3339 / ISO-8601 UTC, e.g. '2026-12-21T02:30:00Z'),
    YouTube itself will publish the video automatically at that exact time — even when your laptop is OFF.
    """
    privacy = "private" if publish_at_iso else os.getenv("YOUTUBE_PRIVACY", "private").lower()
    synthetic = os.getenv("CONTAINS_SYNTHETIC_MEDIA", "true").lower() == "true"

    youtube = _get_youtube_service()
    _verify_channel(youtube)
    status_body: dict = {
        "privacyStatus": privacy,
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": synthetic,
    }
    if publish_at_iso:
        status_body["publishAt"] = publish_at_iso

    locations = [
        ("Delhi, India", 28.7041, 77.1025),
        ("New Delhi, India", 28.6139, 77.2090),
        ("Old Delhi, India", 28.6562, 77.2410),
    ]
    location_desc, lat, lon = locations[sum(ord(ch) for ch in title) % len(locations)]

    safe_title = title.replace("->", "→").replace("<", "‹").replace(">", "›")[:100]
    safe_description = description.replace("->", "→").replace("<-", "←").replace("<", "‹").replace(">", "›")[:4900]

    body = {
        "snippet": {
            "title": safe_title,
            "description": safe_description,
            "tags": tags,
            "categoryId": category_id,
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": status_body,
        "recordingDetails": {
            "locationDescription": location_desc,
            "location": {
                "latitude": lat,
                "longitude": lon,
                "altitude": 0.0,
            },
        },
    }

    media = MediaFileUpload(str(video_path), chunksize=4 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status,recordingDetails", body=body, media_body=media)

    response = None
    retries = 0
    while response is None:
        try:
            status, response = request.next_chunk()
            retries = 0
            if status:
                pct = int(status.progress() * 100)
                logger.info("Upload progress: %d%%", pct)
                print(f"Upload progress: {pct}%")
        except (TimeoutError, OSError) as exc:
            retries += 1
            if retries > 3:
                raise
            logger.warning("Upload chunk attempt %d/3 failed (%s); retrying...", retries, exc)
            time.sleep(5 * retries)

    video_id = response["id"]
    logger.info("Uploaded successfully! Video ID: %s (privacy=%s)", video_id, privacy)
    print(f"Uploaded successfully! Video ID: {video_id} (privacy={privacy})")
    return video_id


def set_thumbnail(video_id: str, thumbnail_path: Path) -> bool:
    """Attach a custom 1280x720 JPG/PNG thumbnail to an uploaded YouTube video."""
    if not thumbnail_path.exists():
        logger.warning("Thumbnail file not found: %s", thumbnail_path)
        return False
    try:
        youtube = _get_youtube_service()
        media = MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg", resumable=False)
        youtube.thumbnails().set(videoId=video_id, media_body=media).execute()
        logger.info("Custom thumbnail set for video %s (%s)", video_id, thumbnail_path.name)
        print(f"Custom thumbnail attached to {video_id}!")
        return True
    except Exception as exc:
        logger.warning(
            "Could not attach custom thumbnail to %s (%s). "
            "Note: YouTube requires phone verification in Studio > Settings > Feature eligibility.",
            video_id,
            exc,
        )
        return False


if __name__ == "__main__":
    import argparse
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
    parser = argparse.ArgumentParser(description="YouTube OAuth helper for Yaadein")
    parser.add_argument("--auth", action="store_true", help="Interactively re-authorize YouTube OAuth token")
    args = parser.parse_args()
    if args.auth:
        yt = _get_youtube_service(interactive=True)
        _verify_channel(yt)
        print("Re-authorization complete and saved to token.json.")
    else:
        yt = _get_youtube_service(interactive=False)
        _verify_channel(yt)
        print("OAuth token is valid.")
