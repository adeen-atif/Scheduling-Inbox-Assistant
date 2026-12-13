"""Load the sample data: students, booked sessions, coach open slots and the inbox.

In production these would come from Zoho (read-only) and Front. For the test,
they are CSV/JSON copies of the Scheduling Inbox Sample.
"""
import csv
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/New_York")
FMT = "%Y-%m-%d %H:%M"


def parse_time(text: str) -> datetime:
    return datetime.strptime(text, FMT).replace(tzinfo=TZ)


def show_time(dt: datetime) -> str:
    """Thu Dec 10, 10:00 AM"""
    return dt.strftime("%a %b %-d, %-I:%M %p")


@dataclass
class Session:
    session_id: str
    student_id: str
    coach: str
    start: datetime
    note: str = ""


@dataclass
class Student:
    student_id: str
    name: str
    email: str
    package: str
    package_type: str
    credits_left: int
    reschedules_used: int
    coach: str
    sessions: list = field(default_factory=list)


@dataclass
class Email:
    id: int
    received: datetime
    sender: str
    body: str


@dataclass
class Data:
    now: datetime
    students: dict          # email address (lower case) -> Student
    sessions: dict          # session_id -> Session
    open_slots: list        # (coach, datetime)
    emails: list            # Email, in inbox order


def load(data_dir: Path) -> Data:
    data_dir = Path(data_dir)
    students = {}
    by_id = {}
    with open(data_dir / "students.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            s = Student(
                student_id=row["student_id"], name=row["name"], email=row["email"].strip().lower(),
                package=row["package"], package_type=row["package_type"],
                credits_left=int(row["credits_left"]), reschedules_used=int(row["reschedules_used"]),
                coach=row["coach"],
            )
            students[s.email] = s
            by_id[s.student_id] = s

    sessions = {}
    with open(data_dir / "sessions.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ses = Session(row["session_id"], row["student_id"], row["coach"], parse_time(row["start"]), row["note"])
            sessions[ses.session_id] = ses
            by_id[ses.student_id].sessions.append(ses)

    open_slots = []
    with open(data_dir / "coach_slots.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            open_slots.append((row["coach"], parse_time(row["start"])))

    inbox = json.loads((data_dir / "inbox.json").read_text(encoding="utf-8"))
    emails = [Email(e["id"], parse_time(e["received"]), e["from"].strip().lower(), e["body"]) for e in inbox["emails"]]

    return Data(now=parse_time(inbox["now"]), students=students, sessions=sessions,
                open_slots=open_slots, emails=emails)
