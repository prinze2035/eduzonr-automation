# EduZonr Automation (Class 9 & 10 Concept Mastery)

Automated YouTube pipeline for **EduZonr** using:
- **Hinglish conversational narration** + **exact English exam terminology** on screen
- **3 format modes:** `analogy_explainer`, `scale_mystery`, `exam_sprint`
- **Hardened `48,000 Hz` stereo audio** (`alimiter=limit=0.95` + procedural copyright-safe transition SFX)
- **Hybrid visuals:** animated motion graphics (`stat`, `bars`, `flow`, `rule`), AI Ken Burns fallback, and orientation-matched HD stock footage
- **Separate GitHub & Google Cloud project** ready (isolated quotas from Yaadein & TimeVerseChronicles)

## Setup on New GitHub Account
1. Create a new GitHub repo (`eduzonr-automation`) under your new email ID.
2. Push this directory to `main`.
3. Add GitHub Secrets:
   - `EDUZONR_ENV` (contents of `.env`: `PIXABAY_API_KEY`, `PEXELS_API_KEY`, `GEMINI_API_KEY`, etc.)
   - `EDUZONR_CLIENT_SECRETS` (OAuth client JSON from the **new** Google Cloud project)
   - `EDUZONR_TOKEN` (authorized YouTube token JSON for EduZonr)
4. Run `python verify_pipeline.py` anytime to validate JSON schema, syntax, and audio standards.
