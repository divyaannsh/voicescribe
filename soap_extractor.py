"""
soap_extractor.py — Step 2: Transcript → Structured SOAP Note via LLaMA3

Strict no-hallucination prompt: the LLM is instructed to extract ONLY what
was explicitly stated and must cite the exact transcript span for every field.
"""

import json
import os
from typing import TypedDict

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

# ---------------------------------------------------------------------------
# Model config
# ---------------------------------------------------------------------------
PRIMARY_MODEL = "llama-3.3-70b-versatile"
FALLBACK_MODEL = "llama-3.1-8b-instant"

# ---------------------------------------------------------------------------
# The system prompt — the most important piece of the safety architecture.
# It defines what the model is ALLOWED to do (extract) vs. FORBIDDEN to do
# (infer, assume, add).
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """You are a clinical scribe assistant. Your ONLY job is to extract information that was EXPLICITLY STATED in the dictation transcript into a structured SOAP note.

STRICT RULES — read carefully:
1. Extract ONLY what the doctor actually said. Do NOT infer, assume, or add any clinical information not directly stated in the transcript.
2. Do NOT fill in "typical" or "expected" clinical details. If it was not said, it does not exist.
3. If a SOAP section has no corresponding content in the transcript, you MUST set both the field AND its source_span to exactly: "Not mentioned"
4. The source_spans MUST be verbatim quotes (exact substrings) copied directly from the transcript — not summaries, not paraphrases.
5. You MUST return ONLY valid JSON. No markdown, no code fences, no explanatory prose — just the raw JSON object.

OUTPUT FORMAT (return exactly this structure, no deviations):
{
  "subjective": "Patient-reported symptoms, complaints, history as stated",
  "objective": "Measurable findings: vitals, exam results, lab values as stated",
  "assessment": "Diagnosis or clinical impression as stated",
  "plan": "Treatment, follow-up, prescriptions as stated",
  "source_spans": {
    "subjective": "<verbatim quote from transcript that supports subjective>",
    "objective": "<verbatim quote from transcript that supports objective>",
    "assessment": "<verbatim quote from transcript that supports assessment>",
    "plan": "<verbatim quote from transcript that supports plan>"
  }
}"""

# ---------------------------------------------------------------------------
# Type definitions
# ---------------------------------------------------------------------------


class SOAPNote(TypedDict):
    subjective: str
    objective: str
    assessment: str
    plan: str
    source_spans: dict[str, str]


class ExtractionResult(TypedDict):
    soap: SOAPNote
    raw_json: str
    model_used: str
    error: str | None   # None on success; error message on failure


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------
_client = None


def _get_client() -> Groq:
    global _client
    if _client is None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "GROQ_API_KEY not found. "
                "Create a .env file with GROQ_API_KEY=your_key_here"
            )
        _client = Groq(api_key=api_key)
    return _client


# ---------------------------------------------------------------------------
# Extraction logic
# ---------------------------------------------------------------------------

def _empty_soap() -> SOAPNote:
    """Return a safe fallback SOAP note used when parsing fails."""
    return {
        "subjective": "Not mentioned",
        "objective": "Not mentioned",
        "assessment": "Not mentioned",
        "plan": "Not mentioned",
        "source_spans": {
            "subjective": "Not mentioned",
            "objective": "Not mentioned",
            "assessment": "Not mentioned",
            "plan": "Not mentioned",
        },
    }


def _parse_soap_json(raw: str) -> SOAPNote:
    """
    Parse the model's raw text output into a SOAPNote dict.
    Handles edge cases: markdown fences, leading/trailing text, missing keys.
    """
    # Strip markdown code fences if the model wrapped the JSON
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        # Remove first and last fence lines
        text = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])

    data = json.loads(text)   # raises json.JSONDecodeError on bad output

    fields = ("subjective", "objective", "assessment", "plan")
    soap: SOAPNote = {
        "subjective": data.get("subjective", "Not mentioned"),
        "objective": data.get("objective", "Not mentioned"),
        "assessment": data.get("assessment", "Not mentioned"),
        "plan": data.get("plan", "Not mentioned"),
        "source_spans": {},
    }

    spans = data.get("source_spans", {})
    soap["source_spans"] = {f: spans.get(f, "") for f in fields}

    return soap


def extract_soap(transcript: str, model: str = PRIMARY_MODEL) -> ExtractionResult:
    """
    Call LLaMA3 via Groq to extract a structured SOAP note from the transcript.

    Args:
        transcript: The raw transcribed text from Whisper.
        model: Groq model ID to use. Falls back to FALLBACK_MODEL on failure.

    Returns:
        ExtractionResult with 'soap', 'raw_json', 'model_used', and 'error'.
    """
    if not transcript or not transcript.strip():
        return {
            "soap": _empty_soap(),
            "raw_json": "{}",
            "model_used": model,
            "error": "Empty transcript — nothing to extract.",
        }

    client = _get_client()
    user_message = f"TRANSCRIPT:\n{transcript}"

    # Try primary model, then fallback
    models_to_try = [model, FALLBACK_MODEL] if model == PRIMARY_MODEL else [model]
    last_error = None

    for attempt_model in models_to_try:
        try:
            response = client.chat.completions.create(
                model=attempt_model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                temperature=0.0,    # Zero temp: we want deterministic extraction
                max_tokens=1024,
            )
            raw_json = response.choices[0].message.content or ""
            soap = _parse_soap_json(raw_json)
            return {
                "soap": soap,
                "raw_json": raw_json,
                "model_used": attempt_model,
                "error": None,
            }
        except json.JSONDecodeError as e:
            last_error = f"Model returned invalid JSON ({attempt_model}): {e}"
            # Try next model
            continue
        except Exception as e:
            last_error = f"API error ({attempt_model}): {e}"
            continue

    # All attempts failed — return safe empty note with error
    return {
        "soap": _empty_soap(),
        "raw_json": "",
        "model_used": model,
        "error": last_error or "Unknown error during extraction.",
    }


if __name__ == "__main__":
    sample = (
        "Patient is a 45-year-old male presenting with chest pain that started "
        "this morning. He describes it as a pressure sensation, about a 7 out of 10. "
        "Blood pressure was 140 over 90, heart rate 88. No fever. "
        "I'm thinking this could be angina. We'll do an EKG and start him on aspirin "
        "325 milligrams and refer him to cardiology."
    )
    result = extract_soap(sample)
    print(f"Model used: {result['model_used']}")
    print(f"Error: {result['error']}")
    print(json.dumps(result["soap"], indent=2))
