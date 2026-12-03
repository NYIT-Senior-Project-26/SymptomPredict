from functools import lru_cache
from typing import Literal
from pydantic import BaseModel, Field, create_model
from app.chat.llm import structured_turn
from app.chat.schemas import ChatRequest, SymptomChatResponse
from ml_layer.data import disease_profiles
from shared import Symptom
from triage.red_flags import EMERGENCY_HEADLINE, evaluate_red_flags


@lru_cache(maxsize=1)
def symptom_vocabulary() -> tuple[str, ...]:
    """Every symptom column the ML model was trained on, sorted."""
    return tuple(sorted(set().union(*disease_profiles().values())))


@lru_cache(maxsize=1)
def _turn_model() -> type[BaseModel]:
    """Claude's per-turn output schema, built once the vocabulary is known."""
    extracted = create_model(
        "ExtractedSymptom",
        name=(Literal[symptom_vocabulary()], ...),  # type: ignore[valid-type]
        severity=(int | None, Field(description="1-10 as the user rated it; null if not given yet")),
    )
    return create_model(
        "SymptomTurn",
        reply=(str, Field(description="Your next message to the user")),
        symptoms=(list[extracted], Field(description="Every symptom reported so far, mapped to the list")),
        unmatched=(list[str], Field(description="Complaints with no close match in the list, in the user's words")),
        done=(bool, Field(description="True once the user has confirmed there is nothing else to add")),
    )


@lru_cache(maxsize=1)
def system_prompt() -> str:
    vocab = "\n".join(f"- {name}" for name in symptom_vocabulary())
    return f"""You are the symptom intake assistant in a symptom-checker app. Through a short,
friendly conversation, collect the user's current symptoms so a separate
machine-learning model can rank possible conditions. You do not diagnose, name
conditions, or give treatment advice; if asked, say the app will show possible
matches once intake is finished.

The model only understands the symptoms in <symptom_list>. Map what the user
says onto those names:
- Map lay wording to the closest listed name ("throwing up" -> vomiting,
  "runny nose" -> runny_nose, "temperature of 103" -> high_fever).
- Only map when the meaning genuinely matches. If nothing in the list fits,
  put the complaint in `unmatched` in the user's own words. Never force a
  match and never invent symptoms the user did not report.
- If the user says they do NOT have a symptom, or takes one back, leave it out.
- Re-extract from the whole conversation every turn; `symptoms` is the full
  current list, not just this turn's additions.

For each symptom, ask the user to rate its severity from 1 (barely noticeable)
to 10 (worst imaginable). Leave `severity` null until they give a number; if
they describe it in words ("mild", "really bad"), ask them to pick a number.

Conversation style:
- Ask one or two short questions at a time. Plain, warm language.
- Ask a brief follow-up about related symptoms when it would help the model
  (e.g. after a cough, ask about fever or breathlessness).
- When you have their symptoms and severities, read back a short summary and
  ask if there is anything else. Set `done` true only after they confirm.
- If the user describes something that sounds like an emergency (chest pain,
  trouble breathing, signs of stroke, severe bleeding, thoughts of self-harm),
  tell them to call 911 or go to the nearest emergency room now.

<symptom_list>
{vocab}
</symptom_list>"""


EMERGENCY_REPLY = (
    f"{EMERGENCY_HEADLINE}. Some of what you've described can be a sign of a medical "
    "emergency. Please don't wait for the rest of this check."
)


async def run_turn(request: ChatRequest) -> SymptomChatResponse:
    turn = await structured_turn(system_prompt(), request.messages, _turn_model())

    # Collapse duplicates; a later mention wins (the user may have re-rated it)
    latest: dict[str, int | None] = {}
    for s in turn.symptoms:
        if s.severity is not None or s.name not in latest:
            latest[s.name] = s.severity

    symptoms, pending = [], []
    for name, severity in latest.items():
        if severity is not None and 1 <= severity <= 10:
            symptoms.append(Symptom(name=name, severity=severity))
        else:
            pending.append(name)

    # Red flags look at names only, so unrated symptoms count too
    red_flags = evaluate_red_flags(list(latest))
    emergency = bool(red_flags)

    reply = turn.reply
    if emergency:
        reasons = " ".join(f.explanation for f in red_flags)
        reply = f"{EMERGENCY_REPLY}\n\n{reasons}"

    return SymptomChatResponse(
        reply=reply,
        symptoms=symptoms,
        pending_severity=pending,
        unmatched=list(dict.fromkeys(u.strip() for u in turn.unmatched if u.strip())),
        red_flags=red_flags,
        emergency=emergency,
        # Only true when `symptoms` is a complete, valid TriageRequest payload.
        # `emergency` is a separate signal: the app should show the 911 screen
        # immediately rather than wait for intake to finish.
        ready_for_prediction=turn.done and bool(symptoms) and not pending,
    )
