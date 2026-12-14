
import json

from langgraph.types import Command

from agent.graph import graph
from agent.report import generate_market_brief


# ==================================================
# GRAPH CONFIGURATION
# ==================================================

config = {
    "configurable": {
        "thread_id": "talent_market_scout_cli"
    }
}


initial_state = {
    "role": "",
    "location": "",
    "seniority": "",
    "domain": "",

    "search_status": "",
    "jobs": [],
    "market_analysis": {},

    "retry_count": 0,
    "search_notes": [],
    "search_query": "",

    "clarification_questions": [],
    "clarification_answers": [],
    "clarification_index": 0,
}


# ==================================================
# RUN LANGGRAPH WORKFLOW
# ==================================================

print("Starting Talent Market Scout...\n")

result = graph.invoke(
    initial_state,
    config,
)


# ==================================================
# HANDLE HUMAN CLARIFICATION
# ==================================================

while result.get("__interrupt__"):

    question = result["__interrupt__"][0].value

    answer = input(
        f"\nAgent: {question['question']}\nYou: "
    ).strip()

    if not answer:
        print("Please provide an answer.")
        continue

    result = graph.invoke(
        Command(resume=answer),
        config,
    )


# ==================================================
# EXTRACT CLARIFICATION HISTORY
# ==================================================

questions_asked = [
    item["question"]
    for item in result.get("clarification_questions", [])
    if isinstance(item, dict) and item.get("question")
]

answers_received = [
    item["answer"]
    for item in result.get("clarification_answers", [])
    if isinstance(item, dict) and item.get("answer")
]


# ==================================================
# GENERATE STRUCTURED MARKET BRIEF
# ==================================================

print("\nGenerating final market brief...")

market_analysis = result.get("market_analysis", {})

report = generate_market_brief(
    market_analysis=market_analysis,
    role=result.get("role", ""),
    location=result.get("location", ""),
    questions_asked=questions_asked,
    answers_received=answers_received,
    seniority=result.get("seniority", ""),
)


# ==================================================
# SAVE JSON REPORT
# ==================================================

report_data = report.model_dump()

with open(
    "market_brief.json",
    "w",
    encoding="utf-8",
) as file:

    json.dump(
        report_data,
        file,
        indent=4,
        ensure_ascii=False,
    )


# ==================================================
# SAVE MARKDOWN REPORT
# ==================================================

with open(
    "market_brief.md",
    "w",
    encoding="utf-8",
) as file:

    file.write("# Talent Market Brief\n\n")

    # --------------------------------------------------
    # SUMMARY
    # --------------------------------------------------

    file.write("## Summary\n\n")
    file.write(f"{report.summary}\n\n")

    # --------------------------------------------------
    # MARKET INSIGHTS
    # --------------------------------------------------

    file.write("## Market Insights\n\n")

    if report.insights:

        for insight in report.insights:

            file.write(
                f"- **{insight.category}:** "
                f"{insight.finding} "
                f"(Confidence: {insight.confidence}; "
                f"Postings: {insight.postings_count})\n"
            )

    else:
        file.write("No supported market insights available.\n")

    # --------------------------------------------------
    # RECOMMENDATIONS
    # --------------------------------------------------

    file.write("\n## Recommendations\n\n")

    file.write(
        f"- **Suggested title:** "
        f"{report.recommendations.suggested_title}\n"
    )

    if (
        report.recommendations.salary_min is not None
        and report.recommendations.salary_max is not None
    ):

        file.write(
            f"- **Salary range:** "
            f"₹{report.recommendations.salary_min:,} – "
            f"₹{report.recommendations.salary_max:,} "
            f"({report.recommendations.period})\n"
        )

    else:

        file.write(
            "- **Salary range:** Unavailable or insufficient "
            "comparable salary data.\n"
        )

    # Salary disclosure
    salary_data = market_analysis.get(
        "salary_analysis",
        {},
    )

    file.write(
        f"- **Comparable salary postings:** "
        f"{salary_data.get('postings_with_salary', 0)} of "
        f"{salary_data.get('total_postings', 0)}\n"
    )

    file.write(
        f"- **Salary disclosure percentage:** "
        f"{salary_data.get('salary_disclosure_percentage', 0)}%\n"
    )

    # Top skills
    file.write(
        f"- **Top skills:** "
        f"{', '.join(report.recommendations.top_skills) or 'Unavailable'}\n"
    )

    # --------------------------------------------------
    # SKILL EXTRACTION COVERAGE
    # --------------------------------------------------

    coverage = report.skill_coverage

    file.write("\n## Skill Extraction Coverage\n\n")

    file.write(
        f"- **Analysis status:** {coverage.analysis_status}\n"
    )

    file.write(
        f"- **Total postings:** {coverage.total_postings}\n"
    )

    file.write(
        f"- **Successfully analyzed:** "
        f"{coverage.analyzed_postings}\n"
    )

    file.write(
        f"- **Postings with extracted skills:** "
        f"{coverage.postings_with_skills}\n"
    )

    file.write(
        f"- **Postings without identified skills:** "
        f"{coverage.postings_without_skills}\n"
    )

    file.write(
        f"- **Unprocessed postings:** "
        f"{coverage.unprocessed_postings}\n"
    )

    file.write(
        f"- **Extraction coverage:** "
        f"{coverage.coverage_percentage}%\n"
    )

    file.write(
        f"- **Skill presence:** "
        f"{coverage.skill_presence_percentage}%\n"
    )

    # --------------------------------------------------
    # SENIORITY ANALYSIS
    # --------------------------------------------------

    seniority_data = market_analysis.get(
        "seniority_analysis",
        {},
    )

    file.write("\n## Seniority Analysis\n\n")

    file.write(
        f"- **Classified postings:** "
        f"{seniority_data.get('classified_postings', 0)}\n"
    )

    file.write(
        f"- **Unclassified postings:** "
        f"{seniority_data.get('unclassified_postings', 0)}\n"
    )

    groups = seniority_data.get("groups", {})

    if groups:

        for level, data in groups.items():

            file.write(
                f"\n### {level}\n\n"
            )

            file.write(
                f"- **Postings:** "
                f"{data.get('total_postings', 0)}\n"
            )

            salary = data.get("salary_analysis", {})

            file.write(
                f"- **Comparable salary postings:** "
                f"{salary.get('postings_with_salary', 0)}\n"
            )

            skills = data.get("skills_analysis", {})

            file.write(
                f"- **Skill extraction coverage:** "
                f"{skills.get('coverage_percentage', 0)}%\n"
            )

    else:

        file.write("No seniority groups were classified.\n")

    # --------------------------------------------------
    # HIRING OUTLOOK
    # --------------------------------------------------

    file.write("\n## Hiring Outlook\n\n")

    file.write(
        f"**{report.hiring_outlook}:** "
        f"{report.outlook_reason}\n"
    )

    # --------------------------------------------------
    # RUN NOTES
    # --------------------------------------------------

    file.write("\n## Run Notes\n\n")

    file.write(
        f"- **Postings analyzed:** "
        f"{report.run_notes.postings_analyzed}\n"
    )

    file.write("\n### Questions Asked\n\n")

    for question in report.run_notes.questions_asked:
        file.write(f"- {question}\n")

    file.write("\n### Answers Received\n\n")

    for answer in report.run_notes.answers_received:
        file.write(f"- {answer}\n")

    file.write("\n### Assumptions and Limitations\n\n")

    for assumption in report.run_notes.assumptions:
        file.write(f"- {assumption}\n")


# ==================================================
# COMPLETION
# ==================================================

print("\nReports saved successfully:")
print("- market_brief.json")
print("- market_brief.md")

print("\nSkill extraction coverage:")
print(
    f"{report.skill_coverage.coverage_percentage}% "
    f"({report.skill_coverage.analyzed_postings}/"
    f"{report.skill_coverage.total_postings} postings)"
)
