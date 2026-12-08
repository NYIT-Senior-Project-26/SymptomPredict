
import re


EMERGENCY_PATTERNS = {
    "chest_pain": [
        r"\bchest\s+(?:pain|pressure|tightness)\b",
        r"\bpain\s+in\s+(?:my\s+|the\s+)?chest\b",
        r"\bchest\s+(?:hurts|is hurting)\b",
    ],
    "breathing_difficulty": [
        r"\bdifficulty\s+breathing\b",
        r"\btrouble\s+breathing\b",
        r"\bshortness\s+of\s+breath\b",
        r"\b(?:cannot|can't|cant)\s+breathe\b",
        r"\b(?:struggling|hard)\s+to\s+breathe\b",
        r"\b(?:not|barely)\s+able\s+to\s+breathe\b",
    ],
    "stroke_warning": [
        r"\bface\s+drooping\b",
        r"\bslurred\s+speech\b",
        r"\bsudden\s+(?:weakness|numbness)\b",
    ],
    "loss_of_consciousness": [
        r"\bunconscious\b",
        r"\bnot\s+breathing\b",
        r"\bpassed\s+out\b",
    ],
}


def check_emergency_symptoms(symptoms: list[str]) -> dict:
    detected = []

    for symptom in symptoms:
        text = symptom.casefold().strip()

        for category, patterns in EMERGENCY_PATTERNS.items():
            if any(re.search(p, text) for p in patterns):
                if category not in detected:
                    detected.append(category)

    emergency_detected = bool(detected)

    return {
        "emergency_detected": emergency_detected,
        "detected_categories": detected,
        "requires_immediate_attention": emergency_detected,
        "block_otc_discovery": emergency_detected,
        "message": (
            "Possible medical emergency. Call 911 or your "
            "local emergency number immediately. Do not "
            "delay emergency care to use this application."
            if emergency_detected else
            "No configured emergency warning pattern matched. "
            "This does not rule out a medical emergency."
        ),
        "screening_limitations": (
            "Preliminary keyword-based detection only. "
            "This is not a medical diagnosis or comprehensive triage."
        ),
    }
