
from collections import Counter
from datetime import datetime, timedelta, timezone
import re

from agent.analysis import analyze_salary
from agent.skills_analysis import analyze_skills_detailed

# CONFIGURATION

SENIORITY_LEVELS = [
    "Intern",
    "Entry-level",
    "Mid-level",
    "Senior",
    "Lead/Principal",
    "Manager/Director",
    "Unclassified",
]

# SENIORITY CLASSIFICATION

def classify_seniority(title):
    """
    Classify a posting using its job title.

    Classification is based on title wording, not assumptions
    about experience requirements.
    """

    title = (title or "").lower()

    if re.search(r"\b(intern|internship|trainee)\b", title):
        return "Intern"

    if re.search(
        r"\b(manager|management|director|head of|vp|vice president)\b",
        title,
    ):
        return "Manager/Director"

    if re.search(
        r"\b(principal|staff engineer|staff developer|tech lead|"
        r"technical lead|team lead|lead engineer|lead developer)\b",
        title,
    ):
        return "Lead/Principal"

    if re.search(
        r"\b(senior|sr\.?|experienced)\b",
        title,
    ):
        return "Senior"

    if re.search(
        r"\b(mid-level|mid level|intermediate)\b",
        title,
    ):
        return "Mid-level"

    if re.search(
        r"\b(junior|jr\.?|entry-level|entry level|fresher|"
        r"graduate|associate)\b",
        title,
    ):
        return "Entry-level"

    return "Unclassified"

# DATE PARSING

def parse_created_date(value):
    """Parse an Adzuna posting date safely."""

    if not value:
        return None

    try:
        parsed = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed

    except (ValueError, TypeError):
        return None


# DEMAND ANALYSIS

def get_demand_analysis(jobs, reference_time=None):
    """Calculate overall demand and posting activity."""

    if reference_time is None:
        reference_time = datetime.now(timezone.utc)

    seven_days_ago = reference_time - timedelta(days=7)
    thirty_days_ago = reference_time - timedelta(days=30)

    recent_7_days = 0
    recent_30_days = 0

    employers = Counter()
    titles = Counter()

    for job in jobs:

        created = parse_created_date(
            job.get("created")
        )

        if created:

            if created >= seven_days_ago:
                recent_7_days += 1

            if created >= thirty_days_ago:
                recent_30_days += 1

        company = job.get("company")

        if company:
            employers[company] += 1

        title = job.get("title")

        if title:
            titles[title] += 1

    return {
        "total_postings": len(jobs),
        "recent_7_days": recent_7_days,
        "recent_30_days": recent_30_days,

        "top_employers": [
            {
                "name": name,
                "postings_count": count,
            }
            for name, count in employers.most_common(10)
        ],

        "title_distribution": [
            {
                "title": title,
                "postings_count": count,
            }
            for title, count in titles.most_common(10)
        ],
    }


# SKILL COUNT COMPATIBILITY

def extract_skill_counts(skill_result):
    """
    Convert supported skill result formats into
    {skill_name: posting_count}.

    Supports the current extractor's 'postings' field.
    """

    counts = Counter()

    if isinstance(skill_result, dict):

        if all(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            for value in skill_result.values()
        ):

            for skill, count in skill_result.items():

                if count > 0:
                    counts[str(skill)] += int(count)

            return counts

        for key in (
            "top_skills",
            "skills",
            "skill_counts",
            "results",
        ):

            if key in skill_result:
                counts.update(
                    extract_skill_counts(
                        skill_result[key]
                    )
                )

        return counts

    if isinstance(skill_result, list):

        for item in skill_result:

            if isinstance(item, dict):

                skill = (
                    item.get("skill")
                    or item.get("name")
                    or item.get("skill_name")
                )

                count = (
                    item.get("postings_count")
                    or item.get("postings")
                    or item.get("count")
                    or item.get("frequency")
                )

                if (
                    skill
                    and isinstance(count, (int, float))
                    and not isinstance(count, bool)
                    and count > 0
                ):
                    counts[str(skill)] += int(count)

            elif isinstance(item, str):
                counts[item] += 1

    return counts

# SKILL ANALYSIS

def analyze_skill_group(jobs):
    """
    Analyze skills and return coverage information.

    The detailed extractor handles its own batching.
    """

    if not jobs:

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

    return analyze_skills_detailed(jobs)

# SENIORITY GROUP ANALYSIS

def analyze_seniority_group(jobs, reference_time=None):
    """Calculate demand, salary and skills for one seniority group."""

    return {
        "total_postings": len(jobs),

        "demand_analysis": get_demand_analysis(
            jobs,
            reference_time,
        ),

        "salary_analysis": analyze_salary(jobs),

        "skills_analysis": analyze_skill_group(jobs),
    }

# EMPTY MARKET RESULT

def empty_skill_analysis():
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


def empty_market_analysis():

    return {
        "total_postings": 0,

        "demand_analysis": get_demand_analysis([]),

        "salary_analysis": analyze_salary([]),

        "skills_analysis": empty_skill_analysis(),

        "seniority_analysis": {
            "classification_method": "Job-title-based",
            "classified_postings": 0,
            "unclassified_postings": 0,
            "groups": {},
        },
    }

# COMPLETE MARKET ANALYSIS

def analyze_market(jobs):
    """
    Perform overall market analysis and seniority-specific analysis.

    Skill coverage distinguishes:
    - Successfully analyzed postings
    - Analyzed postings with no extracted skills
    - Postings the model did not successfully process
    """

    if not isinstance(jobs, list):
        raise TypeError("jobs must be a list")

    if not jobs:
        return empty_market_analysis()

    reference_time = datetime.now(timezone.utc)

    # 1. Classify postings by seniority

    seniority_groups = {
        level: []
        for level in SENIORITY_LEVELS
    }

    for job in jobs:

        level = classify_seniority(
            job.get("title")
        )

        seniority_groups[level].append(job)

    classified_count = (
        len(jobs)
        - len(seniority_groups["Unclassified"])
    )

    # 2. Overall demand and salary

    demand_analysis = get_demand_analysis(
        jobs,
        reference_time,
    )

    salary_analysis = analyze_salary(jobs)

    # 3. Overall skill analysis

    # Analyze the entire dataset directly.
    # Do not reconstruct overall skills from group top-20 lists.
    overall_skills = analyze_skill_group(jobs)

    # 4. Seniority-specific analysis

    group_results = {}

    for level in SENIORITY_LEVELS:

        group_jobs = seniority_groups[level]

        if not group_jobs:
            continue

        print(
            f"\nAnalysing seniority group: {level} "
            f"({len(group_jobs)} postings)"
        )

        group_results[level] = analyze_seniority_group(
            group_jobs,
            reference_time,
        )

    # 5. Final result

    return {
        "total_postings": len(jobs),

        "demand_analysis": demand_analysis,

        "salary_analysis": salary_analysis,

        "skills_analysis": overall_skills,

        "seniority_analysis": {
            "classification_method": "Job-title-based",
            "classified_postings": classified_count,
            "unclassified_postings": len(
                seniority_groups["Unclassified"]
            ),
            "groups": group_results,
        },
    }
