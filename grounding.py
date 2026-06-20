"""
grounding.py — Step 3: Fuzzy-Match Grounding Check (the safety layer)

PURPOSE:
    LLMs can hallucinate clinical content. In medical documentation that is a
    patient-safety risk. This module verifies each SOAP field is grounded in
    the original transcript by checking whether the model's cited source_span
    matches real text in the transcript.

HOW IT WORKS (interview-ready):
    1. The LLM returns a source_span for each SOAP field — an exact quote
       from the transcript that supports that field.
    2. We first try an exact substring match (case-insensitive).
    3. If that fails, we use difflib.SequenceMatcher to compute the best
       fuzzy-match ratio between the span and every same-length sliding
       window of the transcript.
    4. If best ratio >= SIMILARITY_THRESHOLD (0.80) → VERIFIED, else UNVERIFIED.
    5. Empty / None / "Not mentioned" source_spans are always UNVERIFIED.

TRADEOFF:
    This is string-matching, not semantic matching. A paraphrased-but-accurate
    statement may get flagged UNVERIFIED (false positive). That is intentional
    — in a medical context, over-flagging is far safer than missing a hallucination.
"""

from difflib import SequenceMatcher
from typing import TypedDict

SIMILARITY_THRESHOLD = 0.80
NOT_MENTIONED = "not mentioned"


class GroundingResult(TypedDict):
    verified: bool
    score: float
    reason: str


def check_grounding(source_span: str, transcript: str) -> GroundingResult:
    """
    Verify that a source_span is grounded in the transcript.

    Returns GroundingResult with verified, score, and reason.
    """
    if not source_span or source_span.strip().lower() == NOT_MENTIONED:
        return {"verified": False, "score": 0.0, "reason": "No source span provided."}

    span = source_span.strip()
    tx = transcript.strip()

    if not tx:
        return {"verified": False, "score": 0.0, "reason": "Transcript is empty."}

    # Step 1: exact substring match
    if span.lower() in tx.lower():
        return {"verified": True, "score": 1.0, "reason": "Exact match in transcript."}

    # Step 2: sliding-window fuzzy match
    span_len = len(span)
    tx_len = len(tx)
    best_ratio = 0.0

    if span_len >= tx_len:
        best_ratio = SequenceMatcher(None, span.lower(), tx.lower()).ratio()
    else:
        step = max(1, span_len // 4)
        positions = list(range(0, tx_len - span_len + 1, step))
        last = tx_len - span_len
        if last not in positions:
            positions.append(last)
        for i in positions:
            window = tx[i : i + span_len]
            r = SequenceMatcher(None, span.lower(), window.lower()).ratio()
            if r > best_ratio:
                best_ratio = r

    if best_ratio >= SIMILARITY_THRESHOLD:
        return {
            "verified": True,
            "score": round(best_ratio, 3),
            "reason": f"Fuzzy match found (similarity={best_ratio:.0%}).",
        }
    return {
        "verified": False,
        "score": round(best_ratio, 3),
        "reason": (
            f"Best match was only {best_ratio:.0%} "
            f"(threshold={SIMILARITY_THRESHOLD:.0%}). "
            "Span could not be verified in transcript."
        ),
    }


SOAP_FIELDS = ("subjective", "objective", "assessment", "plan")


def check_all_fields(
    source_spans: dict[str, str], transcript: str
) -> dict[str, GroundingResult]:
    """Run grounding checks on all four SOAP fields at once."""
    return {
        field: check_grounding(source_spans.get(field, ""), transcript)
        for field in SOAP_FIELDS
    }


if __name__ == "__main__":
    import json

    tx = (
        "Patient is a 45-year-old male presenting with chest pain that started "
        "this morning. Blood pressure was 140 over 90, heart rate 88. "
        "I'm thinking this could be angina. We'll start him on aspirin 325mg."
    )
    spans = {
        "subjective": "chest pain that started this morning",
        "objective": "Blood pressure was 140 over 90, heart rate 88",
        "assessment": "this could be angina",
        "plan": "prescribed lisinopril 10mg daily",  # NOT in transcript
    }
    print(json.dumps(check_all_fields(spans, tx), indent=2))
