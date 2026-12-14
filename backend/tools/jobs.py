
import os
import re
import requests

from dotenv import load_dotenv
from langchain_core.tools import tool


load_dotenv()

ADZUNA_APP_ID = os.getenv("ADZUNA_APP_ID")
ADZUNA_APP_KEY = os.getenv("ADZUNA_APP_KEY")

BASE_URL = "https://api.adzuna.com/v1/api/jobs/in/search"


def normalize_text(value):
    """Normalize text for reliable matching."""

    if not isinstance(value, str):
        return ""

    return re.sub(r"\s+", " ", value.lower()).strip()


def extract_role_terms(role):
    """Extract meaningful terms from a job role."""

    ignored_words = {
        "and", "or", "the", "a", "an", "for", "in",
        "on", "at", "to", "with", "of", "job",
        "jobs", "senior", "junior", "mid", "mid-level",
        "entry", "lead", "principal", "staff",
    }

    words = re.findall(r"[a-zA-Z0-9+#.]+", normalize_text(role))

    return [
        word for word in words
        if word not in ignored_words and len(word) > 1
    ]


def is_relevant(job, role):
    """Check whether a job is relevant to the requested role."""

    title = normalize_text(job.get("title"))
    description = normalize_text(job.get("description"))

    terms = extract_role_terms(role)

    if not terms:
        return True

    title_matches = sum(
        1 for term in terms if term in title
    )

    combined_text = title + " " + description

    total_matches = sum(
        1 for term in terms if term in combined_text
    )

    if len(terms) <= 2:
        return title_matches >= 1 or total_matches == len(terms)

    required_matches = max(2, round(len(terms) * 0.6))

    return (
        title_matches >= 1
        and total_matches >= required_matches
    )


def get_job_key(job):
    """Generate a stable key for duplicate detection."""

    url = job.get("url")

    if url:
        return url.split("#")[0].strip().lower()

    return "|".join([
        normalize_text(job.get("title")),
        normalize_text(job.get("company")),
        normalize_text(job.get("location")),
        str(job.get("created", "")),
    ])


def deduplicate_jobs(jobs):
    """Remove duplicate job postings."""

    unique_jobs = []
    seen = set()

    for job in jobs:
        key = get_job_key(job)

        if key in seen:
            continue

        seen.add(key)
        unique_jobs.append(job)

    return unique_jobs



def normalize_job(job):
    """Convert an Adzuna result into the application's job format."""

    company_data = job.get("company") or {}
    location_data = job.get("location") or {}

    predicted_value = job.get("salary_is_predicted", False)

    if isinstance(predicted_value, str):
        is_predicted = predicted_value.strip().lower() in {
            "1", "true", "yes"
        }
    else:
        is_predicted = bool(predicted_value)

    return {
        "title": job.get("title") or "Unknown title",
        "company": company_data.get("display_name") or "Unknown company",
        "location": location_data.get("display_name") or "Unknown location",

        "salary_min": job.get("salary_min"),
        "salary_max": job.get("salary_max"),
        "salary_is_predicted": is_predicted,

        "salary_currency": "INR",

        # Adzuna's job-search response does not specify
        # the salary payment period.
        "salary_period": None,

        "description": job.get("description") or "",
        "url": job.get("redirect_url"),
        "created": job.get("created"),
    }


def fetch_adzuna_page(role, location, page):
    """Fetch one page of results from Adzuna."""

    if not ADZUNA_APP_ID or not ADZUNA_APP_KEY:
        raise ValueError(
            "Missing ADZUNA_APP_ID or ADZUNA_APP_KEY in .env file"
        )

    url = f"{BASE_URL}/{page}"

    params = {
        "app_id": ADZUNA_APP_ID,
        "app_key": ADZUNA_APP_KEY,
        "results_per_page": 50,
        "what": role,
        "where": location,
        "content-type": "application/json",
    }

    response = requests.get(
        url,
        params=params,
        timeout=30,
    )

    response.raise_for_status()

    data = response.json()

    return data.get("results", [])


def search_jobs(role, location, max_pages=10):
    """Search Adzuna and return relevant, unique job postings."""

    all_jobs = []

    total_retrieved = 0

    for page in range(1, max_pages + 1):

        try:
            results = fetch_adzuna_page(
                role=role,
                location=location,
                page=page,
            )

        except requests.RequestException as error:
            print(
                f"Adzuna API error on page {page}: {error}"
            )
            break

        if not results:
            break

        total_retrieved += len(results)

        for result in results:
            normalized = normalize_job(result)

            if is_relevant(normalized, role):
                all_jobs.append(normalized)

        print(
            f"Adzuna page {page}: "
            f"{len(results)} postings retrieved"
        )

    unique_jobs = deduplicate_jobs(all_jobs)

    print(f"Total retrieved: {total_retrieved}")
    print(f"Relevant unique postings: {len(unique_jobs)}")
    print(
        f"Filtered postings: "
        f"{total_retrieved - len(unique_jobs)}"
    )

    return unique_jobs


@tool
def search_adzuna_jobs(role: str, location: str):
    """
    Search Adzuna India for job postings matching a role and location.

    Returns normalized job postings with salary metadata.
    """

    return search_jobs(
        role=role,
        location=location,
        max_pages=10,
    )
