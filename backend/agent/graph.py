
import re
from typing import TypedDict, Literal

from pydantic import BaseModel, Field
from langgraph.types import interrupt
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph, START, END

from tools.jobs import search_adzuna_jobs
from agent.market_analysis import analyze_market
from agent.skills_analysis import model

# CLARIFICATION MODELS

class ClarificationQuestion(BaseModel):
    field: Literal["role", "location", "seniority", "domain"]
    question: str


class ClarificationAssessment(BaseModel):
    needs_clarification: bool
    questions: list[ClarificationQuestion] = Field(
        default_factory=list
    )


clarification_model = model.with_structured_output(
    ClarificationAssessment
)


# MODEL-BOUND TOOL

job_search_model = model.bind_tools([
    search_adzuna_jobs
])


def call_search_tool_with_model(role: str, location: str):
    """
    Ask Gemini to invoke the Adzuna search tool.
    Use deterministic fallback if Gemini fails.
    """

    prompt = f"""
You are a job-market search assistant.

You must use the search_adzuna_jobs tool to retrieve job postings.

Search parameters:
Role: {role}
Location: {location}

Instructions:
1. Call the search_adzuna_jobs tool.
2. Use the supplied role and location.
3. Do not invent job postings.
4. Do not answer with a textual summary instead of calling the tool.
5. Make only one tool call.
"""

    try:
        response = job_search_model.invoke(prompt)

        tool_calls = getattr(response, "tool_calls", None) or []

        for tool_call in tool_calls:

            if tool_call.get("name") != "search_adzuna_jobs":
                continue

            arguments = tool_call.get("args", {})

            if not isinstance(arguments, dict):
                continue

            tool_role = arguments.get("role")
            tool_location = arguments.get("location")

            if not isinstance(tool_role, str) or not tool_role.strip():
                tool_role = role

            # Always preserve the location from the original input.
            tool_location = location

            print(
                "Gemini selected Adzuna search tool:",
                tool_role,
                "|",
                tool_location
            )

            result = search_adzuna_jobs.invoke({
                "role": tool_role,
                "location": tool_location
            })

            return result if isinstance(result, list) else []

        print(
            "Gemini did not return a valid tool call. "
            "Using direct Adzuna fallback."
        )

    except Exception as error:
        print("Model-bound tool call failed:", str(error))
        print("Using direct Adzuna fallback.")

    result = search_adzuna_jobs.invoke({
        "role": role,
        "location": location
    })

    return result if isinstance(result, list) else []


# GRAPH STATE

class AgentState(TypedDict):
    role: str
    location: str
    seniority: str
    domain: str

    search_status: str
    jobs: list
    market_analysis: dict

    retry_count: int
    search_notes: list
    search_query: str

    clarification_questions: list
    clarification_answers: list
    clarification_index: int



def normalize_seniority(value: str) -> str:

    value = (value or "").strip().lower()

    mapping = {
        "mid": "Mid-Level",
        "mid level": "Mid-Level",
        "mid-level": "Mid-Level",
        "middle": "Mid-Level",
        "intermediate": "Mid-Level",
        "junior": "Junior",
        "jr": "Junior",
        "entry": "Entry-Level",
        "entry level": "Entry-Level",
        "entry-level": "Entry-Level",
        "fresher": "Entry-Level",
        "graduate": "Entry-Level",
        "intern": "Intern",
        "internship": "Intern",
        "senior": "Senior",
        "sr": "Senior",
        "lead": "Lead",
        "team lead": "Lead",
        "principal": "Principal",
        "staff": "Staff",
        "manager": "Manager",
        "director": "Director",
    }

    return mapping.get(value, value.title())


SENIORITY_TERMS = [
    "intern",
    "internship",
    "trainee",
    "graduate",
    "entry-level",
    "entry level",
    "junior",
    "jr.",
    "mid-level",
    "mid level",
    "intermediate",
    "senior",
    "sr.",
    "lead",
    "principal",
    "staff",
    "manager",
    "director",
    "head of",
]



def has_seniority_information(role: str, seniority: str) -> bool:

    if seniority and seniority.strip():
        return True

    role_lower = (role or "").lower()

    # Normalize separators and repeated whitespace.
    role_lower = re.sub(r"[-_]+", " ", role_lower)
    role_lower = re.sub(r"\s+", " ", role_lower).strip()

    seniority_patterns = [
        r"\bintern(ship)?\b",
        r"\btrainee\b",
        r"\bgraduate\b",
        r"\bentry[\s-]?level\b",
        r"\bjunior\b",
        r"\bjr\.?\b",
        r"\bmid[\s-]?level\b",
        r"\bintermediate\b",
        r"\bsenior\b",
        r"\bsr\.?\b",
        r"\blead\b",
        r"\bprincipal\b",
        r"\bstaff\b",
        r"\bmanager\b",
        r"\bdirector\b",
        r"\bhead of\b",
    ]

    return any(
        re.search(pattern, role_lower)
        for pattern in seniority_patterns
    )


# ROLE SPECIALISATION

GENERIC_ROLE_EXAMPLES = {
    "engineer": (
        "Software Engineer, Mechanical Engineer, "
        "Civil Engineer, or Electrical Engineer"
    ),
    "developer": (
        "Python Developer, Java Developer, "
        "or Frontend Developer"
    ),
    "analyst": (
        "Data Analyst, Business Analyst, "
        "or Financial Analyst"
    ),
    "consultant": (
        "Management Consultant, IT Consultant, "
        "or Strategy Consultant"
    ),
    "designer": (
        "Product Designer, UX Designer, "
        "or Graphic Designer"
    ),
    "manager": (
        "Project Manager, Product Manager, "
        "or Operations Manager"
    ),
    "architect": (
        "Software Architect, Cloud Architect, "
        "or Building Architect"
    ),
    "specialist": (
        "HR Specialist, Marketing Specialist, "
        "or IT Specialist"
    ),
}


def get_generic_role(role: str):

    role_lower = (role or "").strip().lower()

    for generic_role in GENERIC_ROLE_EXAMPLES:

        if role_lower == generic_role:
            return generic_role

    return None


def merge_role_specialisation(
    original_role: str,
    answer: str
) -> str:

    original_role = (original_role or "").strip()
    answer = (answer or "").strip()

    if not original_role:
        return answer

    if not answer:
        return original_role

    if answer.lower() in original_role.lower():
        return original_role

    generic_titles = list(GENERIC_ROLE_EXAMPLES.keys())

    pattern = (
        r"\b("
        + "|".join(
            re.escape(title) for title in generic_titles
        )
        + r")\b"
    )

    match = re.search(
        pattern,
        original_role,
        re.IGNORECASE
    )

    if not match:
        return f"{original_role} ({answer})"

    prefix = original_role[:match.start()].strip()
    suffix = original_role[match.end():].strip()
    generic_title = match.group(0)

    if generic_title.lower() in answer.lower():
        specialisation = answer
    else:
        specialisation = f"{answer} {generic_title}"

    return " ".join(
        part
        for part in [prefix, specialisation, suffix]
        if part
    )


# CLARIFICATION


def assess_clarification(state: AgentState):

    role = (state.get("role") or "").strip()
    seniority = (state.get("seniority") or "").strip()
    domain = (state.get("domain") or "").strip()

    questions = []

    prompt = f"""
You are a hiring market research assistant.

Role: {role}
Seniority: {seniority}
Domain: {domain}

Rules:
1. Ask for specialisation if the role is generic.
2. Specific roles do not need specialisation clarification.
3. Ask for seniority only if it is missing.
4. Location is already provided. Never ask for location.
5. Domain is optional.
6. Return concise clarification questions.
"""

    # Get optional clarification suggestions from Gemini.
    try:
        response = clarification_model.invoke(prompt)

        questions = [
            question.model_dump()
            for question in response.questions
        ]

    except Exception as error:
        print("Clarification model failed:", str(error))
        questions = []

    # Remove questions that are not needed.
    if has_seniority_information(role, seniority):
        questions = [
            q for q in questions
            if q.get("field") != "seniority"
        ]

    questions = [
        q for q in questions
        if q.get("field") in {"role", "seniority", "domain"}
    ]

    # Guarantee clarification for generic roles.
    generic_role = get_generic_role(role)

    if generic_role and not any(
        q.get("field") == "role" for q in questions
    ):
        questions.append({
            "field": "role",
            "question": (
                f"What type of {generic_role} are you looking for? "
                f"For example: {GENERIC_ROLE_EXAMPLES[generic_role]}."
            )
        })

    # Guarantee seniority clarification only when missing.
    if not has_seniority_information(role, seniority):

        if not any(
            q.get("field") == "seniority" for q in questions
        ):
            questions.append({
                "field": "seniority",
                "question": (
                    "What seniority level are you hiring for "
                    "(Entry-level, Junior, Mid-Level, Senior, or Lead)?"
                )
            })

    # Remove duplicate questions.
    unique_questions = []
    seen_fields = set()

    for question in questions:

        field = question.get("field")

        if field not in {"role", "seniority", "domain"}:
            continue

        if field not in seen_fields:
            seen_fields.add(field)
            unique_questions.append(question)

    question_order = {
        "role": 0,
        "seniority": 1,
        "domain": 2,
    }

    unique_questions.sort(
        key=lambda item: question_order[item["field"]]
    )

    questions = unique_questions[:3]

    print("\nClarification questions:")

    for question in questions:
        print(question["field"], ":", question["question"])

    return {
        "clarification_questions": questions,
        "search_status": (
            "needs_clarification" if questions else "ready"
        )
    }

def decide_next_step(
    state: AgentState
) -> Literal["clarify", "search"]:

    if state.get("search_status") == "needs_clarification":
        return "clarify"

    return "search"

# FETCH JOBS

def fetch_jobs(role: str, location: str):

    return call_search_tool_with_model(
        role=role,
        location=location
    )


def deduplicate_jobs(jobs: list) -> list:

    unique = {}

    for job in jobs:

        url = (
            job.get("url") or ""
        ).strip().rstrip("/").lower()

        if url:
            key = url

        else:
            key = "|".join([
                str(job.get("title") or "").strip().lower(),
                str(job.get("company") or "").strip().lower(),
                str(job.get("location") or "").strip().lower(),
                str(job.get("created") or "").strip(),
            ])

        unique.setdefault(key, job)

    return list(unique.values())

# SEARCH STRATEGIES

def get_search_strategies(
    role: str,
    domain: str
) -> list:

    strategies = []

    original_query = " ".join(
        part
        for part in [role, domain]
        if part
    ).strip()

    strategies.append((
        original_query,
        "Original role and domain search"
    ))

    if domain:

        strategies.append((
            role,
            "Broadened search by removing domain restriction"
        ))

    broad_role = re.sub(
        r"\b(developer|engineer|analyst|specialist)\b",
        "",
        role,
        flags=re.IGNORECASE
    )

    broad_role = re.sub(
        r"\s+",
        " ",
        broad_role
    ).strip()

    if broad_role and broad_role.lower() != role.lower():

        strategies.append((
            broad_role,
            "Broadened search using role keywords"
        ))

    unique = []
    seen = set()

    for query, note in strategies:

        normalized = query.lower().strip()

        if normalized and normalized not in seen:
            seen.add(normalized)
            unique.append((query, note))

    return unique


# SEARCH NODE

def search_jobs(state: AgentState):

    role = (state.get("role") or "").strip()
    location = (state.get("location") or "").strip()
    domain = (state.get("domain") or "").strip()

    strategies = get_search_strategies(
        role,
        domain
    )

    all_jobs = []
    notes = list(state.get("search_notes", []))
    queries_used = []

    print("\nStarting job search")
    print("Role:", role)
    print("Location:", location)
    print("Seniority:", state.get("seniority", ""))

    for attempt, (query, note) in enumerate(
        strategies,
        start=1
    ):

        print(f"\nSearch attempt {attempt}: {query}")

        try:
            jobs = fetch_jobs(
                query,
                location
            )

            print(
                f"Attempt {attempt} returned "
                f"{len(jobs)} relevant unique postings"
            )

            all_jobs.extend(jobs)
            queries_used.append(query)

            notes.append(
                f"{note}: {len(jobs)} relevant postings."
            )

            combined_jobs = deduplicate_jobs(all_jobs)

            print(
                "Combined unique postings:",
                len(combined_jobs)
            )

            if len(combined_jobs) >= 30:
                break

        except Exception as error:

            print(
                f"Search attempt {attempt} failed:",
                str(error)
            )

            notes.append(
                f"Search failed for '{query}': {str(error)}"
            )

    final_jobs = deduplicate_jobs(all_jobs)

    print("\nSearch completed.")
    print("Search queries:", queries_used)
    print(
        "Final relevant unique postings:",
        len(final_jobs)
    )

    return {
        "jobs": final_jobs,
        "search_query": " | ".join(queries_used),
        "search_status": (
            "success" if final_jobs else "no_results"
        ),
        "retry_count": max(
            0,
            len(queries_used) - 1
        ),
        "search_notes": notes,
    }

# SEARCH QUALITY

def decide_search_quality(state: AgentState):

    return "analyze"

# HUMAN-IN-THE-LOOP

def ask_for_clarification(state: AgentState):

    questions = state.get(
        "clarification_questions",
        []
    )

    answers = []

    for item in questions:

        answer = interrupt({
            "question": item["question"],
            "field": item["field"],
        })

        answers.append({
            "field": item["field"],
            "answer": answer,
        })

    updates = {
        "clarification_answers": (
            state.get("clarification_answers", [])
            + answers
        ),
        "clarification_index": (
            state.get("clarification_index", 0)
            + len(questions)
        ),
    }

    for item in answers:

        field = item["field"]
        answer = str(item["answer"]).strip()

        if field == "role":

            updates["role"] = merge_role_specialisation(
                state.get("role", ""),
                answer
            )

        elif field == "seniority":

            updates["seniority"] = normalize_seniority(
                answer
            )

        elif field == "domain":

            updates["domain"] = answer

        # No location clarification is supported.

    updates["search_status"] = "ready"

    return updates

# MARKET ANALYSIS

def analyze_market_node(state: AgentState):

    jobs = state.get("jobs", [])

    print(
        "\nAnalysing",
        len(jobs),
        "job postings..."
    )

    analysis = analyze_market(jobs)

    return {
        "market_analysis": analysis
    }

# BUILD GRAPH

workflow = StateGraph(AgentState)

workflow.add_node(
    "assess_clarification",
    assess_clarification
)

workflow.add_node(
    "ask_for_clarification",
    ask_for_clarification
)

workflow.add_node(
    "search_jobs",
    search_jobs
)

workflow.add_node(
    "analyze_market",
    analyze_market_node
)

workflow.add_edge(
    START,
    "assess_clarification"
)

workflow.add_conditional_edges(
    "assess_clarification",
    decide_next_step,
    {
        "clarify": "ask_for_clarification",
        "search": "search_jobs",
    }
)

workflow.add_edge(
    "ask_for_clarification",
    "search_jobs"
)

workflow.add_edge(
    "search_jobs",
    "analyze_market"
)

workflow.add_edge(
    "analyze_market",
    END
)

# COMPILE

memory = MemorySaver()

graph = workflow.compile(
    checkpointer=memory
)
