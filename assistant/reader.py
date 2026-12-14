"""The AI step: read ONE email and say what the student is asking for.

What the AI is allowed to do:
  - read the email text
  - pick which of THIS student's booked sessions the email is about (by ID, from a list)
  - pull out a requested new time, the reason given and the language

What the AI never sees or does:
  - other students' data (so it can't mix people up the way the old tool did)
  - the policy (the rules in policy.yaml decide what happens, in rules.py)
  - writing to Zoho, Retool or Front, or emailing anyone

After the AI answers, check_reading() applies fixed checks in code, so a wrong pick
(a session that isn't this student's, or a future class for a refund) never reaches Paula.
"""
import json
import os
from pathlib import Path

from .data import Email, Student, show_time

READER_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["is_auto_reply", "requests", "reason", "reason_category", "language",
                 "says_this_is_last_class", "evidence"],
    "properties": {
        "is_auto_reply": {"type": "boolean", "description": "Out-of-office or other automatic message."},
        "requests": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["kind", "session_ids", "session_text", "new_time", "question",
                             "only_one_of_couple_attending"],
                "properties": {
                    "kind": {"type": "string", "enum": [
                        "cancel", "reschedule", "withdraw_earlier_request", "question_credits_left",
                        "question_other", "refund_request", "sales_inquiry"]},
                    "session_ids": {"type": "array", "items": {"type": "string"},
                                    "description": "IDs from the student's booked sessions list ONLY. Empty if none fits or unsure."},
                    "session_text": {"type": ["string", "null"], "description": "The student's own words for the class, e.g. 'my Monday class'."},
                    "new_time": {
                        "anyOf": [{"type": "null"}, {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["date", "time", "window_start", "window_end", "different_day"],
                            "properties": {
                                "date": {"type": ["string", "null"], "description": "YYYY-MM-DD if a specific day was asked for."},
                                "time": {"type": ["string", "null"], "description": "HH:MM 24h if a specific time was asked for."},
                                "window_start": {"type": ["string", "null"], "description": "YYYY-MM-DD if a range like 'next week' was asked for."},
                                "window_end": {"type": ["string", "null"]},
                                "different_day": {"type": "boolean", "description": "Student asked for another day than the original."},
                            },
                        }],
                    },
                    "question": {"type": ["string", "null"]},
                    "only_one_of_couple_attending": {"type": "boolean"},
                },
            },
        },
        "reason": {"type": ["string", "null"]},
        "reason_category": {"type": "string", "enum": ["illness_or_family_emergency", "travel", "tech_problem", "other", "none"]},
        "language": {"type": "string", "enum": ["en", "es"]},
        "says_this_is_last_class": {"type": "boolean"},
        "evidence": {"type": "string", "description": "Short quote(s) from the email that support the reading."},
    },
}

SYSTEM_PROMPT = """You read emails sent to a Spanish school's scheduling inbox and report what the sender is asking for.
You do not decide anything and you do not apply any policy. Report only what the email says.

Rules:
- Use ONLY session IDs from the booked-sessions list you are given. If the email doesn't clearly point to one, return an empty list. Never guess.
- If you are given no booked sessions, the sender is not a known student: return empty session_ids.
- Resolve relative dates ("Monday", "next Tuesday", "next week", "the 15th") against the date the email was RECEIVED.
  When moving a class to a weekday, choose that weekday AFTER the class being moved, unless the email says otherwise.
  "Next week" means Monday to Sunday of the week after the received date.
- One email can hold several requests (e.g. cancel classes AND ask how many classes are left). List each one.
- "Cancel X and do Y instead" is a reschedule of X to Y.
- An email that takes back an earlier request ("never mind, I'll be in class") is withdraw_earlier_request.
- Only use cancel when the sender clearly asks to cancel or says they won't attend.
  Mentioning a class ("Friday's class is my last one", "I've loved my classes") is NOT a cancel.
- A credit or refund request for a past class is refund_request; put the student's words in session_text.
  A refund is always about a class that already happened: only use session IDs dated BEFORE the received date.
  "Last Wednesday", "yesterday" and "last week" are past dates. If no booked session is in the past, return an empty list.
- Questions about trips, prices or new packages are sales_inquiry.
- Set only_one_of_couple_attending when one person of a couple says they will attend without the other.
- evidence: short quotes from the email, nothing else.
"""

# Request kinds that can only be about a class that already happened.
PAST_ONLY_KINDS = {"refund_request"}


def check_reading(out: dict, email: Email, student: Student | None) -> dict:
    """Fixed checks on the AI's reading. The AI picks; this removes picks that can't be right
    and records why, so the card can show it to Paula."""
    warnings = []
    starts = {s.session_id: s.start for s in student.sessions} if student else {}
    for req in out.get("requests", []):
        kept = []
        for sid in req.get("session_ids", []):
            if sid not in starts:
                warnings.append(f"The AI picked {sid}, which isn't one of this student's classes: removed.")
            elif req.get("kind") in PAST_ONLY_KINDS and starts[sid] > email.received:
                warnings.append(
                    f"Refund is for a past class, but {sid} is on {show_time(starts[sid])}, which hasn't happened yet: removed. "
                    "The past class isn't in the booking record; check it in Zoho."
                )
            else:
                kept.append(sid)
        req["session_ids"] = kept
    out["_warnings"] = warnings
    return out


def build_user_message(email: Email, student: Student | None) -> str:
    lines = [f"Email received: {show_time(email.received)} (Eastern), {email.received.strftime('%Y-%m-%d')}"]
    if student:
        # Only first name and THIS student's sessions. No other student's data is ever sent.
        first = student.name.split(" and ")[0].split()[0]
        lines.append(f"Sender is a known student (first name {first}; package type: {student.package_type}).")
        lines.append("Booked sessions:")
        for s in student.sessions:
            lines.append(f"  {s.session_id}: {show_time(s.start)} ({s.start.strftime('%Y-%m-%d %H:%M')}) with coach {s.coach}")
    else:
        lines.append("Sender is NOT matched to any student. Booked sessions: none.")
    lines.append("")
    lines.append("Email text:")
    lines.append(email.body)
    return "\n".join(lines)


class OpenAIReader:
    """Calls OpenAI with a strict JSON schema. Key comes from the OPENAI_API_KEY env var
    (in production: Google Apps Script properties / 1Password, never in code)."""

    def __init__(self, model: str, price_in: float, price_out: float):
        from openai import OpenAI  # imported here so tests run without the package
        if not os.environ.get("OPENAI_API_KEY"):
            raise SystemExit("Set OPENAI_API_KEY first (see README). Never paste the key into the code.")
        self.client = OpenAI()
        self.model = model
        self.price_in = price_in      # USD per 1M input tokens
        self.price_out = price_out    # USD per 1M output tokens
        self.cost_usd = 0.0
        self.calls = 0

    def read(self, email: Email, student: Student | None) -> dict:
        resp = self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_user_message(email, student)},
            ],
            response_format={"type": "json_schema",
                             "json_schema": {"name": "email_reading", "strict": True, "schema": READER_SCHEMA}},
        )
        u = resp.usage
        cost = (u.prompt_tokens * self.price_in + u.completion_tokens * self.price_out) / 1_000_000
        self.cost_usd += cost
        self.calls += 1
        out = json.loads(resp.choices[0].message.content)
        out["_usage"] = {"input_tokens": u.prompt_tokens, "output_tokens": u.completion_tokens, "cost_usd": round(cost, 6)}
        return check_reading(out, email, student)


class FixtureReader:
    """Offline stand-in for the AI, used ONLY to test the rules layer without an API key.
    Reads hand-written readings from a JSON file. Not used in a real run."""

    def __init__(self, path: Path):
        self.readings = {int(k): v for k, v in json.loads(Path(path).read_text(encoding="utf-8")).items()
                         if not k.startswith("_")}
        self.cost_usd = 0.0
        self.calls = 0

    def read(self, email: Email, student: Student | None) -> dict:
        self.calls += 1
        return check_reading(json.loads(json.dumps(self.readings[email.id])), email, student)