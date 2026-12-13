"""Paula's review screen for the Scheduling Inbox Assistant.

    streamlit run app.py

Paula sees each email next to the change the assistant has ready, and records a decision:
Confirm, Confirm with my edit, or I'll handle it. Decisions are saved to output/decisions.csv.
Nothing here writes to Zoho or Retool or sends an email: Paula makes the change in Retool
and sends the reply from Front herself.
"""
import csv
import json
import os
import re
from datetime import datetime
from pathlib import Path

import streamlit as st
import yaml

from assistant.data import show_time
from assistant.run import ROOT, run_pipeline, save_outputs

OUT = ROOT / "output"
RUN_FILE = OUT / "run.json"
DECISIONS = OUT / "decisions.csv"
POLICY = ROOT / "policy.yaml"
MODEL = "gpt-4.1-mini"

st.set_page_config(page_title="Scheduling Inbox Assistant", page_icon="📬", layout="wide")


# ---------------------------------------------------------------- state

def load_last_run():
    """Rebuild cards from the last saved AI readings (no new AI call, no cost)."""
    if not RUN_FILE.exists():
        return
    saved = json.loads(RUN_FILE.read_text(encoding="utf-8"))
    if saved.get("reader") != "openai":
        return
    readings = {int(k): v for k, v in saved["readings"].items()}
    rebuild(readings, saved["reader"], saved.get("model"), saved.get("cost_usd"))


def rebuild(readings, reader_name, model, cost):
    data, readings, cards, _ = run_pipeline(readings=readings)
    st.session_state.update(data=data, readings=readings, cards=cards,
                            reader_name=reader_name, model=model, cost=cost)


def read_decisions():
    if not DECISIONS.exists():
        return {}
    latest = {}
    with open(DECISIONS, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            latest[int(row["email_id"])] = row
    return latest


def save_decision(card, decision, cards=()):
    # Read the slot and note at click time, so nothing Paula just typed is lost.
    note = st.session_state.get(f"note{card.email_id}", "") or ""
    picked = st.session_state.get(f"slot{card.email_id}")
    exact = [t for _, t, how in card._slot_wanted if how == "exact"]
    slot = show_time(picked) if picked else (show_time(exact[0]) if exact else "")
    OUT.mkdir(exist_ok=True)
    new = not DECISIONS.exists()
    with open(DECISIONS, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "email_id", "student", "decision", "slot", "note", "prepared_change"])
        w.writerow([datetime.now().isoformat(timespec="seconds"), card.email_id, card.student or card.sender,
                    decision, slot, note, " ".join(card.change)])
    # Move Paula on to the next email she hasn't decided yet.
    done = read_decisions()
    for c in sorted(cards, key=urgency):
        if FILTERS["To do"](c, done):
            st.session_state.sel_id = c.email_id
            break


if "cards" not in st.session_state:
    load_last_run()


# ---------------------------------------------------------------- helpers

def kind(card):
    if card.paula_decides:
        return "decide"
    if card.status in ("ignored", "superseded"):
        return "none"
    if card.route_to:
        return "route"
    return "ready"


BADGE = {"decide": ("🟠", "You decide"), "ready": ("🟢", "Ready to confirm"),
         "route": ("🔵", "Send on"), "none": ("⚪", "No action")}


SHORT = {"Cancel": "Cancel", "Reschedule": "Move", "Takes back earlier request": "Never mind",
         "Asks how many classes are left": "Credits?", "Question": "Question",
         "Refund / credit-back request": "Refund", "Sales inquiry": "Sales",
         "Automatic reply (out of office)": "Out of office"}


def class_time(card):
    """Start of the earliest class this email is about (None if none)."""
    reading = st.session_state.readings.get(card.email_id, {})
    sessions = st.session_state.data.sessions
    times = [sessions[i].start for q in reading.get("requests", []) for i in q.get("session_ids", []) if i in sessions]
    return min(times) if times else None


def urgency(card):
    """Soonest class first; emails with no class go after, oldest email first."""
    t = class_time(card)
    return (0, t, card.received) if t else (1, card.received, card.received)


def label(card, decisions):
    icon = "✅" if card.email_id in decisions else BADGE[kind(card)][0]
    who = card.student.split(" (")[0] if card.student else "Unknown sender"
    what = " + ".join(dict.fromkeys(SHORT.get(i, i) for i in card.intent)) or "—"
    t = class_time(card)
    when = f" · {t.strftime('%a %-d, %-I %p')}" if t else ""
    return f"{icon} {who} · {what}{when}  ·  #{card.email_id}"


FILTERS = {
    "To do": lambda c, d: c.email_id not in d and kind(c) != "none",
    "You decide": lambda c, d: kind(c) == "decide" and c.email_id not in d,
    "Ready": lambda c, d: kind(c) == "ready" and c.email_id not in d,
    "Send on": lambda c, d: kind(c) == "route" and c.email_id not in d,
    "No action": lambda c, d: kind(c) == "none" and c.email_id not in d,
    "Done": lambda c, d: c.email_id in d,
    "All": lambda c, d: True,
}


def set_policy_value(text, key, value):
    """Change one value in policy.yaml without losing Paula's comments."""
    pattern = re.compile(rf"^(\s*{re.escape(key)}:\s*)([^#\n]*?)(\s*#.*)?$", re.M)
    return pattern.sub(lambda m: f"{m.group(1)}{value}{m.group(3) or ''}", text, count=1)



KIND_WORDS = {
    "cancel": "Cancel a class", "reschedule": "Move a class", "withdraw_earlier_request": "Take back an earlier request",
    "question_credits_left": "Asks how many classes are left", "question_other": "Asks a question",
    "refund_request": "Wants a class credited back", "sales_inquiry": "Asks about a trip or package (sales)",
}
REASON_WORDS = {"illness_or_family_emergency": "illness or family emergency", "travel": "travel",
                "tech_problem": "a technical problem", "other": "other"}


def explain(reading, data):
    """The AI's reading in plain words, for Paula."""
    if reading.get("is_auto_reply"):
        lines = ["**The AI read this as:** an automatic out-of-office reply, not a request."]
    else:
        lines = ["**The AI read this as:**"]
        for q in reading.get("requests", []):
            line = f"- {KIND_WORDS.get(q['kind'], q['kind'])}"
            if q.get("session_text"):
                line += f' (the student wrote: "{q["session_text"]}")'
            ids = [i for i in q.get("session_ids", []) if i in data.sessions]
            if ids:
                line += " → " + ", ".join(show_time(data.sessions[i].start) for i in ids)
            nt = q.get("new_time") or {}
            if nt.get("date") and nt.get("time"):
                try:
                    from assistant.data import parse_time
                    line += f" · wants: {show_time(parse_time(nt['date'] + ' ' + nt['time']))}"
                except ValueError:
                    pass
            elif nt.get("window_start"):
                from datetime import date
                fmt = lambda d: date.fromisoformat(d).strftime("%a %b %-d")
                try:
                    line += f" · wants: any time {fmt(nt['window_start'])} to {fmt(nt['window_end'] or nt['window_start'])}"
                except ValueError:
                    line += f" · wants: any time {nt['window_start']} to {nt['window_end']}"
                if nt.get("different_day"):
                    line += ", on a different day"
            if q.get("question"):
                line += f' · question: "{q["question"]}"'
            lines.append(line)
        if not reading.get("requests"):
            lines.append("- Nothing to do")
    if reading.get("reason"):
        lines.append(f"**Reason given:** {reading['reason']} ({REASON_WORDS.get(reading['reason_category'], 'other')})")
    lines.append(f"**Language:** {'Spanish' if reading.get('language') == 'es' else 'English'}")
    if reading.get("says_this_is_last_class"):
        lines.append("**Says this is their last class:** yes")
    if reading.get("evidence"):
        lines.append(f"**Based on these words:** {reading['evidence']}")
    return lines


# ---------------------------------------------------------------- sidebar

with st.sidebar:
    st.header("📬 Inbox assistant")
    has_key = bool(os.environ.get("OPENAI_API_KEY"))
    if not has_key:
        st.error("The AI key isn't set up on this computer. Ask Mateo; it's in 1Password.")
    if st.button("Check inbox", type="primary", use_container_width=True, disabled=not has_key):
        with st.spinner("Reading emails…"):
            data, readings, cards, reader = run_pipeline("openai", MODEL)
            save_outputs(OUT, cards, readings, "openai", MODEL, reader)
        st.session_state.update(data=data, readings=readings, cards=cards, reader_name="openai",
                                model=MODEL, cost=reader.cost_usd)
        st.rerun()

    if st.session_state.get("cards"):
        cost = st.session_state.cost or 0
        st.caption(f"Last check: ${cost:.4f} for {len(st.session_state.cards)} emails "
                   f"(${cost / len(st.session_state.cards):.5f} each)")

    st.divider()
    with st.expander("⚙️ Scheduling rules"):
        st.caption("These rules live in policy.yaml. The AI never sees them. Saving re-checks every email "
                   "with the new rules, without calling the AI again.")
        pol = yaml.safe_load(POLICY.read_text(encoding="utf-8"))
        with st.form("policy"):
            hours = st.number_input("Hours of notice needed", 1, 168, pol["notice"]["minimum_hours"])
            count_from = st.selectbox("Count notice from", ["email_received", "now"],
                                      index=["email_received", "now"].index(pol["notice"]["count_from"]),
                                      format_func=lambda v: "when the email arrived" if v == "email_received" else "now")
            max_res = st.number_input("Reschedules allowed per package", 0, 10, pol["reschedule"]["max_per_package"])
            st.markdown("**Always ask me when…**")
            labels = {
                "late_notice_with_illness_or_family_reason": "late notice, but illness or family emergency",
                "over_reschedule_limit": "they're over the reschedule limit",
                "couple_one_person_attending": "one person of a couple attends alone",
                "sender_not_matched": "I don't recognise the sender",
                "credit_mismatch": "the credits don't add up",
            }
            toggles = {k: st.checkbox(v, value=bool(pol["paula_decides"][k])) for k, v in labels.items()}
            if st.form_submit_button("Save rules"):
                text = POLICY.read_text(encoding="utf-8")
                text = set_policy_value(text, "minimum_hours", int(hours))
                text = set_policy_value(text, "count_from", count_from)
                text = set_policy_value(text, "max_per_package", int(max_res))
                for k, v in toggles.items():
                    text = set_policy_value(text, k, "true" if v else "false")
                yaml.safe_load(text)  # refuse to save a broken file
                POLICY.write_text(text, encoding="utf-8")
                if st.session_state.get("readings"):
                    rebuild(st.session_state.readings, st.session_state.reader_name,
                            st.session_state.model, st.session_state.cost)
                st.success("Rules saved. Cards updated.")
                st.rerun()



# ---------------------------------------------------------------- main

st.title("Scheduling inbox")
cards = st.session_state.get("cards")
if not cards:
    st.info("No emails checked yet. Click **Check inbox** in the sidebar.")
    st.stop()

data = st.session_state.data
st.caption(f"As of {show_time(data.now)} ET · Nothing here changes Zoho or Retool or emails anyone. "
           "You make the change in Retool and send the reply from Front.")

decisions = read_decisions()
counts_f = {name: sum(1 for c in cards if f(c, decisions)) for name, f in FILTERS.items()}
ICONS = {"To do": "📥", "You decide": "🟠", "Ready": "🟢", "Send on": "🔵", "No action": "⚪", "Done": "✅", "All": "📋"}
view = st.segmented_control("Show", list(FILTERS), default="To do", key="view",
                            format_func=lambda n: f"{ICONS[n]} {n} ({counts_f[n]})", label_visibility="collapsed")
view = view or "To do"
st.write("")

left, right = st.columns([1.25, 2.2], gap="large")

with left:
    q = st.text_input("Search", placeholder="Search name or email", label_visibility="collapsed").strip().lower()
    by_id = {c.email_id: c for c in cards}
    shown = [c for c in sorted(cards, key=urgency) if FILTERS[view](c, decisions)
             and (not q or q in (c.student or "").lower() or q in c.sender)]
    order = [c.email_id for c in shown]
    st.caption("Most urgent first (soonest class)")
    if not order:
        st.success("Nothing here. 🎉" if view == "To do" else "No emails in this view.")
        st.stop()
    if st.session_state.get("sel_id") not in order:
        st.session_state.sel_id = order[0]
    with st.container(height=460, border=False):
        choice = st.radio("Emails", order, key="sel_id",
                          format_func=lambda i: label(by_id[i], decisions), label_visibility="collapsed")

card = by_id[choice]
with right:
    icon, text = BADGE[kind(card)]
    st.subheader(f"#{card.email_id} · " + (card.student.split(" (")[0] if card.student else "Unknown sender"))
    st.caption(f"{icon} {text} · received {show_time(card.received)} from {card.sender}"
               + (" · written in Spanish" if card.language == "es" else ""))

    with st.container(border=True):
        st.markdown(f"*{card.body}*")

    if card.paula_decides:
        st.warning("**You decide:** " + " · ".join(card.paula_decides), icon="🟠")
    if card.status == "superseded":
        st.info(card.change[0], icon="⚪")

    rows = [("Student", card.student or "—", ""), ("Match", card.match, ""),
            ("Asks for", "; ".join(card.intent), ""),
            ("Class", "<br>".join(card.sessions) or "—", ""),
            ("Hours of notice", "<br>".join(card.notice) or "—", ""),
            ("Rule", "<br>".join(card.rules), "")]
    if card.status != "superseded":
        rows.append(("Ready for you", "<br>".join(card.change), ""))
    if card.credits:
        rows.append(("Credits", card.credits, ""))
        rows.append(("Reschedules used", card.reschedules, ""))
    if card.route_to:
        rows.append(("Send to", ", ".join(card.route_to), ""))
    table = "".join(f"<tr><th style='text-align:left;vertical-align:top;padding:6px 14px 6px 0;white-space:nowrap'>{a}</th>"
                    f"<td style='padding:6px 0'>{b}</td></tr>" for a, b, _ in rows)
    st.markdown(f"<table style='width:100%;border-collapse:collapse'>{table}</table>", unsafe_allow_html=True)

    if card.watch:
        with st.container(border=True):
            st.markdown("**Watch out**")
            for w in card.watch:
                st.markdown(f"⚠️ {w}")

    with st.expander("Why does it think this?"):
        reading = st.session_state.readings[card.email_id]
        for line in explain(reading, data):
            st.markdown(line)
        if st.toggle("Show technical details (for Mateo / Diego)", key=f"tech{card.email_id}"):
            st.json({k: v for k, v in reading.items() if k != "_usage"})

    st.divider()
    st.markdown("#### Your decision")
    prev = decisions.get(card.email_id)
    if prev:
        st.success(f"Done: **{prev['decision']}**" + (f" · slot: {prev['slot']}" if prev["slot"] else "")
                   + (f" · note: {prev['note']}" if prev["note"] else "") + f" ({prev['time']})")

    options = [t for _, t, how in card._slot_wanted if how == "option"]
    if options:
        st.radio("Slot to offer or book", options, format_func=show_time, horizontal=True, key=f"slot{card.email_id}")

    note = st.text_input("Note or your change (optional)", key=f"note{card.email_id}",
                         placeholder="e.g. Waived the late cancellation: family emergency")
    b1, b2, b3 = st.columns(3)
    b1.button("✅ Confirm as prepared", key=f"ok{card.email_id}", use_container_width=True,
              disabled=card.status == "no_match", on_click=save_decision,
              args=(card, "Confirmed", cards))
    b2.button("✏️ Confirm with my change", key=f"edit{card.email_id}", use_container_width=True,
              disabled=not note, on_click=save_decision, args=(card, "Confirmed with change", cards))
    b3.button("🙋 I'll handle it", key=f"me{card.email_id}", use_container_width=True,
              on_click=save_decision, args=(card, "Paula handles", cards))
    st.caption("Saving records your decision only. Then update the class in Retool and send the reply from Front.")