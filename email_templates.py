"""Email templates — edit these when you update your resume or messaging."""

from __future__ import annotations

import random
from typing import Any

DEFAULT_LINKEDIN = "https://www.linkedin.com/in/sudhanshu-pandey-560955147/"
DEFAULT_RESUME_LINK = (
    "https://drive.google.com/file/d/1FatB1KbBbtDX3S-edFSCMn7DDvE6DlH0/view?usp=drive_link"
)

TEMPLATES: list[dict[str, str]] = [
    {
        "id": "direct",
        "subject": "{role} Application - {company}",
        "body": """{greeting}

I am {sender_name}, a Data Scientist reaching out about {role} opportunities at {company}.

LinkedIn: {linkedin_url}
Resume: {resume_link}

Happy to connect if there are relevant openings on your team.

Best regards,
{sender_name}""",
    },
    {
        "id": "brief",
        "subject": "Application for {role} - {company}",
        "body": """{greeting}

{sender_name} here — Data Scientist interested in {role} roles at {company}.

Profile: {linkedin_url}
Resume: {resume_link}

Would love to hear from you if anything aligns.

Thanks,
{sender_name}""",
    },
    {
        "id": "warm",
        "subject": "Interested in {role} roles at {company}",
        "body": """{greeting}

Hope you are doing well. I am {sender_name}, a Data Scientist, and I am keen to explore opportunities at {company}.

You can review my background here:
LinkedIn: {linkedin_url}
Resume: {resume_link}

I would appreciate the chance to connect regarding any suitable openings.

Warm regards,
{sender_name}""",
    },
    {
        "id": "formal",
        "subject": "{sender_name} | {role} | {company}",
        "body": """{greeting}

Please allow me to introduce myself — I am {sender_name}, a Data Scientist with experience in analytics and machine learning. I am writing to inquire about {role} positions at {company}.

LinkedIn profile: {linkedin_url}
Resume: {resume_link}

Thank you for your time. I look forward to hearing from you.

Sincerely,
{sender_name}""",
    },
    {
        "id": "connect",
        "subject": "{role} opportunity at {company}",
        "body": """{greeting}

I came across {company} and wanted to reach out regarding {role} opportunities. I am {sender_name}, a Data Scientist, and I believe my background could be a good fit.

LinkedIn: {linkedin_url}
Resume: {resume_link}

Open to a quick conversation if your team is hiring.

Best,
{sender_name}""",
    },
    {
        "id": "value",
        "subject": "Data Scientist profile for {company}",
        "body": """{greeting}

I am {sender_name}, a Data Scientist focused on turning data into actionable insights. I am exploring {role} roles at {company} and wanted to share my profile.

LinkedIn: {linkedin_url}
Resume: {resume_link}

Please let me know if there is a fit on your team — happy to share more details.

Regards,
{sender_name}""",
    },
]


def greeting(name: str, company: str) -> str:
    if name:
        return f"Dear {name},"
    if company:
        return f"Dear Hiring Team at {company},"
    return "Dear Hiring Team,"


def build_from_template(
    template: dict[str, str],
    *,
    company: str,
    title: str,
    name: str,
    sender_name: str = "Sudhanshu Pandey",
    linkedin_url: str = DEFAULT_LINKEDIN,
    resume_link: str = DEFAULT_RESUME_LINK,
) -> tuple[str, str, str]:
    role = title or "Data Scientist"
    company_label = company or "your organization"
    ctx: dict[str, Any] = {
        "greeting": greeting(name, company),
        "sender_name": sender_name,
        "role": role,
        "company": company_label,
        "linkedin_url": linkedin_url,
        "resume_link": resume_link,
    }
    subject = template["subject"].format(**ctx)
    body = template["body"].format(**ctx)
    return subject, body, template["id"]


def pick_template(
    company: str,
    title: str,
    name: str,
    sender_name: str = "Sudhanshu Pandey",
    linkedin_url: str = DEFAULT_LINKEDIN,
    resume_link: str = DEFAULT_RESUME_LINK,
    template_id: str | None = None,
) -> tuple[str, str, str]:
    if template_id:
        match = next((t for t in TEMPLATES if t["id"] == template_id), None)
        template = match or random.choice(TEMPLATES)
    else:
        template = random.choice(TEMPLATES)
    return build_from_template(
        template,
        company=company,
        title=title,
        name=name,
        sender_name=sender_name,
        linkedin_url=linkedin_url,
        resume_link=resume_link,
    )
