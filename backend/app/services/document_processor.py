from __future__ import annotations

import io
import re
import zlib
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.services.ai_healthcare import extract_entities


class StructuredMedicationItem(BaseModel):
    medicine_name: Optional[str] = None
    strength: Optional[str] = None
    dosage: Optional[str] = None
    frequency: Optional[str] = None
    duration: Optional[str] = None
    timing: Optional[str] = None
    instructions: Optional[str] = None
    review_required: bool = True


class StructuredDocumentData(BaseModel):
    document_type: str = "unknown"
    clinician_name: Optional[str] = None
    prescription_date: Optional[str] = None
    follow_up_date: Optional[str] = None
    conditions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    medications: list[StructuredMedicationItem] = Field(default_factory=list)
    raw_text_available: bool = False
    extraction_method: str = "none"
    ocr_available: bool = False
    review_required: bool = True
    notes: list[str] = Field(default_factory=list)


_DOC_TYPE_KEYWORDS = {
    "prescription": ("rx", "tab ", "cap ", "tablet", "capsule", "dosage", "twice daily", "after food", "morning", "night"),
    "discharge_summary": ("discharge summary", "admitted", "discharged", "hospital course", "date of discharge"),
    "lab_report": ("hemoglobin", "wbc", "platelet", "cholesterol", "hba1c", "glucose", "reference range", "laboratory"),
    "diagnostic_report": ("x-ray", "ultrasound", "mri", "ct scan", "ecg", "impression", "radiology"),
}

_FREQ_PATTERN = re.compile(
    r"\b(once daily|twice daily|thrice daily|three times a day|two times a day|every \d+ hours|od|bd|tds|qid|hs|sos|as needed)\b",
    re.I,
)
_TIMING_PATTERN = re.compile(
    r"\b(after food|before food|with food|after meals|before meals|empty stomach|at bedtime|morning|evening|night)\b",
    re.I,
)
_DURATION_PATTERN = re.compile(r"\b(?:for\s+)?\d+\s*(?:day|days|week|weeks|month|months)\b", re.I)
_STRENGTH_PATTERN = re.compile(r"\b(\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu))\b", re.I)
_DATE_PATTERN = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4})\b")
_CLINICIAN_PATTERN = re.compile(r"(?:Dr\.?\s+[A-Z][A-Za-z.\s]{2,40})")
_FOLLOWUP_PATTERN = re.compile(
    r"(?:follow[\s-]*up|review\s+(?:after|on))[:\s]*([^\n.]{3,60})",
    re.I,
)
_WARNING_PATTERN = re.compile(
    r"(?:warning|caution|avoid|do not|allergy|allergic)[:\s]*([^\n.]{3,120})",
    re.I,
)

_COMMON_MEDICINES = (
    "paracetamol", "acetaminophen", "amoxicillin", "azithromycin", "metformin",
    "ibuprofen", "omeprazole", "pantoprazole", "cetirizine", "amlodipine",
    "losartan", "atorvastatin", "aspirin", "levothyroxine", "ors",
    "vitamin d", "vitamin b12", "iron", "folic acid", "salbutamol",
)


def detect_ocr_available() -> bool:
    try:
        import pytesseract  # noqa: F401
        return True
    except Exception:
        return False


def _pure_python_pdf_text(content: bytes) -> str:
    """Best-effort pure-Python extraction for simple uncompressed or FlateDecode PDFs."""
    chunks: list[str] = []
    # Check FlateDecode streams
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", content, re.S):
        raw = match.group(1)
        data = raw
        try:
            data = zlib.decompress(raw)
        except Exception:
            pass
        text_matches = re.findall(rb"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj", data)
        for tm in text_matches:
            try:
                decoded = tm.decode("latin-1", errors="ignore")
                decoded = decoded.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
                if decoded.strip():
                    chunks.append(decoded.strip())
            except Exception:
                continue
        # TJ arrays
        for arr in re.findall(rb"\[(.*?)\]\s*TJ", data, re.S):
            parts = re.findall(rb"\(([^()\\]*(?:\\.[^()\\]*)*)\)", arr)
            line = "".join(
                p.decode("latin-1", errors="ignore").replace(r"\(", "(").replace(r"\)", ")")
                for p in parts
            ).strip()
            if line:
                chunks.append(line)
    return "\n".join(chunks).strip()


def extract_text_from_file(content: bytes, content_type: str, filename: str = "") -> tuple[str, str, bool]:
    """Return (extracted_text, extraction_method, ocr_used)."""
    if content_type == "text/plain" or filename.lower().endswith(".txt"):
        return content.decode("utf-8", errors="ignore").strip(), "plain_text", False

    if content_type == "application/pdf" or filename.lower().endswith(".pdf"):
        # Try pypdf first if installed
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(content))
            pages_text = [page.extract_text() or "" for page in reader.pages]
            joined = "\n".join(p.strip() for p in pages_text if p.strip()).strip()
            if joined:
                return joined, "pypdf", False
        except Exception:
            pass

        # Pure-Python fallback for embedded text streams
        fallback_text = _pure_python_pdf_text(content)
        if fallback_text:
            return fallback_text, "pdf_stream_fallback", False

        # Optional PyMuPDF + Tesseract OCR for scanned PDFs
        try:
            import fitz  # PyMuPDF
            import pytesseract
            from PIL import Image

            doc = fitz.open(stream=content, filetype="pdf")
            ocr_pages: list[str] = []
            for page in doc:
                pix = page.get_pixmap(dpi=180)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                ocr_pages.append(pytesseract.image_to_string(img))
            joined = "\n".join(p.strip() for p in ocr_pages if p.strip()).strip()
            if joined:
                return joined, "pymupdf_tesseract_ocr", True
        except Exception:
            pass

        return "", "pdf_no_text_detected", False

    if content_type in {"image/jpeg", "image/png", "image/webp"}:
        try:
            import pytesseract
            from PIL import Image

            image = Image.open(io.BytesIO(content))
            text = (pytesseract.image_to_string(image) or "").strip()
            if text:
                return text, "tesseract_ocr", True
        except Exception:
            pass
        return "", "ocr_unavailable", False

    return "", "unsupported_format", False


def identify_document_type(text: str, fallback_type: str = "medical_document") -> str:
    lowered = text.lower()
    if not lowered.strip():
        return fallback_type
    best_type = fallback_type
    best_score = 0
    for doc_type, keywords in _DOC_TYPE_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in lowered)
        if score > best_score:
            best_score = score
            best_type = doc_type
    return best_type


def extract_structured_data(
    text: str,
    fallback_type: str = "prescription",
    extraction_method: str = "manual_text",
) -> StructuredDocumentData:
    ocr_avail = detect_ocr_available()
    cleaned = (text or "").strip()
    if not cleaned:
        return StructuredDocumentData(
            document_type=fallback_type,
            raw_text_available=False,
            extraction_method=extraction_method,
            ocr_available=ocr_avail,
            review_required=True,
            notes=[
                "No embedded text could be extracted automatically. "
                "Please enter or verify the details manually alongside the original file."
            ],
        )

    doc_type = identify_document_type(cleaned, fallback_type)
    clinician_match = _CLINICIAN_PATTERN.search(cleaned)
    dates = _DATE_PATTERN.findall(cleaned)
    followup_match = _FOLLOWUP_PATTERN.search(cleaned)
    warnings = [m.strip() for m in _WARNING_PATTERN.findall(cleaned) if m.strip()]

    medications: list[StructuredMedicationItem] = []
    for line in cleaned.splitlines():
        line_clean = line.strip()
        if not line_clean:
            continue
        low = line_clean.lower()
        found_med = next((m for m in _COMMON_MEDICINES if re.search(rf"\b{re.escape(m)}\b", low)), None)
        if found_med:
            strength_match = _STRENGTH_PATTERN.search(line_clean)
            freq_match = _FREQ_PATTERN.search(line_clean)
            timing_match = _TIMING_PATTERN.search(line_clean)
            dur_match = _DURATION_PATTERN.search(line_clean)
            medications.append(
                StructuredMedicationItem(
                    medicine_name=found_med.title(),
                    strength=strength_match.group(1) if strength_match else None,
                    dosage=strength_match.group(1) if strength_match else None,
                    frequency=freq_match.group(1) if freq_match else None,
                    duration=dur_match.group(0) if dur_match else None,
                    timing=timing_match.group(1) if timing_match else None,
                    instructions=line_clean[:300],
                    review_required=True,
                )
            )

    # Pull explicitly mentioned conditions via existing helper
    entities = extract_entities(cleaned)
    conditions = sorted({
        str(e["value"]).capitalize()
        for e in entities
        if e.get("entity_type") == "symptom"
    })

    notes: list[str] = [
        "Fields not explicitly found in the source text are left blank for review. "
        "Do not assume missing dosages or instructions."
    ]
    if not medications and doc_type == "prescription":
        notes.append("No recognized medication names were automatically detected; please add them manually.")

    return StructuredDocumentData(
        document_type=doc_type,
        clinician_name=clinician_match.group(0).strip() if clinician_match else None,
        prescription_date=dates[0] if dates else None,
        follow_up_date=followup_match.group(1).strip() if followup_match else None,
        conditions=conditions,
        warnings=warnings[:10],
        medications=medications,
        raw_text_available=True,
        extraction_method=extraction_method,
        ocr_available=ocr_avail,
        review_required=True,
        notes=notes,
    )
