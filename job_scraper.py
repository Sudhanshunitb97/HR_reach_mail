"""
India-focused job scraper for Data Scientist / ML roles.
Sources: Himalayas (country=IN), filtered remote boards.
"""

import csv
import json
import time
from datetime import datetime

import requests

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9",
}

INDIA_MARKERS = (
    "india",
    "indian",
    "bengaluru",
    "bangalore",
    "hyderabad",
    "mumbai",
    "pune",
    "delhi",
    "ncr",
    "gurugram",
    "gurgaon",
    "noida",
    "chennai",
    "kolkata",
    "ahmedabad",
    "remote (india)",
    "work from home (india)",
)

SEARCH_TERMS = [
    "data scientist",
    "data science",
    "machine learning engineer",
    "ml engineer",
    "ai engineer",
]

OUTPUT_CSV = "jobs_india.csv"
OUTPUT_JSON = "jobs_india.json"


def is_india_job(location: str) -> bool:
    loc = (location or "").lower()
    return any(marker in loc for marker in INDIA_MARKERS)


def format_himalayas_job(job: dict) -> dict:
    loc = job.get("locationRestrictions")
    if isinstance(loc, list):
        loc = ", ".join(loc)

    salary = "Not listed"
    if job.get("minSalary") or job.get("maxSalary"):
        currency = job.get("currency") or "USD"
        salary = f"{currency} {job.get('minSalary', '?')} - {job.get('maxSalary', '?')}"

    posted = ""
    if job.get("pubDate"):
        posted = datetime.fromtimestamp(job["pubDate"]).strftime("%Y-%m-%d")

    return {
        "title": job.get("title"),
        "company": job.get("companyName"),
        "location": loc or "India",
        "url": job.get("applicationLink") or job.get("guid", ""),
        "source": "Himalayas",
        "posted": posted,
        "salary": salary,
    }


def fetch_himalayas_india(max_pages: int = 5) -> list[dict]:
    """Fetch India-filtered jobs from Himalayas API."""
    jobs = []
    for term in SEARCH_TERMS:
        for page in range(1, max_pages + 1):
            try:
                resp = requests.get(
                    "https://himalayas.app/jobs/api/search",
                    params={"q": term, "country": "IN", "page": page},
                    headers=HEADERS,
                    timeout=30,
                )
                resp.raise_for_status()
                data = resp.json()
                batch = data.get("jobs", [])
                if not batch:
                    break

                for job in batch:
                    formatted = format_himalayas_job(job)
                    if is_india_job(formatted["location"]) or formatted["location"] == "India":
                        jobs.append(formatted)

                if page * data.get("limit", 20) >= data.get("totalCount", 0):
                    break
                time.sleep(0.4)
            except Exception as e:
                print(f"[Himalayas] Error '{term}' page {page}: {e}")
                break
    return jobs


def fetch_remotejobs_india() -> list[dict]:
    """Fetch data science jobs and keep India-friendly listings."""
    jobs = []
    try:
        resp = requests.get(
            "https://remotejobs.org/api/v1/jobs",
            params={"category": "data-science", "limit": 50, "q": "india"},
            headers=HEADERS,
            timeout=30,
        )
        resp.raise_for_status()
        for job in resp.json().get("data", []):
            location = job.get("location") or ""
            if not is_india_job(location):
                continue
            company = job.get("company") or {}
            jobs.append(
                {
                    "title": job.get("title"),
                    "company": company.get("name", "Unknown"),
                    "location": location,
                    "url": job.get("apply_url") or job.get("url"),
                    "source": "RemoteJobs.org",
                    "posted": (job.get("posted_at") or "")[:10],
                    "salary": job.get("salary_text") or "Not listed",
                }
            )
    except Exception as e:
        print(f"[RemoteJobs.org] Error: {e}")
    return jobs


def dedupe(jobs: list[dict]) -> list[dict]:
    seen = set()
    unique = []
    for j in jobs:
        title = (j.get("title") or "").lower()
        company = (j.get("company") or "").lower()
        url = j.get("url") or ""
        key = (title, company, url)
        if key not in seen and title:
            seen.add(key)
            unique.append(j)
    return unique


def save_results(jobs: list[dict]) -> None:
    fields = ["title", "company", "location", "salary", "posted", "source", "url"]
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(jobs)

    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(jobs, f, indent=2, ensure_ascii=False)

    print(f"\nSaved {len(jobs)} India jobs to {OUTPUT_CSV} and {OUTPUT_JSON}")


def main():
    print("Scraping India Data Scientist / ML jobs...\n")
    all_jobs = []

    print("-> Himalayas (India filter)...")
    himalayas = fetch_himalayas_india(max_pages=5)
    print(f"  Found {len(himalayas)} jobs")
    all_jobs.extend(himalayas)

    print("-> RemoteJobs.org (India keyword filter)...")
    remote = fetch_remotejobs_india()
    print(f"  Found {len(remote)} jobs")
    all_jobs.extend(remote)

    all_jobs = dedupe(all_jobs)
    save_results(all_jobs)

    print("\n--- Top 20 India Jobs ---")
    for i, j in enumerate(all_jobs[:20], 1):
        print(f"{i}. {j['title']} @ {j['company']}")
        print(f"   {j['location']} | {j['salary']} | {j['url']}\n")


if __name__ == "__main__":
    main()
