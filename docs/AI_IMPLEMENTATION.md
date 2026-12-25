# ArogyaMitra — AI & Document Processing Implementation

## Provider Abstraction

`backend/app/services/ai_healthcare.py` supports configurable providers via `AI_PROVIDER` (`auto` | `openai` | `gemini` | `local`):

- **OpenAI:** Uses `OPENAI_API_KEY` and `OPENAI_MODEL` (default `gpt-4o-mini`) for chat, translation, simplification, and medical image explanation.
- **Gemini:** Uses `GEMINI_API_KEY` and `GEMINI_MODEL` (default `gemini-2.0-flash`).
- **Local Glossary Fallback:** When external providers are unconfigured or unreachable, translation and simplification clearly label outputs as `local_glossary_fallback`.

## Safety Guardrails

- System prompt explicitly prohibits diagnosing, prescribing, or recommending dosage changes.
- Uploaded/retrieved text is wrapped inside `<source_text>` / `<medical_text>` delimiters to guard against prompt injection.
- Urgent symptom detector (`chest pain`, `trouble breathing`, `unconscious`, `heavy bleeding`, etc.) flags `urgent_flag=true` and directs users immediately to **112**.
- `preserve_medical_tokens_check()` compares numbers and negations between source and translated output and warns the user if any number is missing.
- Document extraction marks every extracted medication/entity with `review_required=True` and never fabricates missing dosages or instructions.

## Document Processing Pipeline

1. Embedded PDF text via `pypdf` when installed.
2. Pure-Python PDF text-stream fallback (`zlib` + `Tj`/`TJ` parser) when `pypdf` is not installed.
3. Optional scanned PDF/image OCR via `PyMuPDF` + `Pillow` + `pytesseract` (installed automatically in `backend/Dockerfile`).
4. Plain-text `.txt` support used in automated tests.
5. Honest fallback message when no text can be extracted so users can transcribe/verify alongside the original file.
