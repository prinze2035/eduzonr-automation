"""Automatic YouTube SEO hashtag & tag optimizer for YADEEIN.

Important YouTube Policy Protection:
- Putting more than 15 hashtags causes YouTube to IGNORE ALL hashtags on the video
  (and excessive hashtag stuffing can trigger spam penalties).
- Therefore, this module automatically generates **12–15 highly relevant #hashtags**
  for the description (max safe limit!) AND packs YouTube's **tags** field up to
  ~480 characters (hard API limit: 500 chars) with Hindi, Hinglish, English, and
  location/search-intent keywords so videos rank cleanly without spam risk.
"""

import re

CATEGORY_KEYWORDS = {
    "aviation": [
        "aviation", "aviationsecrets", "pilots", "airplane", "flightfacts",
        "insideaviation", "aircraft", "airport", "dgca", "aviationhindi",
        "howplanesfly", "cockpit", "flightsafety", "airlinetips",
    ],
    "india mysteries": [
        "indianhistory", "untoldindia", "indiamysteries", "ancientindia",
        "incredibleindia", "bharat", "heritageindia", "historyhindi",
        "indianscience", "mysteryhindi", "amazingindia", "discoverindia",
    ],
    "hidden history": [
        "indianhistory", "hiddenhistory", "ancientindia", "worldhistory",
        "historyhindi", "untoldstory", "nalanda", "historyfacts",
        "incredibleindia", "historicalfacts", "bharat",
    ],
    "psychology": [
        "psychology", "psychologyfacts", "humanmind", "minddecoded",
        "brainhacks", "mentalhealth", "psychologyhindi", "behavior",
        "selfimprovement", "habits", "mindset", "humanbehavior",
    ],
    "myth vs reality": [
        "mythvsreality", "factcheck", "sciencefacts", "busted",
        "realtruth", "didyouknow", "hindifacts", "mythbuster",
        "knowledgehindi", "truthrevealed",
    ],
    "science": [
        "science", "sciencefacts", "sciencehindi", "hiddenscience",
        "howitworks", "physics", "naturefacts", "curiosity",
        "educationhindi", "learnhindi", "dailyfacts",
    ],
    "hidden science": [
        "hiddenscience", "sciencefacts", "howtheworldworks", "geopolitics",
        "educationhindi", "knowledge", "worldfacts", "amazingfacts",
        "sciencehindi", "curiosity",
    ],
    "space": [
        "space", "spacefacts", "nasa", "isro", "universe",
        "cosmictruths", "astronomy", "spacehindi", "cosmos",
        "galaxy", "solarsystem", "sciencehindi",
    ],
    "technology": [
        "technology", "techfacts", "techhindi", "engineering",
        "megaengineering", "howitworks", "innovation", "internet",
        "futuretech", "scienceandtech", "technews",
    ],
    "storytelling": [
        "storytelling", "cinemadecoded", "moviesecrets", "moviereview",
        "bollywood", "hollywood", "filmmaking", "cinema",
        "hindistory", "documentary", "storyhindi",
    ],
    "study hacks": [
        "studyhacks", "memorytricks", "examtips", "examtricks",
        "studymotivation", "competitiveexams", "upsc", "ssc",
        "neet", "jee", "students", "shortcuts", "learnfast",
        "schoolhacks", "collegehacks", "toppertips",
    ],
    "business strategy": [
        "indianbusiness", "businessstrategy", "casestudy", "startupindia",
        "entrepreneur", "marketingstrategy", "businesstips", "money",
        "successstory", "businesshindi", "makeinindia", "growthstrategy",
    ],
    "tech tricks": [
        "techtricks", "smartphonetricks", "androidtricks", "whatsapptricks",
        "hiddenfeatures", "mobiletips", "techhindi", "usefulhacks",
        "privacytips", "dailytech", "smarttips",
    ],
    "family emotion": [
        "emotional", "familylove", "nostalgia", "memories",
        "fatherdaughter", "parents", "hearttouching", "hindistory",
        "reallife", "yaadein", "feelings",
    ],
    "what if": [
        "whatif", "reverseworld", "mindblowing", "imagination",
        "sciencefacts", "curiosity", "scifi", "thoughtexperiment",
        "spacefacts", "physics", "interestingfacts",
    ],
}

BASE_HASHTAGS = [
    "yaadein", "yadeein", "hindi", "india", "facts",
    "knowledge", "didyouknow", "hindifacts", "documentary",
    "interestingfacts", "educational", "indianyoutube",
]

BASE_TAGS = [
    "yaadein", "yadeein", "hindi documentary", "english subtitles",
    "india", "indian facts", "hindi facts", "did you know",
    "educational hindi", "knowledge hindi", "how things work",
    "interesting facts hindi", "amazing facts",
]


def _clean_tag(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9\u0900-\u097F ]+", "", text).strip().lower()


def _clean_hashtag(text: str) -> str:
    tag = re.sub(r"[^a-zA-Z0-9]+", "", text).lower()
    return tag if len(tag) >= 3 else ""


STOP_WORDS = {
    "the", "and", "for", "that", "this", "with", "from", "have", "your", "about",
    "what", "when", "where", "which", "would", "could", "should", "their", "there",
    "been", "were", "they", "them", "into", "more", "just", "than", "then", "also",
    "very", "only", "even", "most", "some", "many", "much", "make", "like", "know",
    "every", "never", "always", "here", "does", "didn", "dont", "cant", "will", "just",
    "welcome", "yaadein", "chapter", "quick", "question", "comment", "below", "subscribe",
    "episode", "today", "video", "short", "shorts", "watch", "share", "really", "actually",
}


def _extract_script_keywords(topic: dict) -> list[str]:
    """Extract specific, meaningful search keywords straight from the video's own script."""
    corpus = " ".join([
        topic.get("series", ""),
        topic.get("thumbnail_text", ""),
        " ".join((topic.get("lines_en") or [])[:4]),
    ])
    words = re.findall(r"[A-Za-z]{4,}", corpus)
    freq: dict[str, int] = {}
    for w in words:
        lw = w.lower()
        if lw not in STOP_WORDS:
            freq[lw] = freq.get(lw, 0) + 1
    ranked = sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))
    return [w for w, _ in ranked[:12]]


def build_seo_metadata(topic: dict, mode: str = "short") -> tuple[str, list[str]]:
    """Return (hashtag_block_max_15, tags_list_under_480_chars) strictly matched to THIS video."""
    cat_key = topic.get("category", "").strip().lower()
    cat_words = CATEGORY_KEYWORDS.get(cat_key, [])
    script_words = _extract_script_keywords(topic)

    # 1. Build up to 15 strictly relevant #hashtags (never random, never >15!)
    hashtags: list[str] = []
    seen_h: set[str] = set()

    def add_h(raw: str) -> None:
        if len(hashtags) >= 15:
            return
        h = _clean_hashtag(raw)
        if h and h not in seen_h:
            seen_h.add(h)
            hashtags.append(f"#{h}")

    if mode == "short":
        add_h("shorts")
        add_h("viral")
        add_h("aivideo")
        add_h("trending")
    else:
        add_h("viral")
        add_h("aivideo")
        add_h("documentary")
    add_h("yaadein")
    # Priority 1: hand-crafted / episode-specific tags
    for t in topic.get("tags", []):
        add_h(t)
    # Priority 2: exact words extracted from THIS video's own script/title
    for sw in script_words:
        add_h(sw)
    # Priority 3: high-volume category-matched tags
    for w in cat_words:
        add_h(w)
    # Priority 4: only fill remaining slots with core channel tags
    for b in BASE_HASHTAGS:
        add_h(b)

    hashtag_line = " ".join(hashtags[:15])

    # 2. Build rich YouTube `tags` list up to 480 chars (hard YouTube API cap: 500 chars)
    tags: list[str] = []
    seen_t: set[str] = set()
    total_len = 0

    def add_t(raw: str) -> None:
        nonlocal total_len
        t = _clean_tag(raw)
        if not t or len(t) < 2 or len(t) > 50 or t in seen_t:
            return
        # YouTube counts quotes around multi-word tags toward the 500-char cap!
        counted_len = len(t) + (2 if " " in t else 0) + (1 if tags else 0)
        if total_len + counted_len > 380:
            return
        seen_t.add(t)
        tags.append(t)
        total_len += counted_len

    for t in topic.get("tags", []):
        add_t(t)
    add_t(topic.get("series", ""))
    add_t(topic.get("category", ""))
    for w in cat_words:
        add_t(w)
    if mode == "short":
        add_t("shorts")
        add_t("youtube shorts")
        add_t("hindi shorts")
    else:
        add_t("hindi documentary")
        add_t("long video hindi")
    for b in BASE_TAGS:
        add_t(b)
    # Location keywords for regional search reach (Delhi, New Delhi, Old Delhi)
    for loc in ("delhi", "new delhi", "old delhi", "india", "hindi global"):
        add_t(loc)

    return hashtag_line, tags
