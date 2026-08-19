import importlib.util
import os
import random
import sys
from pathlib import Path

from email_templates import DEFAULT_LINKEDIN, DEFAULT_RESUME_LINK, pick_template

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("send_hr_emails", ROOT / "send_hr_emails.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

csv_path = ROOT / "Collated_emails - Sheet1.csv"
test_copy = "sudhanshupandey399@gmail.com"
linkedin_url = DEFAULT_LINKEDIN
resume_link = DEFAULT_RESUME_LINK

rows = mod.load_rows(csv_path)
named = [r for r in rows if r["name"] and r["company"]]
row = random.choice(named)

print(f"Company: {row['company']}")
print(f"HR name: {row['name']}")
print(f"HR email: {row['email']}")
subject, body, template_id = pick_template(
    row["company"], row["title"], row["name"], linkedin_url=linkedin_url, resume_link=resume_link
)
print(f"Template: {template_id}")
print(f"Subject: {subject}")
print("---")
print(body)

if len(sys.argv) > 1 and sys.argv[1] == "pick-only":
    sys.exit(0)

sender = os.environ.get("GMAIL_ADDRESS", "").strip()
password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
if not sender or not password:
    raise SystemExit("Set GMAIL_ADDRESS and GMAIL_APP_PASSWORD")

print(f"\nSending to {row['email']} and copy to {test_copy} ...")
for to_addr in (row["email"], test_copy):
    msg, _, template_id = mod.build_message(
        sender,
        to_addr,
        row["company"],
        row["title"],
        row["name"],
        linkedin_url=linkedin_url,
        resume_link=resume_link,
    )
    mod.send_one(sender, password, msg)
    print(f"  sent -> {to_addr} ({template_id})")
