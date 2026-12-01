"""
jev.py — the Jev troubleshooting assistant, built on the System One API.

Division of responsibility (important for the viva):
- jev-1.14 is a DECISION model, not a chat model: it never writes text.
  Each turn it receives the conversation as `state` plus typed questions
  (yes/no "noul" and multiple-choice "choice") and returns answers with
  probabilities.
- Python drives the conversation: it asks Jev the atomic questions, reads
  the probabilities, decides what to say next, and every identified
  scenario's facts come straight from ai_rules_newer.py.
- The emergency gate is pure Python and runs before Jev is ever called.
- If the API is unavailable, Jev is simply "temporarily unavailable" —
  there is deliberately no questionnaire fallback.

Configuration comes from environment variables only:
    JEV_API_KEY    the provider key (never committed, never sent to the browser)
    JEV_BASE_URL   e.g. https://opencode.ai/inference/go/systemone/v1/systemone
    JEV_MODEL      e.g. jev-1.14
"""

import json
import os
import re
import urllib.error
import urllib.request

import ai_rules_newer as ai_kb


def _load_local_env():
    """
    Optional local config file `jev.env` next to this file (gitignored):
        JEV_API_KEY=...
        JEV_BASE_URL=...
        JEV_MODEL=...
    Real environment variables always win over the file. This keeps the key
    out of Git and out of the browser, while the app works no matter which
    terminal starts it.
    """
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jev.env")
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, _, value = line.partition("=")
            os.environ.setdefault(name.strip(), value.strip())


_load_local_env()

API_KEY = os.environ.get("JEV_API_KEY", "")
BASE_URL = os.environ.get("JEV_BASE_URL", "").rstrip("/")
MODEL = os.environ.get("JEV_MODEL", "")
REQUEST_TIMEOUT = int(os.environ.get("JEV_TIMEOUT", "45"))

# Words that flip a danger sentence into a non-emergency ("I don't smell gas").
# Compared as whole words after normalisation.
NEGATION_WORDS = {"not", "no", "never", "without", "nahi", "nai", "dont", "don", "doesn", "didnt"}

# How sure Jev must be before we speak of a possible problem
CONFIDENCE_CATEGORY = 0.60
CONFIDENCE_SCENARIO = 0.65
# after this many turns without a confident match, give generic advice
MAX_PROBE_TURNS = 4


class JevUnavailable(Exception):
    """Raised when the Jev API is unreachable, too slow, or unusable."""


def is_configured():
    return bool(API_KEY and BASE_URL and MODEL)


# ------------------------------------------------------------
#  System One API (decision calls)
# ------------------------------------------------------------

def call_system_one(state, questions):
    """
    One decision call: evaluate `questions` against `state`.
    questions = {question_id: {"type": ..., "instructions": ..., "criteria": ...}}
    Returns the parsed "answers" object.
    """
    if not is_configured():
        raise JevUnavailable("Jev is not configured (missing JEV_API_KEY / JEV_BASE_URL / JEV_MODEL).")

    payload = json.dumps({
        "model": MODEL,
        "state": state,
        "questions": questions,
    }).encode("utf-8")

    request = urllib.request.Request(
        BASE_URL,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            # some gateways block the default "Python-urllib" user agent;
            # a normal-looking one keeps the request from being filtered
            "User-Agent": "FixMate/1.0",
            "Authorization": "Bearer " + API_KEY,
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", "replace")[:300]
        except OSError:
            pass
        raise JevUnavailable("HTTP %s: %s" % (exc.code, detail)) from exc
    except (OSError, ValueError) as exc:
        raise JevUnavailable(str(exc)) from exc

    answers = data.get("answers") if isinstance(data, dict) else None
    if not isinstance(answers, dict):
        raise JevUnavailable("Unexpected response shape from the Jev API.")
    return answers


def _choice_result(answers, question_id):
    """(choice, confidence, probabilities) for one choice question, or None."""
    answer = answers.get(question_id)
    if not isinstance(answer, dict):
        return None
    choice = answer.get("choice")
    probabilities = answer.get("probabilities") or {}
    confidence = answer.get("confidence")
    if confidence is None:
        confidence = probabilities.get(choice, 0.0)
    try:
        confidence = float(confidence)
    except (TypeError, ValueError):
        confidence = 0.0
    return choice, confidence, probabilities


def _top_two(probabilities):
    """The two highest-probability option names."""
    ranked = sorted(probabilities.items(), key=lambda item: item[1], reverse=True)
    return [name for name, _ in ranked[:2]]


# ------------------------------------------------------------
#  The two decision questions we ask Jev every turn
# ------------------------------------------------------------

CATEGORY_CRITERIA = {
    "ac": "Air conditioner, cooling, airflow, AC remote, filter, water leaking from the AC",
    "electrician": "Wires, switches, sockets, breaker trips, shocks, lights, fans, UPS",
    "plumber": "Pipes, taps, leaks, drains, water motor, geyser, water pressure, sewage",
}

CATEGORY_QUESTION = {
    "category": {
        "type": "choice",
        "instructions": "Which area of the home does the customer's problem belong to?",
        "criteria": CATEGORY_CRITERIA,
    }
}


def _scenario_question(category):
    """A choice over the catalogue's scenarios of one category."""
    criteria = {}
    for scenario in ai_kb.get_scenarios(category):
        symptoms = "; ".join(scenario["key_symptoms"][:2]).lower()
        criteria[scenario["id"]] = "%s (%s)" % (scenario["problem"].lower(), symptoms)
    return {
        "scenario": {
            "type": "choice",
            "instructions": "Which specific home problem matches the customer's description best?",
            "criteria": criteria,
        }
    }


# ------------------------------------------------------------
#  One analysis turn
# ------------------------------------------------------------

def _build_state(messages):
    """Turn stored chat rows into the plain-text state Jev evaluates."""
    lines = []
    for item in messages:
        if item["role"] == "user":
            lines.append("Customer: " + item["content"])
        else:
            lines.append("Jev asked or said: " + item["content"])
    return "Conversation between a customer and FixMate's assistant Jev:\n" + "\n".join(lines)


def analyse(messages):
    """
    Decide what the conversation means so far.

    Returns one of:
      {"kind": "identified", "scenario_id": ...}
      {"kind": "ask_category"}
      {"kind": "ask_scenario", "options": [problem, problem]}
    """
    state = _build_state(messages)

    # step 1 — which area of the home?
    answers = call_system_one(state, CATEGORY_QUESTION)
    category_result = _choice_result(answers, "category")
    if category_result is None:
        raise JevUnavailable("Jev did not answer the category question.")
    category, category_confidence, _ = category_result

    if category not in ai_kb.CATEGORIES or category_confidence < CONFIDENCE_CATEGORY:
        return {"kind": "ask_category"}

    # step 2 — which specific problem inside that area?
    answers = call_system_one(state, _scenario_question(category))
    scenario_result = _choice_result(answers, "scenario")
    if scenario_result is None:
        raise JevUnavailable("Jev did not answer the scenario question.")
    scenario_id, scenario_confidence, probabilities = scenario_result

    if scenario_id in ai_kb.SCENARIOS_BY_ID and scenario_confidence >= CONFIDENCE_SCENARIO:
        return {"kind": "identified", "scenario_id": scenario_id}

    # not sure yet — offer the two leading candidates as a friendly choice
    names = []
    for option in _top_two(probabilities):
        if option in ai_kb.SCENARIOS_BY_ID:
            names.append(ai_kb.get_scenario(option)["problem"])
    return {"kind": "ask_scenario", "options": names}


# ------------------------------------------------------------
#  Replies (Python templates — Jev never writes text)
# ------------------------------------------------------------

def build_reply(analysis, assistant_turns, last_category=None):
    """
    Turn the analysis into (reply_text, scenario_payload_or_None, scenario_id_or_None).
    assistant_turns = how many turns Jev has already spoken (for the give-up cap).
    """
    if analysis["kind"] == "identified":
        scenario = ai_kb.get_scenario(analysis["scenario_id"])
        reply = (
            "Based on what you've told me, the closest match is: %s. "
            "Here is what I found — remember, it is a possible cause, not a confirmed fault."
            % scenario["problem"]
        )
        return reply, _scenario_payload(scenario), scenario["id"]

    # too many turns without a confident match → generic advice from the catalogue
    if assistant_turns >= MAX_PROBE_TURNS:
        category = analysis.get("category") or last_category or "ac"
        fallback = ai_kb.FALLBACK.get(category, ai_kb.FALLBACK["ac"])
        reply = (
            "I could not pin this down confidently. Here is my general advice: %s "
            "You can also press Escalate Issue and a technician will look at your case."
            % fallback["solution"]
        )
        return reply, None, None

    if analysis["kind"] == "ask_category":
        reply = (
            "Just so I look in the right place — is this about the AC or cooling, "
            "the electrics (switches, wiring, breakers), or the plumbing "
            "(pipes, taps, geyser, water motor)?"
        )
        return reply, None, None

    if analysis["kind"] == "ask_scenario":
        option_a = analysis["options"][0] if len(analysis["options"]) > 0 else "the first problem"
        option_b = analysis["options"][1] if len(analysis["options"]) > 1 else "the second problem"
        reply = (
            "I have two guesses so far — which one is closer?\n\n"
            "A) %s\nB) %s\n\n"
            "If neither fits, just describe it a little more." % (option_a, option_b)
        )
        return reply, None, None

    return "Thank you — tell me a little more and I will narrow it down.", None, None


def _scenario_payload(scenario):
    """Everything the chat bubble needs, taken from the catalogue itself."""
    return {
        "problem": scenario["problem"],
        "likely_cause": scenario["likely_cause"],
        "what_to_do": scenario["what_to_do"],
        "professional_help": scenario["professional_help"],
        "urgency": scenario["urgency"],
        "category_label": scenario["category_label"],
    }


# ------------------------------------------------------------
#  Emergency gate (fresh message only, negation aware)
# ------------------------------------------------------------

def _sentences(text):
    return [part for part in re.split(r"[.!?\n;]+", text or "") if part.strip()]


def _is_negated(sentence):
    words = set(ai_kb.normalize_text(sentence).split())
    return bool(words & NEGATION_WORDS)


def _cooccurrence_emergency(sentence):
    """
    Roman-Urdu-friendly backup: the danger words may not match the English
    phrase list, but two telling words in the same sentence still count
    ("gas" + "smell", "water/paani" + "switch/socket/board/wire").
    """
    tokens = set(ai_kb.normalize_text(sentence).split())

    if "gas" in tokens and tokens & {"smell", "smells", "smelling", "leak", "leaking", "hissing", "badboo"}:
        return {
            "is_emergency": True, "type": "gas",
            "message": ai_kb.SAFETY_MESSAGES["gas"], "skip_questions": True,
        }

    if tokens & {"water", "paani", "pani"} and tokens & {
        "switch", "socket", "switchboard", "electrical", "board", "wires", "wire", "plug",
    }:
        return {
            "is_emergency": True, "type": "water_electricity",
            "message": ai_kb.SAFETY_MESSAGES["water_electricity"], "skip_questions": True,
        }

    return None


def fresh_emergency(message):
    """
    Safety gate for the LATEST user message only.

    - Historical messages are never re-evaluated (the caller passes only the
      new message), so an old emergency report does not re-trigger.
    - A sentence that negates the danger ("I don't smell gas") is skipped.
    - Everything is deterministic Python; Jev cannot change this result.
    """
    for sentence in _sentences(message):
        if _is_negated(sentence):
            continue
        emergency = ai_kb.detect_emergency(sentence)
        if emergency:
            return emergency
        emergency = _cooccurrence_emergency(sentence)
        if emergency:
            return emergency
    return None
