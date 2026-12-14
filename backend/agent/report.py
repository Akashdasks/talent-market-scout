
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agent.skills_analysis import model


# ==================================================
# PYDANTIC REPORT MODELS
# ==================================================

class MarketInsight(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str
    finding: str
    confidence: Literal["High", "Medium", "Low"]
    postings_count: int = Field(ge=0)


class HiringRecommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    suggested_title: str
    description: str
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    currency: str = "INR"
    period: str = "Unavailable"
    top_skills: list[str] = Field(default_factory=list)


class SkillCoverage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_postings: int = Field(ge=0)
    analyzed_postings: int = Field(ge=0)
    postings_with_skills: int = Field(ge=0)
    postings_without_skills: int = Field(ge=0)
    unprocessed_postings: int = Field(ge=0)
    coverage_percentage: float = Field(ge=0, le=100)
    skill_presence_percentage: float = Field(ge=0, le=100)
    analysis_status: Literal["complete", "partial", "failed", "not_run"]


class RunNotes(BaseModel):
    model_config = ConfigDict(extra="forbid")

    questions_asked: list[str] = Field(default_factory=list)
    answers_received: list[str] = Field(default_factory=list)
    postings_analyzed: int = Field(ge=0)
    assumptions: list[str] = Field(default_factory=list)


class MarketBrief(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str
    insights: list[MarketInsight] = Field(default_factory=list)
    recommendations: HiringRecommendation
    hiring_outlook: Literal["Favourable", "Competitive", "Hard to fill"]
    outlook_reason: str
    skill_coverage: SkillCoverage
    run_notes: RunNotes


structured_report_model = model.with_structured_output(MarketBrief)


# ==================================================
# HELPERS
# ==================================================

def detect_seniority(role, seniority=""):
    if seniority and seniority.strip():
        return seniority.strip()

    patterns = [
        (r"\b(intern|internship|trainee)\b", "Intern"),
        (r"\b(entry[- ]level|graduate|fresher)\b", "Entry-level"),
        (r"\b(junior|jr\.?)\b", "Junior"),
        (r"\b(mid[- ]level|intermediate)\b", "Mid-level"),
        (r"\b(senior|sr\.?)\b", "Senior"),
        (r"\blead\b", "Lead"),
        (r"\bprincipal\b", "Principal"),
        (r"\bstaff\b", "Staff"),
        (r"\bmanager\b", "Manager"),
        (r"\bdirector\b", "Director"),
    ]

    role = (role or "").lower()

    for pattern, label in patterns:
        if re.search(pattern, role):
            return label

    return ""


def build_suggested_title(role, seniority):
    role = (role or "").strip()

    if not seniority:
        return role

    # Remove existing seniority wording to avoid duplication.
    variants = (
        r"\bentry[- ]level\b|\bjunior\b|\bjr\.?\b|"
        r"\bmid[- ]level\b|\bintermediate\b|\bsenior\b|"
        r"\bsr\.?\b|\blead\b|\bprincipal\b|\bstaff\b|"
        r"\bintern(ship)?\b|\btrainee\b|\bmanager\b|\bdirector\b"
    )

    base = re.sub(variants, "", role, flags=re.IGNORECASE)
    base = re.sub(r"\s+", " ", base).strip(" -")

    return f"{seniority} {base}".strip() if base else seniority


def get_confidence(count):
    if count >= 30:
        return "High"
    if count >= 10:
        return "Medium"
    return "Low"


def validate_insights(insights, total_postings):
    validated = []

    for insight in insights:
        data = insight.model_dump()
        count = min(data["postings_count"], total_postings)

        data["postings_count"] = count
        data["confidence"] = get_confidence(count)

        validated.append(MarketInsight.model_validate(data))

    return validated


def extract_top_skills(skills):
    if not isinstance(skills, dict):
        return []

    result = []
    seen = set()

    for item in skills.get("top_skills", []):
        skill = item.get("skill", "") if isinstance(item, dict) else item

        if not isinstance(skill, str):
            continue

        skill = skill.strip()

        if skill and skill.lower() not in seen:
            seen.add(skill.lower())
            result.append(skill)

    return result


def build_skill_coverage(skills, total):
    if not isinstance(skills, dict):
        skills = {}

    def count_value(key):
        value = skills.get(key, 0)
        return value if isinstance(value, int) and not isinstance(value, bool) else 0

    analyzed = min(max(count_value("analyzed_postings"), 0), total)
    with_skills = min(max(count_value("postings_with_skills"), 0), analyzed)

    without_skills = analyzed - with_skills
    unprocessed = total - analyzed

    coverage = round(analyzed / total * 100, 1) if total else 0
    presence = round(with_skills / total * 100, 1) if total else 0

    if total == 0:
        status = "not_run"
    elif analyzed == 0:
        status = "failed"
    elif analyzed < total:
        status = "partial"
    else:
        status = "complete"

    return SkillCoverage(
        total_postings=total,
        analyzed_postings=analyzed,
        postings_with_skills=with_skills,
        postings_without_skills=without_skills,
        unprocessed_postings=unprocessed,
        coverage_percentage=coverage,
        skill_presence_percentage=presence,
        analysis_status=status,
    )


def get_salary_information(salary):
    """
    Prefer verified annual salary statistics.
    Otherwise use reported INR values without assuming a pay period.
    """

    if not isinstance(salary, dict):
        return None, None, "Unavailable"

    sources = [
        (salary.get("annual_salary_statistics"), "INR annualized"),
        (
            salary.get("reported_salary_statistics"),
            "INR (pay period not specified)",
        ),
    ]

    for statistics_data, period in sources:
        if not isinstance(statistics_data, dict):
            continue

        salary_range = statistics_data.get("middle_50_percent")

        if not isinstance(salary_range, dict):
            continue

        minimum = salary_range.get("minimum")
        maximum = salary_range.get("maximum")

        valid = (
            isinstance(minimum, (int, float))
            and not isinstance(minimum, bool)
            and isinstance(maximum, (int, float))
            and not isinstance(maximum, bool)
            and minimum >= 0
            and maximum >= minimum
        )

        if valid:
            return round(minimum), round(maximum), period

    return None, None, "Unavailable"


# ==================================================
# REPORT GENERATOR
# ==================================================

def generate_market_brief(
    market_analysis,
    role,
    location,
    questions_asked=None,
    answers_received=None,
    seniority="",
):
    questions_asked = questions_asked or []
    answers_received = answers_received or []

    seniority = detect_seniority(role, seniority)

    total = market_analysis.get("total_postings", 0)

    if isinstance(total, bool) or not isinstance(total, int) or total < 0:
        raise ValueError("Invalid total_postings")

    demand = market_analysis.get("demand_analysis", {})
    salary = market_analysis.get("salary_analysis", {})
    skills = market_analysis.get("skills_analysis", {})

    if not isinstance(salary, dict):
        salary = {}
    if not isinstance(skills, dict):
        skills = {}

    # Build reliable salary recommendation from analysis data.
    salary_min, salary_max, salary_period = get_salary_information(salary)

    salary_count = salary.get("reported_salary_postings", 0)

    if not isinstance(salary_count, int) or isinstance(salary_count, bool):
        salary_count = 0

    if salary_count <= 0:
        salary_count = salary.get("postings_with_salary", 0)

    if not isinstance(salary_count, int) or isinstance(salary_count, bool):
        salary_count = 0

    if salary_count <= 0:
        salary_min = salary_max = None
        salary_period = "Unavailable"

    top_skills = extract_top_skills(skills)
    coverage = build_skill_coverage(skills, total)

    prompt = f"""
You are a professional talent market research analyst.

Prepare an evidence-based hiring market report.

REQUEST
Role: {role}
Location: {location}
Requested seniority: {seniority or "Not specified"}

MARKET DATA
Total postings: {total}
Demand analysis: {demand}
Salary analysis: {salary}
Skills analysis: {skills}
Skill coverage: {coverage.model_dump()}

Clarification questions: {questions_asked}
Clarification answers: {answers_received}

RULES
- Use only the supplied evidence.
- Do not invent salary figures, skills, employers or statistics.
- Preserve the requested role and specialization.
- Use only supplied skills.
- Do not assume unclassified postings belong to a seniority level.
- Distinguish reported salaries with unknown periods from annualized salaries.
- Do not claim a candidate shortage based only on job posting counts.
- Use actual supporting posting counts for insights.
- Confidence: High >=30, Medium 10-29, Low <10.
- Zero postings means insufficient market evidence.
- If evidence is insufficient, use Competitive as the neutral hiring outlook.
- Include clarification details and important assumptions in run notes.
- Generate a professional, concise job description for the requested role and location.
- Include a role overview, key responsibilities, and required skills.
- Use only skills supported by the supplied market data.
- Do not invent experience requirements, qualifications, tools or certifications.
- Keep the description suitable for a real job posting.
"""

    generated = structured_report_model.invoke(prompt)

    insights = validate_insights(generated.insights, total)

    # Ensure the final report uses the user's requested role.
    suggested_title = build_suggested_title(role, seniority)

    # Avoid unsupported market conclusions when no postings exist.
    if total == 0:
        summary = (
            f"No job postings were retrieved for {suggested_title} "
            f"in {location}. There is insufficient evidence to assess "
            "market demand, salaries or skill trends."
        )
        insights = []
        outlook = "Competitive"
        outlook_reason = (
            "Insufficient data to determine market conditions. "
            "Zero retrieved postings do not establish a candidate shortage."
        )
        top_skills = []
    else:
        summary = generated.summary
        outlook = generated.hiring_outlook
        outlook_reason = generated.outlook_reason

    assumptions = list(generated.run_notes.assumptions)

    if salary_count > 0 and salary.get("unknown_period_postings", 0) > 0:
        assumptions.append(
            "Some reported INR salaries had no verified pay period. "
            "They are displayed as reported values and are not treated "
            "as annual or monthly salaries."
        )

    if salary_count == 0:
        assumptions.append("No usable INR salary information was available.")

    if coverage.analysis_status == "partial":
        assumptions.append(
            "Skill extraction was incomplete. Skill findings are based "
            "only on successfully analyzed postings."
        )
    elif coverage.analysis_status == "failed":
        assumptions.append(
            "Skill extraction failed. Reliable skill trends are unavailable."
        )

    if coverage.postings_without_skills:
        assumptions.append(
            "Some analyzed postings contained no identifiable skills."
        )

    assumptions = list(dict.fromkeys(assumptions))

    return MarketBrief.model_validate({
        "summary": summary,
        "insights": [item.model_dump() for item in insights],
        "recommendations": {
    "suggested_title": suggested_title,
    "description": generated.recommendations.description,
    "salary_min": salary_min,
    "salary_max": salary_max,
    "currency": "INR",
    "period": salary_period,
    "top_skills": top_skills,
},
        "hiring_outlook": outlook,
        "outlook_reason": outlook_reason,
        "skill_coverage": coverage.model_dump(),
        "run_notes": {
            "questions_asked": questions_asked,
            "answers_received": answers_received,
            "postings_analyzed": total,
            "assumptions": assumptions,
        },
    })
