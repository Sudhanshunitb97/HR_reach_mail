import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PB_DOMAIN = re.compile(
    r"(pbpartners|policybazaar|paisabazaar|pbfintech|pbpartner)\.",
    re.I,
)


def is_pb_email(email: str) -> bool:
    return bool(PB_DOMAIN.search(email.strip().lower()))


def split_emails(raw: str) -> list[str]:
    parts = re.split(r"[,;\n]+", raw.strip())
    emails: list[str] = []
    for part in parts:
        addr = part.strip().strip('"').strip("'")
        if "@" in addr:
            emails.append(addr)
    return emails


def clean_expanded() -> list[str]:
    path = ROOT / "Collated_emails_expanded.csv"
    removed: list[str] = []
    kept: list[dict[str, str]] = []

    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if is_pb_email(row["email"]):
                removed.append(row["email"])
            else:
                kept.append(row)

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["email", "hr_name", "company"])
        writer.writeheader()
        writer.writerows(kept)

    return removed


def clean_original() -> list[str]:
    path = ROOT / "Collated_emails - Sheet1.csv"
    removed: list[str] = []
    kept: list[dict[str, str]] = []

    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            emails = split_emails(row.get("Email", ""))
            kept_emails = [e for e in emails if not is_pb_email(e)]
            for email in emails:
                if is_pb_email(email):
                    removed.append(email)
            if kept_emails:
                kept.append({"Email": ", ".join(kept_emails)})

    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["Email"])
        writer.writeheader()
        writer.writerows(kept)

    return removed


if __name__ == "__main__":
    removed_exp = clean_expanded()
    removed_orig = clean_original()
    unique = sorted(set(removed_exp + removed_orig), key=str.lower)

    print(f"Removed {len(unique)} PB email(s):")
    for email in unique:
        print(f"  - {email}")

    exp_count = sum(1 for _ in open(ROOT / "Collated_emails_expanded.csv", encoding="utf-8")) - 1
    orig_count = sum(1 for _ in open(ROOT / "Collated_emails - Sheet1.csv", encoding="utf-8-sig")) - 1
    print(f"Collated_emails_expanded.csv rows now: {exp_count}")
    print(f"Collated_emails - Sheet1.csv rows now: {orig_count}")
