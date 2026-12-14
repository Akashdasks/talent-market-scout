# Talent Market Scout

Talent Market Scout is an AI-powered job market research application. It collects job listings and analyzes salary information, in-demand skills, and hiring trends for a requested role.

## Features

- Collects job listings using the Adzuna API.
- Normalizes available salary information.
- Extracts skills using Google Gemini.
- Analyzes market demand and hiring trends.
- Generates structured market reports.
- Uses LangGraph to coordinate the analysis workflow.
- Provides a FastAPI backend and React frontend.

## Technology Stack

- **Backend:** Python, FastAPI, Pydantic
- **AI workflow:** LangGraph, LangChain
- **Language model:** Google Gemini
- **Job data:** Adzuna API
- **Frontend:** React, Vite, CSS

## Prerequisites

- Python 3.10 or later
- Node.js and npm
- An Adzuna API account
- A Google AI API key

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/Akashdasks/talent-market-scout.git
cd talent-market-scout
```

### 2. Configure environment variables

Copy the example file into the backend:

```powershell
Copy-Item .env.example backend/.env
```

Add your credentials to `backend/.env`:

```env
ADZUNA_APP_ID=your_adzuna_app_id
ADZUNA_APP_KEY=your_adzuna_app_key
GOOGLE_API_KEY=your_google_api_key
```

Never commit your actual `.env` file or API credentials.

### 3. Install backend dependencies

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 4. Run the backend

From the `backend` directory:

```powershell
python -m uvicorn api:app --reload
```

Backend URL: `http://127.0.0.1:8000`

### 5. Install and run the frontend

Open a second terminal from the project root:

```powershell
cd frontend
npm install
npm run dev
```

Open the local URL displayed by Vite in your browser.

## Environment Variables

| Variable         | Description            |
| ---------------- | ---------------------- |
| `ADZUNA_APP_ID`  | Adzuna application ID  |
| `ADZUNA_APP_KEY` | Adzuna application key |
| `GOOGLE_API_KEY` | Google Gemini API key  |

## Known Limitations

- Job listing availability depends on Adzuna API coverage, query parameters, and API limits.
- Salary information may be missing or may not specify a pay period. Salary figures should not automatically be interpreted as annual salaries.
- AI-generated skill extraction and market insights may contain inaccuracies and should be treated as estimates.
- Results depend on the quality, location, and size of the collected job sample.
- The project currently provides local development instructions; production deployment and automated CI checks are not yet configured.

## Security

- Store credentials only in `backend/.env`.
- Use `.env.example` as a placeholder template.
- Never commit API keys, secrets, virtual environments, or dependency folders.
