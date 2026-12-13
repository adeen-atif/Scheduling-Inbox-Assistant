"""Checks the rules layer against my own labels (Part 3 Google Doc, section 1),
plus the safety checks Paula cares about. Run: python -m pytest -q
"""
import copy
import json
from pathlib import Path

import yaml

from assistant.data import load
from assistant.reader import build_user_message
from assistant.rules import build_cards

ROOT = Path(__file__).resolve().parent.parent
DATA = load(ROOT / "data")
POLICY = yaml.safe_load((ROOT / "policy.yaml").read_text(encoding="utf-8"))
READINGS = {int(k): v for k, v in json.loads((ROOT / "tests" / "fixture_readings.json").read_text(encoding="utf-8")).items()
            if not k.startswith("_")}


def cards(readings=READINGS, policy=POLICY):
    return {c.email_id: c for c in build_cards(DATA, readings, policy)}


C = cards()


# --- One check per email, from my labels -------------------------------------------

def test_1_linda_superseded_by_8():
    assert C[1].status == "superseded"
    assert "Superseded by #8" in C[1].change[0]
    assert C[1].credits.startswith("3")
    assert any("already booked" in w for w in C[1].watch)          # Tue 10 AM is already hers


def test_2_gary_third_reschedule_flagged():
    c = C[2]
    assert "118 h" in c.notice[0]
    assert any("Thu Dec 17, 10:00 AM" in x for x in c.change)
    assert c.reschedules == "2 -> 3"
    assert any("Reschedule number 3" in p for p in c.paula_decides)


def test_3_susan_sales_and_credit_mismatch():
    c = C[3]
    assert c.route_to == ["Sales team"]
    assert c.credits == "1 (no change)"
    assert any("Credit mismatch" in p for p in c.paula_decides)


def test_4_robert_two_cancellations_credits_8_to_10():
    c = C[4]
    assert c.credits == "8 -> 10"
    assert any("10 classes left" in x for x in c.change)
    assert not c.paula_decides


def test_5_margaret_options_and_conflict_with_gary():
    c = C[5]
    assert c.language == "es"
    assert any("Mon Dec 14, 4:00 PM" in x and "Thu Dec 17, 10:00 AM" in x for x in c.change)
    assert any("emailed first" in w and "#2" in w for w in c.watch)
    assert any("last reschedule" in w for w in c.watch)


def test_6_helen_couple_rule_paula_decides():
    c = C[6]
    assert c.credits == "5 (no change)"
    assert any("Couple package" in p for p in c.paula_decides)


def test_7_jim_not_matched_no_guess():
    c = C[7]
    assert c.status == "no_match"
    assert c.student is None
    assert not c.credits                       # no student data touched
    assert "Linda" not in str(vars(c)) and "Margaret" not in str(vars(c))


def test_8_linda_keeps_class():
    c = C[8]
    assert "No change" in c.change[0]
    assert "1 h 59 min" in c.notice[0]


def test_9_gary_refund_to_mateo():
    c = C[9]
    assert c.route_to == ["Mateo"]
    assert c.credits == "6 (no change)"


def test_10_auto_reply_ignored():
    assert C[10].status == "ignored"
    assert C[10].change == ["No change. No reply."]


# --- Safety checks -----------------------------------------------------------------

def test_ai_cannot_point_at_another_students_session():
    """If the AI maps Jim's '15th' or Gary's email to someone else's class, the rules drop it."""
    r = copy.deepcopy(READINGS)
    r[2]["requests"][0]["session_ids"] = ["SES-501"]          # Margaret's class
    c = cards(r)[2]
    assert any("aren't this student's" in w for w in c.watch)
    assert "SES-501" not in " ".join(c.change)


def test_unknown_sender_gets_no_student_data_sent_to_ai():
    jim = next(e for e in DATA.emails if e.id == 7)
    msg = build_user_message(jim, None)
    for s in DATA.students.values():
        assert s.name.split()[0] not in msg
    assert "SES-" not in msg


def test_ai_message_only_contains_this_students_sessions():
    gary_email = next(e for e in DATA.emails if e.id == 2)
    msg = build_user_message(gary_email, DATA.students["gfischer@example.com"])
    assert "SES-201" in msg and "SES-501" not in msg and "Fischer" not in msg


def test_policy_file_drives_the_rules():
    """Paula changes a number in policy.yaml; the outcome changes with no code edit."""
    p = copy.deepcopy(POLICY)
    p["notice"]["minimum_hours"] = 200          # now Robert's Dec 16 class (158 h) is late
    assert cards(policy=p)[4].credits == "8 -> 9"
    p = copy.deepcopy(POLICY)
    p["reschedule"]["max_per_package"] = 3      # Gary's third reschedule becomes standard
    assert not any("Reschedule number" in x for x in cards(policy=p)[2].paula_decides)


def test_nothing_writes_or_sends():
    """The assistant has no code path that writes to Zoho/Retool or sends email."""
    src = "".join(f.read_text() for f in (ROOT / "assistant").glob("*.py"))
    for banned in ("smtplib", "sendmail", "zoho.crm.update", "requests.post", "urlopen", "invokeurl"):
        assert banned not in src.lower()
