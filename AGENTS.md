# EduZonr Automation — AGENTS.md

Channel: **EduZonr** (`UCTDF99tgsJyhnedBZnFsSLQ`) · English-only · No burned-in subtitles · 100% animated VFX slides.

## Hard Rules
1. Never claim to have seen a video or metric you could not open.
2. Copy the *method* (pacing, structure, layout logic), never footage, script, music, voice, characters, logo, or thumbnail art from references.
3. Every video needs a distinct topic (never repeat IDs in `state.json` / `history.db`), an original script, and its own scene plan.
4. Use only assets owned, generated, or licensed (logged in `assets/licences.csv`).
5. Verify factual claims against at least two sources; drop unverifiable claims.
6. Keep secrets in `.env` and `secrets/`, both git-ignored. Always upload with explicit `privacyStatus` (default `private`), `selfDeclaredMadeForKids`, and `containsSyntheticMedia`.
7. Check current official API and model documentation before coding against them.
8. QA Gate: Never upload a video that fails checks (black frames, silence, wrong duration, missing source/licence).
9. Max 2 style/script variable changes per week, logged in `experiments.csv`.
10. Respect spend caps (`$0` / free-tier default for EduZonr unless explicitly raised in config).
