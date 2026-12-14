
from collections import Counter
from typing import List

from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain_google_genai import ChatGoogleGenerativeAI


load_dotenv()

# PYDANTIC OUTPUT MODELS

class JobSkillResult(BaseModel):
    job_index: int
    skills: List[str] = Field(default_factory=list)


class BatchSkillResult(BaseModel):
    results: List[JobSkillResult] = Field(default_factory=list)

# GEMINI MODEL

model = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite",

)

structured_model = model.with_structured_output(
    BatchSkillResult
)

# SKILL NORMALIZATION

def normalize_skill(skill):

    if not isinstance(skill, str):
        return ""

    skill = skill.strip().lower()

    if not skill:
        return ""

    canonical_names = {
        "microsoft excel": "excel",
        "excel spreadsheet": "excel",
        "postgres": "postgresql",
        "powerbi": "power bi",
        "microsoft power bi": "power bi",
        "js": "javascript",
        "java script": "javascript",
        "nodejs": "node.js",
        "node js": "node.js",
        "amazon web services": "aws",
        "amazon aws": "aws",
        "reactjs": "react",
        "react.js": "react",
        "k8s": "kubernetes",
        "google cloud platform": "google cloud",
        "gcp": "google cloud",
    }

    return canonical_names.get(skill, skill)

# DETAILED SKILL ANALYSIS

def analyze_skills_detailed(
    jobs,
    batch_size=200,
    description_limit=1500,
):
    """
    Extract skills and track per-posting processing coverage.

    A posting is counted as analyzed only when Gemini returns
    a valid result with its correct posting index.

    A successfully analyzed posting with an empty skills list
    is different from a posting that was not analyzed.
    """

    total_jobs = len(jobs)

    skill_counter = Counter()

    analyzed_indices = set()
    postings_with_skills = set()

    successful_batches = 0
    failed_batches = 0

    if total_jobs == 0:
        return {
            "total_postings": 0,
            "analyzed_postings": 0,
            "postings_with_skills": 0,
            "postings_without_skills": 0,
            "unprocessed_postings": 0,
            "coverage_percentage": 0.0,
            "skill_presence_percentage": 0.0,
            "successful_batches": 0,
            "failed_batches": 0,
            "analysis_status": "not_run",
            "top_skills": [],
        }

    for start in range(0, total_jobs, batch_size):

        batch = jobs[start:start + batch_size]

        print(
            f"Analysing skills: "
            f"{start + 1} to {start + len(batch)} "
            f"of {total_jobs}"
        )

        batch_text = []

        for index, job in enumerate(batch):

            description = (
                job.get("description") or ""
            ).strip()

            description = description[:description_limit]

            batch_text.append(
                f"""
POSTING INDEX: {index}
JOB TITLE: {job.get('title', '')}
DESCRIPTION:
{description}
"""
            )

        prompt = """
You are analysing job postings for a talent market report.

Extract technical skills, tools, technologies, platforms,
and professional competencies from EACH job posting.

Rules:
1. Analyse every posting independently.
2. Return one result for each posting index.
3. Use the exact posting index provided.
4. Return each skill only once per posting.
5. Use canonical industry-standard skill names.
6. Merge spelling variations and abbreviations.
7. Postgres and PostgreSQL mean PostgreSQL.
8. PowerBI and Microsoft Power BI mean Power BI.
9. JS and Java Script mean JavaScript.
10. NodeJS and Node JS mean Node.js.
11. Do not merge distinct technologies.
12. Do not include job titles, company names,
    or general responsibilities.
13. Do not invent skills unsupported by the posting.
14. If a posting contains no identifiable skills,
    return an empty skills list for that index.
15. Do not omit a posting just because it has no skills.

Return structured results for all postings.

POSTINGS:
""" + "\n".join(batch_text)

        try:

            response = structured_model.invoke(prompt)

            successful_batches += 1

        except Exception as error:

            failed_batches += 1

            print(
                f"Skill extraction failed for batch "
                f"{start + 1}-{start + len(batch)}: {error}"
            )

            continue

        batch_indices_seen = set()

        for result in response.results:

            index = result.job_index

            if (
                isinstance(index, bool)
                or not isinstance(index, int)
                or index < 0
                or index >= len(batch)
            ):
                continue

            # Ignore duplicate model results for the same posting.
            if index in batch_indices_seen:
                continue

            batch_indices_seen.add(index)

            global_index = start + index

            analyzed_indices.add(global_index)

            unique_skills = {
                normalize_skill(skill)
                for skill in result.skills
                if isinstance(skill, str)
                and normalize_skill(skill)
            }

            if unique_skills:
                postings_with_skills.add(global_index)

            for skill in unique_skills:
                skill_counter[skill] += 1

    analyzed_count = len(analyzed_indices)

    with_skills_count = len(postings_with_skills)

    without_skills_count = (
        analyzed_count - with_skills_count
    )

    unprocessed_count = (
        total_jobs - analyzed_count
    )

    coverage_percentage = round(
        (analyzed_count / total_jobs) * 100,
        1,
    )

    skill_presence_percentage = round(
        (with_skills_count / total_jobs) * 100,
        1,
    )

    top_skills = []

    for skill, count in skill_counter.most_common(20):

        demand_percentage = round(
            (count / total_jobs) * 100,
            1,
        )

        top_skills.append({
            "skill": skill,
            "postings": count,
            "demand_percentage": demand_percentage,
        })

    if failed_batches == 0 and unprocessed_count == 0:
        status = "complete"

    elif analyzed_count > 0:
        status = "partial"

    else:
        status = "failed"

    return {
        "total_postings": total_jobs,
        "analyzed_postings": analyzed_count,
        "postings_with_skills": with_skills_count,
        "postings_without_skills": without_skills_count,
        "unprocessed_postings": unprocessed_count,
        "coverage_percentage": coverage_percentage,
        "skill_presence_percentage": skill_presence_percentage,
        "successful_batches": successful_batches,
        "failed_batches": failed_batches,
        "analysis_status": status,
        "top_skills": top_skills,
    }

# BACKWARD-COMPATIBLE SKILL ANALYSIS

def analyze_skills(jobs):
    """
    Preserve the previous list-returning interface.

    Existing callers can continue using analyze_skills(jobs).
    New market-analysis code should use analyze_skills_detailed().
    """

    result = analyze_skills_detailed(jobs)

    return result["top_skills"]
