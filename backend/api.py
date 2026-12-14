
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from langgraph.types import Command

from agent.graph import graph
from agent.report import generate_market_brief


# ==================================================
# FASTAPI APPLICATION
# ==================================================

app = FastAPI(
    title="Talent Market Scout API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================================================
# REQUEST MODELS
# ==================================================

class AnalysisRequest(BaseModel):
    role: str = Field(min_length=2, max_length=150)
    location: str = Field(min_length=2, max_length=150)
    seniority: str = Field(default="", max_length=50)
    domain: str = Field(default="", max_length=100)


class ResumeRequest(BaseModel):
    thread_id: str = Field(min_length=1)
    answer: str = Field(min_length=1, max_length=500)


# ==================================================
# HOME
# ==================================================

@app.get("/")
def home():
    return {
        "message": "Talent Market Scout API is running"
    }


# ==================================================
# HELPER: GENERATE MARKET BRIEF
# ==================================================

def create_market_brief(result):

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

    market_brief = generate_market_brief(
        market_analysis=result.get("market_analysis", {}),
        role=result.get("role", ""),
        location=result.get("location", ""),
        questions_asked=questions_asked,
        answers_received=answers_received,
        seniority=result.get("seniority", ""),
    )

    return market_brief.model_dump()


# ==================================================
# HELPER: EXECUTE GRAPH SAFELY
# ==================================================

def run_graph(initial_input, config):

    try:
        return graph.invoke(
            initial_input,
            config,
        )

    except Exception as error:

        print("Graph execution failed:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Market analysis failed. Check the API server logs.",
        )


# ==================================================
# START ANALYSIS
# ==================================================

@app.post("/analyze")
def analyze(request: AnalysisRequest):

    thread_id = str(uuid4())

    initial_state = {
        "role": request.role.strip(),
        "location": request.location.strip(),
        "seniority": request.seniority.strip(),
        "domain": request.domain.strip(),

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

    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    result = run_graph(
        initial_state,
        config,
    )

    interrupts = result.get("__interrupt__", [])

    if interrupts:

        return {
            "thread_id": thread_id,
            "status": "needs_clarification",
            "questions": [
                item.value for item in interrupts
            ],
        }

    try:
        market_brief = create_market_brief(result)

    except Exception as error:

        print("Report generation failed:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Market report generation failed. Check the API server logs.",
        )

    return {
        "thread_id": thread_id,
        "status": "completed",
        "result": result,
        "market_brief": market_brief,
    }


# ==================================================
# RESUME ANALYSIS AFTER HUMAN INPUT
# ==================================================

@app.post("/resume")
def resume_analysis(request: ResumeRequest):

    config = {
        "configurable": {
            "thread_id": request.thread_id
        }
    }

    result = run_graph(
        Command(resume=request.answer),
        config,
    )

    interrupts = result.get("__interrupt__", [])

    if interrupts:

        return {
            "thread_id": request.thread_id,
            "status": "needs_clarification",
            "questions": [
                item.value for item in interrupts
            ],
        }

    try:
        market_brief = create_market_brief(result)

    except Exception as error:

        print("Report generation failed:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Market report generation failed. Check the API server logs.",
        )

    return {
        "thread_id": request.thread_id,
        "status": "completed",
        "result": result,
        "market_brief": market_brief,
    }
