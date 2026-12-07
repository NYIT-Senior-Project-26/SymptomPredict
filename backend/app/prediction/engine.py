import asyncio
import logging
import anthropic
from app.prediction import ml_model
from app.prediction.claude_client import analyze_symptoms
from app.prediction.symptom_map import match_symptoms
from app.schemas.prediction import PredictionResponse, PredictionResult, SymptomInput
from triage.red_flags import EMERGENCY_HEADLINE, RED_FLAG_RULES, RedFlagMatch, evaluate_red_flags

logger = logging.getLogger(__name__)

# Every symptom any red-flag rule looks at (dataset names, e.g. "chest_pain")
_RED_FLAG_SYMPTOMS = frozenset().union(*(r.all_of | r.any_of for r in RED_FLAG_RULES))


def find_red_flags(data: SymptomInput) -> list[RedFlagMatch]:
    """Deterministic emergency rules. Runs on what the user reported, not on the
    model's ranking, so it still works when the model isn't trained."""
    keys = match_symptoms(data.symptoms, data.follow_up_answers, _RED_FLAG_SYMPTOMS).keys
    return evaluate_red_flags(keys)


def _emergency_without_claude(red_flags: list[RedFlagMatch]) -> PredictionResult:
    return PredictionResult(
        conditions=[],
        urgency="emergency",
        next_step=EMERGENCY_HEADLINE,
        recommended_specialty="Emergency medicine",
        advice=" ".join(f.explanation for f in red_flags),
        warning_signs=[],
    )


def _enforce_emergency(result: PredictionResult, red_flags: list[RedFlagMatch]) -> PredictionResult:
    if result.urgency == "emergency":
        return result.model_copy(update={"warning_signs": []})
    # Claude disagreed with the rules; its next step and advice were written for a lower urgency
    return result.model_copy(
        update={
            "urgency": "emergency",
            "next_step": EMERGENCY_HEADLINE,
            "recommended_specialty": "Emergency medicine",
            "advice": " ".join(f.explanation for f in red_flags),
            "warning_signs": [],
        }
    )


async def predict(data: SymptomInput) -> PredictionResponse:
    """ML model ranks what it recognizes; Claude weighs that ranking against
    everything else the user reported and makes the final call. Red-flag rules
    override Claude's urgency, and an emergency is returned even if Claude fails."""
    # On a worker thread: the first prediction may train the model (a few seconds of
    # CPU), which would otherwise block every other request on the server
    ranking = await asyncio.to_thread(ml_model.rank, data.symptoms, data.follow_up_answers)
    red_flags = find_red_flags(data)

    try:
        result = await analyze_symptoms(data, ranking, red_flags)
    except (RuntimeError, anthropic.APIError) as e:
        if not red_flags:
            raise RuntimeError(f"Analysis failed: {e}") from e
        # Never block an emergency on the LLM. Only the rule ids are logged, not symptoms.
        logger.warning("predict: Claude failed with red flags %s; returning rules-only emergency",
                       [f.rule_id for f in red_flags])
        result = _emergency_without_claude(red_flags)

    if red_flags:
        result = _enforce_emergency(result, red_flags)

    return PredictionResponse(
        **result.model_dump(),
        model_candidates=ranking.candidates,
        model_symptoms=ranking.used,
        unmatched_symptoms=ranking.unmatched,
        red_flags=red_flags,
    )
