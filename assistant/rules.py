"""Fixed rules: match the sender, count the notice, apply policy.yaml, and prepare
a card for Paula. Nothing here calls the AI, and nothing here writes to any system.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .data import Data, Email, Student, parse_time, show_time, TZ


@dataclass
class Card:
    email_id: int
    received: datetime
    sender: str
    body: str
    student: str | None = None
    match: str = ""
    intent: list = field(default_factory=list)
    sessions: list = field(default_factory=list)      # human-readable session lines
    notice: list = field(default_factory=list)        # human-readable notice lines
    rules: list = field(default_factory=list)         # which rule applied
    change: list = field(default_factory=list)        # the change ready for Paula
    credits: str = ""                                 # "8 -> 10"
    reschedules: str = ""
    paula_decides: list = field(default_factory=list) # reasons; empty = standard case
    route_to: list = field(default_factory=list)
    watch: list = field(default_factory=list)         # warnings and cross-email notes
    status: str = "ready"                             # ready | superseded | ignored | no_match
    language: str = "en"
    evidence: str = ""
    # internal, for cross-email checks
    _slot_wanted: list = field(default_factory=list)  # (coach, datetime, "exact"|"option")
    _slot_freed: list = field(default_factory=list)   # (coach, datetime)
    _reading: dict = field(default_factory=dict)


def _hours(a: datetime, b: datetime) -> float:
    return (b - a).total_seconds() / 3600


def _fmt_hours(h: float) -> str:
    whole = int(h)
    minutes = round((h - whole) * 60)
    if minutes == 60:
        whole, minutes = whole + 1, 0
    return f"{whole} h {minutes:02d} min" if whole < 48 else f"{h:.0f} h"


def _first_name(student: Student) -> str:
    return student.name.split()[0]


def build_cards(data: Data, readings: dict, policy: dict) -> list[Card]:
    min_h = policy["notice"]["minimum_hours"]
    count_from = policy["notice"]["count_from"]
    max_res = policy["reschedule"]["max_per_package"]
    decides = policy["paula_decides"]
    routes = policy["route_to"]

    cards = []
    for email in data.emails:
        r = readings[email.id]
        student = data.students.get(email.sender)
        c = Card(email.id, email.received, email.sender, email.body, _reading=r)
        c.language = r.get("language", "en")
        c.evidence = r.get("evidence", "")
        basis = email.received if count_from == "email_received" else data.now
        basis_label = "from when the email arrived" if count_from == "email_received" else "from now"

        # 1. Auto-replies: no action.
        if r.get("is_auto_reply") and policy["ignore"]["auto_replies"]:
            c.status = "ignored"
            c.student = student.name if student else None
            c.match = "exact email match" if student else "no match"
            c.intent = ["Automatic reply (out of office)"]
            c.rules = ["Auto-replies are ignored (policy: ignore.auto_replies)"]
            c.change = ["No change. No reply."]
            c.watch.append("An out-of-office reply only fires when something emails this address. "
                           "Check what was sent to them before this time (Front, Zoho workflows, credits function).")
            cards.append(c)
            continue

        # 2. Match the sender: exact email address only. No name or date guessing.
        if not student:
            c.status = "no_match"
            c.match = "NO CONFIDENT MATCH: address not on any student record"
            c.intent = [_kind_label(q["kind"]) for q in r["requests"]] or ["Unclear"]
            if any(q.get("session_text") for q in r["requests"]):
                c.sessions = [f'Student wrote: "{q["session_text"]}"' for q in r["requests"] if q.get("session_text")]
            c.rules = ["No rule applied: sender not matched"]
            c.change = ["No change. Don't match by name or class date. Ask the sender for their full name, "
                        "the email on their account and the class time; or link the address yourself if you know them."]
            if decides["sender_not_matched"]:
                c.paula_decides.append("Unknown sender: identify the student")
            cards.append(c)
            continue

        c.student = f"{student.name} ({student.student_id})"
        c.match = "exact email match"
        if student.package_type == "couple":
            c.match += " (shared couple address: check who wrote it)"

        credits = student.credits_left
        res = student.reschedules_used
        valid_ids = {s.session_id for s in student.sessions}

        for q in r["requests"]:
            kind = q["kind"]
            c.intent.append(_kind_label(kind))
            ids = q.get("session_ids") or []
            bad = [i for i in ids if i not in valid_ids]
            if bad:
                c.watch.append(f"AI pointed to session(s) {bad} that aren't this student's. Ignored.")
                c.paula_decides.append("Check which class the student means")
            ids = [i for i in ids if i in valid_ids]
            sessions = [data.sessions[i] for i in ids]
            for s in sessions:
                line = f"{show_time(s.start)} with {s.coach} ({s.session_id})"
                if line not in c.sessions:
                    c.sessions.append(line)
            if q.get("session_text") and not sessions and kind not in ("sales_inquiry", "question_credits_left"):
                c.sessions.append(f'Student wrote: "{q["session_text"]}" (not a booked session)')

            if kind == "cancel":
                if not sessions:
                    c.paula_decides.append("Cancel request but no booked session matched")
                    continue
                for s in sessions:
                    h = _hours(basis, s.start)
                    c.notice.append(f"{show_time(s.start)}: {_fmt_hours(h)} {basis_label}")
                    if h >= min_h:
                        credits += 1
                        c.rules.append(f"Cancel with {min_h}+ h notice: credit returned")
                        c.change.append(f"Cancel {show_time(s.start)} ({s.session_id}); return 1 credit")
                    else:
                        c.rules.append(f"Cancel with under {min_h} h notice: credit used")
                        c.change.append(f"Cancel {show_time(s.start)} ({s.session_id}); credit is used")
                        _maybe_waiver(c, r, decides)

            elif kind == "reschedule":
                if not sessions:
                    c.paula_decides.append("Reschedule request but no booked session matched")
                    continue
                s = sessions[0]
                h = _hours(basis, s.start)
                c.notice.append(f"{show_time(s.start)}: {_fmt_hours(h)} {basis_label}")
                if h < min_h:
                    c.rules.append(f"Reschedule with under {min_h} h notice: treated as a late cancellation (credit used)")
                    c.change.append(f"Late cancellation of {show_time(s.start)} ({s.session_id}); credit is used")
                    _maybe_waiver(c, r, decides)
                    target = _requested_slot(q, student, data, s, c)
                    if target:
                        c.change.append(f"If Paula waives it: move to {show_time(target)} with {s.coach}")
                    continue
                c.rules.append(f"Reschedule with {min_h}+ h notice: allowed, up to {max_res} per package")
                if res >= max_res:
                    c.rules.append(f"Used {res} of {max_res}: over the limit")
                    if decides["over_reschedule_limit"]:
                        c.paula_decides.append(f"Reschedule number {res + 1} (policy max {max_res})")
                elif res + 1 == max_res:
                    c.watch.append(f"This is their last reschedule ({res + 1} of {max_res}): mention it in the reply")
                target = _requested_slot(q, student, data, s, c)
                if target:
                    c.change.append(f"Move {show_time(s.start)} -> {show_time(target)} with {s.coach} ({s.session_id})")
                    c._slot_wanted.append((s.coach, target, "exact"))
                    c._slot_freed.append((s.coach, s.start))
                else:
                    options = _slot_options(q, data, s, c)
                    if options:
                        c.change.append(f"Offer {s.coach}'s open slots: " + "; ".join(show_time(o) for o in options))
                        c._slot_wanted += [(s.coach, o, "option") for o in options]
                        c.paula_decides.append("Student picks from the options: confirm before booking")
                    else:
                        c.change.append(f"No open slot with {s.coach} fits. Ask the student for other times.")
                        c.paula_decides.append("No matching slot")
                res += 1

            elif kind == "withdraw_earlier_request":
                c.rules.append("Takes back an earlier request")
                for s in sessions:
                    h = _hours(email.received, s.start)
                    c.notice.append(f"{show_time(s.start)}: {_fmt_hours(h)} from when the email arrived")
                c.change.append("No change: keep the class, credits unchanged. Send a short confirmation"
                                + (f" before {show_time(sessions[0].start).split(', ')[1]}" if sessions else "") + ".")

            elif kind == "question_credits_left":
                c.rules.append("Question: classes left")
                c.change.append(f"Answer: {credits} classes left after the changes above (check Zoho first; credits may be off)")

            elif kind == "question_other":
                if q.get("only_one_of_couple_attending") and student.package_type == "couple":
                    c.rules.append("Not in the policy: couple package, one person attending")
                    c.change.append("No schedule change. Paula answers whether it uses a credit.")
                    if decides["couple_one_person_attending"]:
                        c.paula_decides.append("Couple package, one person attending (no written rule)")
                else:
                    c.rules.append("General question")
                    c.change.append(f'Paula answers: "{q.get("question") or "see email"}"')
                    c.paula_decides.append("Question outside the policy")

            elif kind == "refund_request":
                who = routes["refund_or_tech_problem"]
                c.rules.append("Not in the policy: refund or tech problem")
                c.route_to.append(who)
                c.change.append(f"No change. Send to {who}.")
                if not sessions:
                    c.watch.append(f'Class not identified ("{q.get("session_text")}"): confirm the date with the student')

            elif kind == "sales_inquiry":
                who = routes["sales_inquiry"]
                c.rules.append("Not a scheduling request")
                c.route_to.append(who)
                c.change.append(f"No schedule change. Send the question to {who}.")

        # Data check: credit is taken at booking, so a student whose last class is booked should have 0 left.
        if r.get("says_this_is_last_class") and student.credits_left > 0:
            c.watch.append(f"Credit mismatch: student says their booked class is the last one, but Zoho shows "
                           f"{student.credits_left} credit(s) left. Credits are taken at booking, so it should be 0.")
            if decides["credit_mismatch"]:
                c.paula_decides.append("Credit mismatch: check Zoho")

        c.credits = f"{student.credits_left} -> {credits}" if credits != student.credits_left else f"{credits} (no change)"
        c.reschedules = f"{student.reschedules_used} -> {res}" if res != student.reschedules_used else f"{res} (no change)"
        c.rules = list(dict.fromkeys(c.rules)) or ["No rule applied"]
        cards.append(c)

    _link_threads(cards)
    _slot_conflicts(cards, policy)
    return cards


def _kind_label(kind: str) -> str:
    return {
        "cancel": "Cancel", "reschedule": "Reschedule", "withdraw_earlier_request": "Takes back earlier request",
        "question_credits_left": "Asks how many classes are left", "question_other": "Question",
        "refund_request": "Refund / credit-back request", "sales_inquiry": "Sales inquiry",
    }[kind]


def _maybe_waiver(c: Card, r: dict, decides: dict):
    if r.get("reason_category") == "illness_or_family_emergency" and decides["late_notice_with_illness_or_family_reason"]:
        c.paula_decides.append(f'Late notice with illness/family reason ("{r.get("reason")}"): waive or not')


def _requested_slot(q, student, data, s, c):
    """A specific day and time was asked for. Check it against the coach's open slots."""
    nt = q.get("new_time")
    if not nt or not nt.get("date") or not nt.get("time"):
        return None
    try:
        wanted = parse_time(f'{nt["date"]} {nt["time"]}')
    except ValueError:
        c.watch.append(f"Couldn't read the requested time {nt}")
        return None
    for other in student.sessions:
        if other.start == wanted:
            c.watch.append(f"Requested {show_time(wanted)} is already booked for this student ({other.session_id})")
            return None
    if (s.coach, wanted) in data.open_slots:
        c.rules.append(f"Requested slot {show_time(wanted)} is open with {s.coach}")
        return wanted
    c.watch.append(f"Requested {show_time(wanted)} is not an open slot for {s.coach}")
    return None


def _slot_options(q, data, s, c):
    """A range was asked for (e.g. 'another day next week'). List the coach's open slots in it."""
    nt = q.get("new_time") or {}
    start = nt.get("window_start")
    end = nt.get("window_end")
    if not start:
        return []
    lo = parse_time(f"{start} 00:00")
    hi = parse_time(f"{end or start} 23:59")
    out = []
    for coach, t in sorted(data.open_slots, key=lambda x: x[1]):
        if coach != s.coach or not (lo <= t <= hi):
            continue
        if nt.get("different_day") and t.date() == s.start.date():
            continue
        if t <= data.now:
            continue
        out.append(t)
    return out


def _link_threads(cards: list[Card]):
    """Read emails from the same sender together, oldest first. A later 'never mind'
    cancels the earlier request instead of both being acted on."""
    by_sender = {}
    for c in sorted(cards, key=lambda c: c.received):
        by_sender.setdefault(c.sender, []).append(c)
    for sender, group in by_sender.items():
        if len(group) < 2:
            continue
        ids = ", ".join(f"#{c.email_id}" for c in group)
        away = [c for c in group if c.status == "ignored"]
        for c in group:
            c.watch.append(f"Same sender as {ids}: read together")
            if away and c not in away:
                c.watch.append(f"Sender has an out-of-office reply on (#{away[0].email_id}): "
                               f"they may not see the answer until they're back")
        for i, later in enumerate(group):
            if "Takes back earlier request" in later.intent:
                for earlier in group[:i]:
                    if any(k in earlier.intent for k in ("Cancel", "Reschedule")):
                        earlier.status = "superseded"
                        earlier.change = [f"Superseded by #{later.email_id}: do NOT act on this email."]
                        earlier.paula_decides = []
                        earlier.credits = earlier.credits.split(" ")[0] + " (no change)"
                        earlier.reschedules = earlier.reschedules.split(" ")[0] + " (no change)"
                        earlier._slot_wanted = []
                        later.watch.append(f"Cancels the request in #{earlier.email_id}")


def _slot_conflicts(cards: list[Card], policy: dict):
    """Two emails wanting the same coach slot: the first email wins (Paula's habit).
    A slot freed by one student's move is offered to others only if Paula approves that move."""
    claims = {}
    for c in cards:
        for coach, t, how in c._slot_wanted:
            claims.setdefault((coach, t), []).append((c, how))
    for (coach, t), lst in claims.items():
        if len(lst) < 2:
            continue
        lst.sort(key=lambda x: x[0].received)
        first = lst[0][0]
        for c, how in lst:
            others = [f"#{o.email_id}" for o, _ in lst if o is not c]
            if c is first:
                c.watch.append(f"{show_time(t)} with {coach} is also wanted by {', '.join(others)}. "
                               f"This email came first, so it gets the slot if approved.")
            else:
                c.watch.append(f"{show_time(t)} with {coach} is also wanted by #{first.email_id}, who emailed first. "
                               f"Offer it only if Paula doesn't give it to #{first.email_id}.")
        if policy["paula_decides"]["slot_conflict"]:
            for c, _ in lst:
                note = f"Slot conflict: {show_time(t)} with {coach}"
                if note not in c.paula_decides:
                    c.paula_decides.append(note)

    for c in cards:
        for coach, freed in c._slot_freed:
            for other in cards:
                if other is c:
                    continue
                if any(oc == coach and how == "option" for oc, _, how in other._slot_wanted):
                    other.watch.append(f"If Paula approves #{c.email_id}'s move, {show_time(freed)} with {coach} "
                                       f"also opens up and could be offered.")
