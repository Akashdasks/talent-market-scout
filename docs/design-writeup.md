\# Talent Market Scout â€” Technical Design



\## 1. Architecture



Talent Market Scout is an AI-powered job market research agent built using Python, LangGraph, LangChain, Google Gemini, Adzuna, FastAPI, and React.



The backend uses a LangGraph StateGraph to coordinate the workflow. Its typed state tracks the requested role, location, seniority, domain, retrieved job postings, analysis results, retry information, and clarification history.



The workflow validates the request, retrieves job postings through the Adzuna API, analyzes market demand and skills, and generates a structured market brief. Conditional routing determines whether the agent should ask for clarification, retry a search, or generate the final report.



The final report uses Pydantic models to validate its structure and is available in JSON and Markdown formats. A React frontend communicates with the FastAPI backend.



\## 2. Human-in-the-Loop



When important information is missing or ambiguous, the agent pauses instead of making an unsupported assumption.



For example, a request for an "Engineer" in Texas does not identify a specific engineering specialization or seniority level. The agent asks the user targeted questions through a LangGraph interrupt.



The API returns the clarification question and a thread ID. The frontend collects the answer and sends it to the resume endpoint. LangGraph resumes the same workflow using `Command(resume=answer)` and its checkpoint.



The current implementation uses an in-memory checkpointer, so pending conversations are not preserved across backend restarts.



\## 3. Failure Modes and Limitations



\- \*\*Job API coverage:\*\* Adzuna may return incomplete results or no relevant postings for certain roles and locations.

\- \*\*Zero-result searches:\*\* In the ambiguous sample, the agent clarified the request to Senior Software Engineer in Texas, but the search returned no relevant postings. The report avoids presenting unsupported market conclusions.

\- \*\*Geographic and currency limitations:\*\* The current Adzuna integration is India-oriented. The Texas sample exposed a currency/geographic limitation: the report showed INR even though the requested location was Texas. This should not be interpreted as Texas salary data.

\- \*\*Salary periods:\*\* The source does not reliably identify whether reported salaries are annual or monthly. The system therefore labels the pay period as unspecified rather than assuming an annual salary.

\- \*\*LLM variability:\*\* Model-generated analysis can vary. Structured output and Pydantic validation help enforce the report format but do not guarantee factual accuracy.

\- \*\*Checkpoint persistence:\*\* In-memory checkpoints are lost when the backend restarts.

\- \*\*API limits:\*\* External API availability, rate limits, and network failures can interrupt retrieval.



\## 4. What's Next



Future improvements include persistent checkpoint storage, automated tests, better geographic and currency normalization, stronger source-level evidence for market insights, API monitoring, and more robust handling of large job datasets.



The next priority is improving geographic coverage and currency handling so that market reports are appropriate for the requested location.
