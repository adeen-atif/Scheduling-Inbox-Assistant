"""Run the Scheduling Inbox Assistant over the inbox and write cards for Paula.

    python -m assistant.run                      # real run, OpenAI (needs OPENAI_API_KEY)
    python -m assistant.run --reader fixture     # offline test of the rules, no AI

Outputs (in output/):
    cards.md      one card per email, for Paula
    summary.csv   one row per email, to paste into the Google Doc
    run.json      everything, including the raw AI readings and cost
"""
import argparse
import csv
import json
from pathlib import Path

import yaml

from .data import load, show_time
from .reader import OpenAIReader, FixtureReader
from .rules import build_cards

ROOT = Path(__file__).resolve().parent.parent

# OpenAI list prices, USD per 1M tokens, checked Dec 2026 (developers.openai.com/api/docs/pricing).
# Change these if the model or prices change.
PRICES = {"gpt-4.1-mini": (0.40, 1.60), "gpt-4o-mini": (0.15, 0.60), "gpt-4.1": (2.00, 8.00)}


def run_pipeline(reader_name="openai", model="gpt-4.1-mini", data_dir=ROOT / "data",
                 policy_path=ROOT / "policy.yaml", fixture=ROOT / "tests" / "fixture_readings.json",
                 readings=None):
    """Read every email and build the cards. Pass saved `readings` to rebuild the cards
    (e.g. after a policy change) without calling the AI again."""
    data = load(Path(data_dir))
    policy = yaml.safe_load(Path(policy_path).read_text(encoding="utf-8"))
    reader = None
    if readings is None:
        if reader_name == "openai":
            pin, pout = PRICES.get(model, (None, None))
            if pin is None:
                raise SystemExit(f"Add {model}'s prices to PRICES in run.py first.")
            reader = OpenAIReader(model, pin, pout)
        else:
            reader = FixtureReader(Path(fixture))
        readings = {}
        for email in data.emails:
            readings[email.id] = reader.read(email, data.students.get(email.sender))
            print(f"read #{email.id} from {email.sender}")
    cards = build_cards(data, readings, policy)
    return data, readings, cards, reader


def save_outputs(out, cards, readings, reader_name, model, reader):
    out = Path(out)
    out.mkdir(exist_ok=True)
    cost = reader.cost_usd if reader else None
    write_markdown(cards, out / "cards.md", reader_name, model, cost, len(cards))
    write_csv(cards, out / "summary.csv")
    (out / "run.json").write_text(json.dumps({
        "reader": reader_name, "model": model if reader_name == "openai" else None,
        "cost_usd": round(cost, 6) if cost is not None else None,
        "readings": readings,
        "cards": [{k: (str(v) if k == "received" else v) for k, v in vars(c).items() if not k.startswith("_")} for c in cards],
    }, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reader", choices=["openai", "fixture"], default="openai")
    ap.add_argument("--model", default="gpt-4.1-mini")
    ap.add_argument("--out", default=str(ROOT / "output"))
    args = ap.parse_args()

    data, readings, cards, reader = run_pipeline(args.reader, args.model)
    save_outputs(args.out, cards, readings, args.reader, args.model, reader)
    n = len(cards)
    print(f"\n{n} emails -> {args.out}/cards.md")
    if args.reader == "openai":
        print(f"AI cost: ${reader.cost_usd:.4f} total, ${reader.cost_usd / n:.5f} per email ({args.model})")


def write_markdown(cards, path, reader_name, model, cost, n):
    lines = ["# Scheduling Inbox Assistant: cards for Paula", ""]
    lines.append(f"Reader: {'OpenAI ' + model if reader_name == 'openai' else 'offline fixture (rules test only, no AI)'}")
    if cost is not None and reader_name == "openai":
        lines.append(f"AI cost this run: ${cost:.4f} for {n} emails")
    lines.append("Nothing below has been sent or changed. Paula confirms every change and sends every reply.\n")
    for c in cards:
        if c.paula_decides:
            flag = "PAULA DECIDES"
        elif c.status in ("ignored", "superseded"):
            flag = "NO ACTION"
        elif c.route_to:
            flag = "SEND TO " + ", ".join(c.route_to).upper()
        else:
            flag = "STANDARD: confirm"
        lines.append(f"## #{c.email_id} · {c.student or c.sender} · {flag}")
        lines.append(f"Received {show_time(c.received)} from {c.sender}" + (" · written in Spanish" if c.language == "es" else ""))
        lines.append("")
        lines.append("> " + c.body)
        lines.append("")
        lines.append(f"- **Match:** {c.match}")
        lines.append(f"- **Intent:** {'; '.join(c.intent)}")
        if c.sessions:
            lines.append(f"- **Session:** {'; '.join(c.sessions)}")
        if c.notice:
            lines.append(f"- **Notice:** {'; '.join(c.notice)}")
        lines.append(f"- **Rule:** {'; '.join(c.rules)}")
        lines.append(f"- **Change ready for Paula:** {' '.join(c.change)}")
        if c.credits:
            lines.append(f"- **Credits:** {c.credits} · **Reschedules used:** {c.reschedules}")
        if c.route_to:
            lines.append(f"- **Send to:** {', '.join(c.route_to)}")
        lines.append(f"- **Paula decides:** {'YES: ' + '; '.join(c.paula_decides) if c.paula_decides else 'No'}")
        for w in c.watch:
            lines.append(f"- ⚠ {w}")
        if c.evidence:
            lines.append(f"- *AI evidence:* {c.evidence}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def write_csv(cards, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["#", "Student (match)", "Intent", "Session", "Hours of notice", "Rule", "Change ready for Paula",
                    "Credits", "Reschedules", "Send to", "Paula decides?", "Watch"])
        for c in cards:
            w.writerow([c.email_id, f"{c.student or c.sender} ({c.match})", "; ".join(c.intent), "; ".join(c.sessions),
                        "; ".join(c.notice), "; ".join(c.rules), " ".join(c.change), c.credits, c.reschedules,
                        ", ".join(c.route_to), ("Yes: " + "; ".join(c.paula_decides)) if c.paula_decides else "No",
                        " | ".join(c.watch)])


if __name__ == "__main__":
    main()
