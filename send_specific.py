import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("send_hr_emails", ROOT / "send_hr_emails.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

sender = os.environ.get("GMAIL_ADDRESS", "").strip()
password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
if not sender or not password:
    raise SystemExit("Set GMAIL_ADDRESS and GMAIL_APP_PASSWORD")

hr_email = "katyayani.kshatr@tigeranalytics.com"
test_copy = "sudhanshupandey399@gmail.com"
row = mod.enrich_row({"email": hr_email, "name": "", "company": "", "title": ""})

print(f"Company: {row['company']}")
print(f"HR name: {row['name']}")
print(f"HR email: {hr_email}")

for to_addr in (hr_email, test_copy):
    msg, subject, template_id = mod.build_message(
        sender,
        to_addr,
        row["company"],
        row["title"],
        row["name"],
    )
    print(f"Sending to {to_addr} (template: {template_id}) ...")
    mod.send_one(sender, password, msg)
    print(f"  sent -> {to_addr}")
