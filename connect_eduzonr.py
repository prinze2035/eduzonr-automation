"""One-click OAuth & secret-prep helper for EduZonr.

1. Auto-detects the latest `client_secret*.json` in Downloads (if not already in eduzonr-automation/).
2. Opens browser to authorize EduZonr and saves BOTH:
   - `token.json`         (scopes: youtube.upload, youtube.readonly)
   - `comment_token.json` (scope:  youtube.force-ssl)
3. Ensures `.env` exists (never overwritten if already present).
4. Prints exact next steps to paste GitHub Secrets into prinze2035/eduzonr-automation.
"""

import shutil
import sys
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

ROOT = Path(__file__).parent
CLIENT_SECRETS = ROOT / "client_secrets.json"
TOKEN_FILE = ROOT / "token.json"
COMMENT_TOKEN_FILE = ROOT / "comment_token.json"
ENV_FILE = ROOT / ".env"

UPLOAD_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
COMMENT_SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]


def _locate_client_secrets() -> bool:
    if CLIENT_SECRETS.exists():
        print(f"[OK] Found {CLIENT_SECRETS}")
        return True
    downloads = Path.home() / "Downloads"
    matches = sorted(downloads.glob("client_secret*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if matches:
        shutil.copy2(matches[0], CLIENT_SECRETS)
        print(f"[OK] Copied {matches[0].name} -> {CLIENT_SECRETS}")
        return True
    print("[ACTION NEEDED] No client_secret*.json found in Downloads or eduzonr-automation/.")
    print("Download your Desktop App OAuth JSON from Google Cloud Console (prinze2035@gmail.com),")
    print("then re-run this script.")
    return False


def _authorize(scopes: list[str], out_path: Path, label: str) -> None:
    print(f"\n>>> Opening browser to authorize EduZonr for {label} ...")
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS), scopes)
    creds = flow.run_local_server(port=0, prompt="consent")
    out_path.write_text(creds.to_json(), encoding="utf-8")
    print(f"[OK] Saved {out_path}")


def main() -> int:
    if not _locate_client_secrets():
        return 1

    _authorize(UPLOAD_SCOPES, TOKEN_FILE, "Uploads & Channel Read (token.json)")
    _authorize(COMMENT_SCOPES, COMMENT_TOKEN_FILE, "Instant Doubt Replies (comment_token.json)")

    if not ENV_FILE.exists():
        ENV_FILE.write_text(
            "PIXABAY_API_KEY=\n"
            "PEXELS_API_KEY=\n"
            "GEMINI_API_KEY=\n"
            "GEMINI_MODEL=gemini-2.5-pro\n"
            "YOUTUBE_PRIVACY=private\n"
            "EXPECTED_CHANNEL_NAME=EduZonr\n"
            "CONTAINS_SYNTHETIC_MEDIA=true\n",
            encoding="utf-8",
        )
        print(f"[OK] Created template {ENV_FILE} — fill in your API keys.")

    print("\n=== ALL TOKENS READY! ===")
    print("Paste these 5 secrets into https://github.com/prinze2035/eduzonr-automation/settings/secrets/actions :")
    print("  - EDUZONR_CLIENT_SECRETS  (contents of client_secrets.json)")
    print("  - EDUZONR_TOKEN           (contents of token.json)")
    print("  - EDUZONR_COMMENT_TOKEN   (contents of comment_token.json)")
    print("  - EDUZONR_ENV             (contents of .env)")
    print("  - GEMINI_API_KEY          (your Gemini API key)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
