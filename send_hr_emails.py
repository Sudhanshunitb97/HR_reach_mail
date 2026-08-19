"""
Send a resume to HR emails listed in a CSV.

Gmail setup:
  1. Turn on 2-Step Verification
  2. Create an App Password: https://myaccount.google.com/apppasswords
  3. Set it in PowerShell for this session:

       $env:GMAIL_ADDRESS = "you@gmail.com"
       $env:GMAIL_APP_PASSWORD = "xxxx xxxx xxxx xxxx"

Safety:
  Default is a dry run. Use --test-to to send one real email to yourself first.
  Only use --send-all after the test looks good.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import smtplib
import ssl
import sys
import time
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from email_templates import DEFAULT_LINKEDIN, DEFAULT_RESUME_LINK, pick_template


EMAIL_HEADERS = ("email", "emails", "hr_email", "mail", "e-mail")
NAME_HEADERS = ("name", "hr_name", "recruiter", "contact", "hr name")
COMPANY_HEADERS = ("company", "organisation", "organization", "firm", "company name")
ROLE_HEADERS = ("title", "role", "job", "position")

GENERIC_LOCALS = {
    "career",
    "careers",
    "hr",
    "hiring",
    "info",
    "hello",
    "contact",
    "jobs",
    "recruitment",
    "recruiting",
    "admin",
    "support",
    "team",
    "hire",
    "ops",
    "talent",
    "noreply",
    "no-reply",
    "productanalyticshiring",
    "letsbuildit",
}
GENERIC_PREFIXES = ("hr.", "career.", "careers.", "jobs.", "talent.")
DOMAIN_SUFFIXES = (
    "com",
    "co",
    "in",
    "io",
    "ai",
    "net",
    "org",
    "uk",
    "us",
    "tech",
    "live",
    "ie",
    "app",
    "www",
    "mail",
)
COMPANY_ALIASES = {
    "pw": "Physics Wallah",
    "e-solutionsinc": "e-Solutions",
    "tigeranalytics": "Tiger Analytics",
    "exlservice": "EXL",
    "deloitte": "Deloitte",
    "zomato": "Zomato",
    "naukri": "Naukri.com",
    "marico": "Marico",
    "biocon": "Biocon",
    "metlife": "MetLife",
    "bain": "Bain & Company",
    "amdocs": "Amdocs",
    "iqvia": "IQVIA",
    "xpressbees": "XpressBees",
    "peopletech": "PeopleTech",
    "lendingkart": "Lendingkart",
    "finagg": "FinAgg",
    "droom": "Droom",
    "apnamart": "Apna Mart",
    "virgio": "Virgio",
    "huquo": "HuQuo",
    "ey": "EY",
    "ampf": "Ameriprise Financial",
    "eclerx": "eClerx",
    "conduent": "Conduent",
    "ocrolus": "Ocrolus",
    "nuvama": "Nuvama",
}

LOG_FIELDS = (
    "sent_at",
    "email",
    "hr_name",
    "company",
    "template_id",
    "subject",
    "status",
    "error",
    "batch_id",
)


def _pick(row: dict[str, str], candidates: tuple[str, ...]) -> str:
    lowered = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
    for key in candidates:
        if lowered.get(key):
            return lowered[key]
    return ""


def split_email_addresses(raw: str) -> list[str]:
    parts = re.split(r"[,;\n]+", raw.strip())
    emails: list[str] = []
    for part in parts:
        addr = part.strip().strip('"').strip("'")
        if "@" in addr:
            emails.append(addr)
    return emails


def _local_part(email: str) -> str:
    return email.split("@", 1)[0].lower()


def _domain_label(email: str) -> str:
    domain = email.split("@", 1)[1].lower().strip()
    parts = [p for p in domain.split(".") if p not in DOMAIN_SUFFIXES]
    if parts:
        return parts[0]
    return domain.split(".")[0]


def is_generic_inbox(email: str) -> bool:
    local = _local_part(email)
    if local in GENERIC_LOCALS:
        return True
    if any(local.startswith(prefix) for prefix in GENERIC_PREFIXES):
        return True
    return "hiring" in local or "recruit" in local


def name_from_email(email: str) -> str:
    if is_generic_inbox(email):
        return ""

    local = _local_part(email)
    local = re.sub(r"\d+$", "", local)
    local = re.sub(r"\d+", "", local)
    parts = [p for p in re.split(r"[._+-]+", local) if p and p not in {"c", "hr", "admin"}]
    if not parts:
        return ""

    first = parts[0].capitalize()
    if len(first) == 1 and len(parts) > 1:
        first = parts[1].capitalize()
    return first


def company_from_email(email: str) -> str:
    label = _domain_label(email)
    if label in COMPANY_ALIASES:
        return COMPANY_ALIASES[label]

    cleaned = label.replace("-", " ").replace("_", " ")
    for suffix in (
        "technologies",
        "technology",
        "solutions",
        "consulting",
        "services",
        "infotech",
        "systems",
        "global",
        "group",
    ):
        if cleaned.endswith(suffix) and len(cleaned) > len(suffix) + 2:
            base = cleaned[: -len(suffix)].strip()
            return f"{base.title()} {suffix.title()}"

    return cleaned.title()


def enrich_row(row: dict[str, str]) -> dict[str, str]:
    email = row["email"]
    name = row["name"] or name_from_email(email)
    company = row["company"] or company_from_email(email)
    return {**row, "name": name, "company": company}


def load_rows(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise SystemExit(f"No header row in {csv_path}")
        rows = []
        seen: set[str] = set()
        for raw in reader:
            raw_email = _pick(raw, EMAIL_HEADERS)
            if not raw_email:
                continue
            for email in split_email_addresses(raw_email):
                key = email.lower()
                if key in seen:
                    continue
                seen.add(key)
                rows.append(
                    enrich_row(
                        {
                            "email": email,
                            "name": _pick(raw, NAME_HEADERS),
                            "company": _pick(raw, COMPANY_HEADERS),
                            "title": _pick(raw, ROLE_HEADERS),
                        }
                    )
                )
    if not rows:
        raise SystemExit(
            f"No email addresses found in {csv_path}. "
            "Expected a column named email / hr_email / mail."
        )
    return rows


def load_sent(progress_file: Path) -> set[str]:
    if not progress_file.is_file():
        return set()
    try:
        data = json.loads(progress_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return set()
    return {email.lower() for email in data.get("sent", [])}


def save_sent(progress_file: Path, sent: set[str]) -> None:
    progress_file.parent.mkdir(parents=True, exist_ok=True)
    progress_file.write_text(
        json.dumps({"sent": sorted(sent)}, indent=2),
        encoding="utf-8",
    )


def pending_rows(rows: list[dict[str, str]], sent: set[str]) -> list[dict[str, str]]:
    return [row for row in rows if row["email"].lower() not in sent]


def sleep_between(min_delay: float, max_delay: float, fixed_delay: float) -> None:
    if max_delay > 0 and max_delay >= min_delay:
        time.sleep(random.uniform(min_delay, max_delay))
    elif fixed_delay > 0:
        time.sleep(fixed_delay)


def print_progress(current: int, total: int, overall_sent: int, overall_total: int) -> None:
    width = 36
    if total <= 0:
        batch_bar = "-" * width
        batch_pct = 0.0
    else:
        filled = int(width * current / total)
        batch_bar = "#" * filled + "-" * (width - filled)
        batch_pct = 100 * current / total

    if overall_total <= 0:
        overall_pct = 0.0
    else:
        overall_pct = 100 * overall_sent / overall_total

    sys.stdout.write(
        f"\rBatch [{batch_bar}] {current}/{total} ({batch_pct:.1f}%) | "
        f"Campaign {overall_sent}/{overall_total} ({overall_pct:.1f}%)"
    )
    sys.stdout.flush()


class SendLogger:
    def __init__(self, log_file: Path) -> None:
        self.log_file = log_file
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        if not self.log_file.is_file():
            with self.log_file.open("w", newline="", encoding="utf-8") as f:
                csv.DictWriter(f, fieldnames=LOG_FIELDS).writeheader()

    def write(
        self,
        *,
        email: str,
        hr_name: str,
        company: str,
        template_id: str,
        subject: str,
        status: str,
        error: str = "",
        batch_id: str = "",
    ) -> None:
        row = {
            "sent_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
            "email": email,
            "hr_name": hr_name,
            "company": company,
            "template_id": template_id,
            "subject": subject,
            "status": status,
            "error": error,
            "batch_id": batch_id,
        }
        with self.log_file.open("a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=LOG_FIELDS).writerow(row)


def build_message(
    sender: str,
    to_addr: str,
    company: str,
    title: str,
    name: str,
    sender_name: str = "Sudhanshu Pandey",
    linkedin_url: str = DEFAULT_LINKEDIN,
    resume_link: str = DEFAULT_RESUME_LINK,
    resume: Path | None = None,
    template_id: str | None = None,
) -> tuple[EmailMessage, str, str]:
    subject, body, chosen_template = pick_template(
        company,
        title,
        name,
        sender_name=sender_name,
        linkedin_url=linkedin_url,
        resume_link=resume_link,
        template_id=template_id,
    )

    msg = EmailMessage()
    msg["From"] = formataddr((sender_name, sender))
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg.set_content(body)

    if resume and resume.is_file():
        msg.add_attachment(
            resume.read_bytes(),
            maintype="application",
            subtype="pdf" if resume.suffix.lower() == ".pdf" else "octet-stream",
            filename=resume.name,
        )
    return msg, subject, chosen_template


def send_one(sender: str, password: str, msg: EmailMessage) -> None:
    context = ssl.create_default_context()
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as smtp:
        smtp.starttls(context=context)
        smtp.login(sender, password.replace(" ", ""))
        smtp.send_message(msg)


def main() -> int: 
    parser = argparse.ArgumentParser(description="Email HR contacts from a CSV.")
    parser.add_argument("--csv", required=True, help="Path to CSV with an email column")
    parser.add_argument(
        "--linkedin",
        default=DEFAULT_LINKEDIN,
        help="LinkedIn profile URL to include in the email body",
    )
    parser.add_argument(
        "--resume-link",
        default=DEFAULT_RESUME_LINK,
        help="Google Drive (or other) link to your resume PDF",
    )
    parser.add_argument(
        "--resume",
        help="Optional local resume file to attach (usually omit; use --resume-link instead)",
    )
    parser.add_argument("--from-email", default=os.environ.get("GMAIL_ADDRESS", ""))
    parser.add_argument(
        "--test-to",
        help="Send one real email to this address (usually your own inbox)",
    )
    parser.add_argument(
        "--send-all",
        action="store_true",
        help="Send to every email in the CSV (use only after a successful test)",
    )
    parser.add_argument("--delay", type=float, default=3.0, help="Seconds between emails")
    parser.add_argument(
        "--random-delay",
        metavar="MIN-MAX",
        help="Random pause between emails in seconds, e.g. 3-12",
    )
    parser.add_argument(
        "--max",
        type=int,
        default=0,
        help="Send at most N unsent emails this run (0 = no limit)",
    )
    parser.add_argument(
        "--progress-file",
        default="sent_progress.json",
        help="Track already-sent emails so batches do not repeat",
    )
    parser.add_argument(
        "--shuffle",
        action="store_true",
        help="Randomize recipient order for this batch",
    )
    parser.add_argument(
        "--log-file",
        default="send_log.csv",
        help="CSV audit log of every send attempt (success and failure)",
    )
    parser.add_argument(
        "--preview",
        type=int,
        default=0,
        metavar="N",
        help="Print N sample personalized emails and exit",
    )
    args = parser.parse_args()

    csv_path = Path(args.csv).expanduser()
    resume = Path(args.resume).expanduser() if args.resume else None
    if not csv_path.is_file():
        raise SystemExit(f"CSV not found: {csv_path}")
    if resume and not resume.is_file():
        raise SystemExit(f"Resume not found: {resume}")

    sender = args.from_email.strip()
    password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
    progress_file = Path(args.progress_file).expanduser()
    if not progress_file.is_absolute():
        progress_file = Path.cwd() / progress_file
    log_file = Path(args.log_file).expanduser()
    if not log_file.is_absolute():
        log_file = Path.cwd() / log_file
    logger = SendLogger(log_file)
    batch_id = datetime.now().strftime("%Y%m%d_%H%M%S")

    min_delay = max_delay = 0.0
    if args.random_delay:
        parts = args.random_delay.split("-", 1)
        if len(parts) != 2:
            raise SystemExit("--random-delay must look like 3-12")
        min_delay, max_delay = float(parts[0]), float(parts[1])

    rows = load_rows(csv_path)
    sent = load_sent(progress_file)
    queue = pending_rows(rows, sent)
    if args.shuffle:
        random.shuffle(queue)
    if args.max and args.max > 0:
        queue = queue[: args.max]

    print(f"Found {len(rows)} email(s) in {csv_path.name}")
    print(f"Already sent: {len(sent)} | Pending: {len(pending_rows(rows, sent))}")
    if args.max and args.max > 0:
        print(f"This run will send up to {len(queue)} email(s)")
    for i, row in enumerate(rows[:10], 1):
        print(
            f"  {i}. {row['email']} | "
            f"{row['name'] or 'Hiring Team'} | "
            f"{row['company'] or 'Unknown company'}"
        )
    if len(rows) > 10:
        print(f"  ... and {len(rows) - 10} more")

    if args.preview:
        count = min(args.preview, len(rows))
        print(f"\nPreview of {count} personalized email(s):\n")
        for row in rows[:count]:
            subject, body, template_id = pick_template(
                row["company"],
                row["title"],
                row["name"],
                linkedin_url=args.linkedin,
                resume_link=args.resume_link,
            )
            print("=" * 60)
            print(f"To: {row['email']}")
            print(f"Template: {template_id}")
            print(f"Subject: {subject}")
            print("-" * 60)
            print(body)
            print()
        return 0

    if not args.test_to and not args.send_all:
        print("\nDry run only. No email was sent.")
        print("Next: python send_hr_emails.py --csv PATH --test-to you@gmail.com")
        return 0

    if not sender:
        raise SystemExit("Set --from-email or $env:GMAIL_ADDRESS")
    if not password:
        raise SystemExit(
            "Set $env:GMAIL_APP_PASSWORD to a Gmail App Password "
            "(not your normal Gmail password)."
        )

    if args.test_to:
        sample = rows[0]
        msg, subject, template_id = build_message(
            sender,
            args.test_to,
            sample["company"],
            sample["title"],
            sample["name"],
            linkedin_url=args.linkedin,
            resume_link=args.resume_link,
            resume=resume,
        )
        print(f"\nSending TEST email to {args.test_to} (template: {template_id}) ...")
        try:
            send_one(sender, password, msg)
            logger.write(
                email=args.test_to,
                hr_name=sample["name"],
                company=sample["company"],
                template_id=template_id,
                subject=subject,
                status="success",
                batch_id=batch_id,
            )
        except Exception as exc:
            logger.write(
                email=args.test_to,
                hr_name=sample["name"],
                company=sample["company"],
                template_id=template_id,
                subject=subject,
                status="failed",
                error=str(exc),
                batch_id=batch_id,
            )
            raise
        print("Test sent. Check that inbox (and spam) before using --send-all.")
        return 0

    overall_total = len(rows)
    success_count = 0
    fail_count = 0
    print(f"\nSending {len(queue)} email(s) from {sender} ...")
    for i, row in enumerate(queue, 1):
        msg, subject, template_id = build_message(
            sender,
            row["email"],
            row["company"],
            row["title"],
            row["name"],
            linkedin_url=args.linkedin,
            resume_link=args.resume_link,
            resume=resume,
        )
        print_progress(i - 1, len(queue), len(sent), overall_total)
        try:
            send_one(sender, password, msg)
            sent.add(row["email"].lower())
            save_sent(progress_file, sent)
            logger.write(
                email=row["email"],
                hr_name=row["name"],
                company=row["company"],
                template_id=template_id,
                subject=subject,
                status="success",
                batch_id=batch_id,
            )
            success_count += 1
        except Exception as exc:
            logger.write(
                email=row["email"],
                hr_name=row["name"],
                company=row["company"],
                template_id=template_id,
                subject=subject,
                status="failed",
                error=str(exc),
                batch_id=batch_id,
            )
            fail_count += 1
            print(f"\n  FAILED {row['email']}: {exc}")

        print_progress(i, len(queue), len(sent), overall_total)
        if i < len(queue):
            sleep_between(min_delay, max_delay, args.delay)

    print()
    print(f"Batch done. Success: {success_count} | Failed: {fail_count}")
    print(f"Campaign total sent: {len(sent)} / {overall_total}")
    if overall_total:
        print_progress(len(sent), overall_total, len(sent), overall_total)
        print()
    print(f"Log saved to: {log_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
