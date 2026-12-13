# Sol y Lengua: Scheduling Inbox Assistant (v1 prototype)

Goodwork practical test (GRW31-CR-FLZ), Part 3. **All data is made up**: it comes from the Scheduling Inbox Sample. No real students.

The assistant reads cancellation and rescheduling emails and prepares a **card for Paula** for each one: who it's from, which class it's about, how many hours of notice they gave, which rule applies, the change it has ready, and whether Paula needs to decide. **It never writes to Zoho or Retool and never emails anyone.** Paula confirms every change and sends every reply.

## How it works

```
inbox.json ─► 1. Match sender by EXACT email (rules)  ── no match? → "No confident match", stop
              2. Read the email (AI)                    ── only this student's sessions are sent
              3. Count notice, apply policy.yaml (rules)
              4. Read same-sender emails together, find slot conflicts (rules)
              5. Card for Paula ─► output/cards.md, summary.csv
```

| Step | Done by | Why |
|---|---|---|
| Match the student | Rules: exact email address only | The old AI tool mixed up people. No name or date guessing. |
| What does the email ask for? | AI (OpenAI, strict JSON schema, temperature 0) | Free text in English and Spanish, relative dates ("next Tuesday") |
| Which class? | AI picks a session **ID from this student's list only**; rules reject any other ID | AI can't point at another student's class |
| Hours of notice, credits, reschedules | Rules + `policy.yaml` | Deterministic, testable, Paula can change it |
| Exceptions (illness waiver, 3rd reschedule, couples, slot ties, unknown sender, credit mismatch) | Flagged **"Paula decides"** | Paula's unwritten rules stay her call |
| Refunds / Zoom problems, sales questions | Routed to Mateo / Sales | From the discovery calls |

Each card also shows the AI's **evidence** (short quotes from the email) so Paula can check the reading at a glance.

## Paula's review screen

```bash
streamlit run app.py        # opens in the browser
```

1. **Check inbox** (sidebar) reads the emails. Each one gets a badge: 🟢 ready to confirm, 🟠 you decide, 🔵 send on (Mateo / Sales), ⚪ no action.
2. Click an email: the original text sits next to what the assistant has ready: student and how they were matched, class, hours of notice, the rule, the change, credits before → after, and warnings (e.g. "Gary emailed first").
3. **Why does it think this?** shows the AI's reading and the quotes it used.
4. Decide: **Confirm as prepared**, **Confirm with my change** (type what you changed), or **I'll handle it**. Pick a slot when there are options. Decisions go to `output/decisions.csv`, and the screen moves to the next email.
5. Then make the change in Retool and send the reply from Front. **The screen never changes Zoho or Retool and never emails anyone.**

The sidebar's **Scheduling rules** form edits `policy.yaml` (hours of notice, reschedule limit, when to ask Paula) and re-checks every email with the new rules, without calling the AI again. Usage statistics are turned off in `.streamlit/config.toml`.

## Updating the rules (Paula)

All policy lives in **`policy.yaml`**, in plain language. Change a number or a yes/no in the review screen's **Scheduling rules** form (or in the file), save, and the cards update. The AI never sees this file, so changing the policy never means changing the prompt or the code.
Example: `minimum_hours: 24` → `48` makes every under-48-hour change a late one.

## Run it

```bash
pip install -r requirements.txt
export OPENAI_API_KEY=...        # from 1Password. Never put the key in code or in this repo.
python -m assistant.run          # all 10 emails → output/cards.md, output/summary.csv, output/run.json
python -m pytest -q              # rules and safety tests
```

`python -m assistant.run --reader fixture` runs the rules with hand-written readings in `tests/fixture_readings.json` instead of the AI. That's only for testing the rules without a key.

## Cost

Model: `gpt-4.1-mini` (list price $0.40 / $1.60 per 1M input/output tokens, Dec 2026). Each email is one call of roughly 1,100 input and 150 output tokens, so **about $0.0007 per email**. At 30 emails a day, that's about $0.50 a month. The actual cost of each run is printed and saved in `output/run.json`.

## What's not done yet (v1)

- **Reads exported sample data, not live Zoho/Front.** Next: read-only Front API token and Zoho read access from 1Password, as Mateo offered.
- **No reply drafts yet.** Next: a warm, short draft in the student's language, built only from the card's facts. Paula edits and sends.
- **AI account not approved.** Ines has to decide which AI account may process student data. This runs on whatever key is set; don't use real student data until that's agreed.
- **Credits on file can be wrong** (Tomás's function, see Part 4). Cards say "check Zoho first" before Paula tells a student their balance.
- **Coach availability** is only what's in the open-slots list. Paula still confirms with coaches over WhatsApp when unsure.

## Files

```
app.py                    Paula's review screen (Streamlit)
policy.yaml               the rules (Paula edits this)
data/                     sample students, sessions, coach slots, inbox
assistant/data.py         loads the data
assistant/reader.py       AI step: prompt + JSON schema (+ offline fixture reader)
assistant/rules.py        matching, notice, policy, threads, slot conflicts
assistant/run.py          runs everything, writes output/
tests/test_rules.py       one test per email + safety tests
```

Built with help from Claude (Anthropic); see the AI-use note in the submission.
