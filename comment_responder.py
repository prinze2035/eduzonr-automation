"""Instant AI student-doubt responder for EduZonr using Gemini Pro API.

Features:
- Uses `GEMINI_MODEL` env var (defaults to `gemini-2.5-pro`, with safe fallback to `gemini-2.0-flash` on quota/404).
- Replies in crisp **English** by default with exact Class 9/10 exam terminology.
- Automatically switches to **Hinglish / simple Hindi** (keeping English exam terms in brackets) when a student asks in Hindi/Hinglish or requests Hindi.
- Includes compact **ASCII/Unicode flow diagrams, formula boxes, or comparison mini-tables** whenever helpful (YouTube comments are plain text only).
- Tracks replied comment IDs in `replied_comments.json` so it never double-replies.

Requires `comment_token.json` (scope: `https://www.googleapis.com/auth/youtube.force-ssl`) and `GEMINI_API_KEY`.
"""

import json
import logging
import os
import re
from pathlib import Path

import requests
from dotenv import load_dotenv
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

BASE_DIR = Path(__file__).parent
TOKEN_FILE = BASE_DIR / "comment_token.json"
REPLIED_FILE = BASE_DIR / "replied_comments.json"

SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
HINGLISH_HINTS = {
    "kya", "kaise", "kyun", "kyu", "samjhao", "samajh", "batao", "batado",
    "matlab", "hai", "hain", "mein", "nahi", "hindi", "mujhe", "iska", "uski",
}

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("eduzonr_comments")


def _detect_hindi_request(text: str) -> bool:
    if DEVANAGARI_RE.search(text):
        return True
    words = {w.strip(".,!?;:'\"()").lower() for w in text.split()}
    return len(words & HINGLISH_HINTS) >= 2 or "in hindi" in text.lower()


def _load_replied() -> set[str]:
    if REPLIED_FILE.exists():
        try:
            return set(json.loads(REPLIED_FILE.read_text(encoding="utf-8")))
        except Exception:
            return set()
    return set()


def _save_replied(ids: set[str]) -> None:
    REPLIED_FILE.write_text(json.dumps(sorted(ids), indent=2), encoding="utf-8")


def _call_gemini(prompt: str, api_key: str) -> str:
    primary = os.getenv("GEMINI_MODEL", "gemini-2.5-pro").strip() or "gemini-2.5-pro"
    candidates = [primary]
    for fb in ("gemini-2.5-flash", "gemini-2.0-flash"):
        if fb not in candidates:
            candidates.append(fb)

    last_err = ""
    for model in candidates:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        try:
            resp = requests.post(
                url,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.3, "maxOutputTokens": 450},
                },
                timeout=30,
            )
            if resp.status_code == 200:
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                if text:
                    logger.info("Generated reply using model=%s", model)
                    return text
            last_err = f"{model} HTTP {resp.status_code}: {resp.text[:160]}"
            logger.warning("Model fallback triggered: %s", last_err)
        except Exception as exc:
            last_err = f"{model} error: {exc}"
            logger.warning("Model fallback triggered: %s", last_err)
    raise RuntimeError(f"All Gemini models failed: {last_err}")


def _build_doubt_prompt(comment_text: str, video_title: str, use_hindi: bool) -> str:
    lang_rule = (
        "Reply in **clear, friendly Hinglish (simple Hindi in Roman script)** while keeping ALL exact English exam terms (e.g., Mitosis, Inertia, Nephron, W = mg) intact!"
        if use_hindi
        else "Reply in **crisp, clear, encouraging English** with exact Class 9/10 exam terminology. At the very end add one short line: '(Need this in Hindi? Just reply \"Hindi\"!)'"
    )
    return f"""You are the expert AI Science/Maths tutor for **EduZonr** (Class 9 & 10 concepts).
A student commented on the video titled: "{video_title}"

Student's comment:
\"\"\"{comment_text}\"\"\"

RULES:
- Be 100% scientifically and mathematically accurate. Double-check every formula, unit, and step.
- {lang_rule}
- If the comment is a doubt, numerical, or concept question, include a compact **plain-text flow diagram, formula box, or comparison mini-chart** using simple arrows/bars (`→`, `|`, `•`) since YouTube comments cannot render images.
- Keep the total reply concise and easy to read on a phone (under 140 words / max 900 characters).
- Never name specific boards (CBSE/ICSE). Do not use markdown tables or hashtags.
- If it's just praise ("nice video", "thanks"), give a warm 1-line reply inviting them to drop any doubt anytime.

Output ONLY the final comment reply text."""


def main() -> None:
    load_dotenv(BASE_DIR / ".env")
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        logger.info("GEMINI_API_KEY not set — skipping comment responder.")
        return
    if not TOKEN_FILE.exists():
        logger.info("comment_token.json not found — skipping comment responder.")
        return

    creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    yt = build("youtube", "v3", credentials=creds)

    me = yt.channels().list(part="id,snippet", mine=True).execute()
    items = me.get("items") or []
    if not items:
        logger.warning("No YouTube channel found for comment_token.json.")
        return
    channel_id = items[0]["id"]

    replied = _load_replied()
    threads = yt.commentThreads().list(
        part="snippet,replies",
        allThreadsRelatedToChannelId=channel_id,
        order="time",
        maxResults=25,
        textFormat="plainText",
    ).execute()

    new_replies = 0
    for item in threads.get("items", []):
        top = item["snippet"]["topLevelComment"]
        cid = top["id"]
        if cid in replied:
            continue

        snippet = top["snippet"]
        author_cid = (snippet.get("authorChannelId") or {}).get("value", "")
        if author_cid == channel_id:
            replied.add(cid)
            continue

        # Skip if channel already replied in the thread
        existing_replies = (item.get("replies") or {}).get("comments") or []
        if any(((r["snippet"].get("authorChannelId") or {}).get("value") == channel_id) for r in existing_replies):
            replied.add(cid)
            continue

        comment_text = snippet.get("textDisplay", "").strip()
        if not comment_text:
            replied.add(cid)
            continue

        video_id = snippet.get("videoId", "")
        video_title = "EduZonr Lesson"
        if video_id:
            try:
                v_resp = yt.videos().list(part="snippet", id=video_id).execute()
                if v_resp.get("items"):
                    video_title = v_resp["items"][0]["snippet"]["title"]
            except Exception:
                pass

        use_hindi = _detect_hindi_request(comment_text)
        prompt = _build_doubt_prompt(comment_text, video_title, use_hindi)
        try:
            reply_text = _call_gemini(prompt, api_key)[:950]
            yt.comments().insert(
                part="snippet",
                body={"snippet": {"parentId": cid, "textOriginal": reply_text}},
            ).execute()
            replied.add(cid)
            new_replies += 1
            logger.info("Replied to %s (hindi=%s)", cid, use_hindi)
        except Exception as exc:
            logger.warning("Failed replying to %s: %s", cid, exc)

    _save_replied(replied)
    logger.info("Done. New student doubt replies posted: %d", new_replies)


if __name__ == "__main__":
    main()
