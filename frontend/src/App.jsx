import { useState } from 'react';
import './App.css';

import HiringForm from './components/HiringForm';
import ClarificationForm from './components/ClarificationForm';
import ExecutionTimeline from './components/ExecutionTimeline';
import MarketReport from './components/MarketReport';

const API_URL = 'https://talent-market-scout-api-43v9.onrender.com';

function App() {
  const [role, setRole] = useState('');
  const [location, setLocation] = useState('');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const [report, setReport] = useState(null);
  const [analysisResult, setAnalysisResult] = useState(null);

  const [threadId, setThreadId] = useState(null);
  const [questions, setQuestions] = useState([]);

  const [workflowStatus, setWorkflowStatus] = useState('idle');

  const currentQuestion = questions[0];

  function handleCompleted(data) {
    setReport(data.market_brief);
    setAnalysisResult(data.result);
    setQuestions([]);
    setWorkflowStatus('completed');
  }

  async function handleStart(event) {
    event.preventDefault();

    setLoading(true);
    setError('');
    setReport(null);
    setAnalysisResult(null);
    setQuestions([]);
    setThreadId(null);
    setWorkflowStatus('processing');

    try {
      const response = await fetch(`${API_URL}/analyze`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          role,
          location,
          seniority: '',
          domain: '',
        }),
      });

      if (!response.ok) {
        throw new Error(`API request failed: ${response.status}`);
      }

      const data = await response.json();

      setThreadId(data.thread_id);

      if (data.status === 'needs_clarification') {
        setQuestions(data.questions || []);
        setWorkflowStatus('clarifying');
      } else if (data.status === 'completed') {
        handleCompleted(data);
      } else {
        throw new Error('Unexpected response from analysis API.');
      }
    } catch (err) {
      setError(err.message || 'Something went wrong.');
      setWorkflowStatus('idle');
    } finally {
      setLoading(false);
    }
  }

  async function handleAnswer(answer) {
    if (!threadId) {
      setError('No active analysis session. Please start again.');
      return;
    }

    setLoading(true);
    setError('');
    setWorkflowStatus('processing');

    const previousQuestions = questions;
    setQuestions([]);

    try {
      const response = await fetch(`${API_URL}/resume`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          thread_id: threadId,
          answer,
        }),
      });

      if (!response.ok) {
        throw new Error(`Resume request failed: ${response.status}`);
      }

      const data = await response.json();

      if (data.status === 'needs_clarification') {
        setQuestions(data.questions || []);
        setWorkflowStatus('clarifying');
      } else if (data.status === 'completed') {
        handleCompleted(data);
      } else {
        throw new Error('Unexpected response from resume API.');
      }
    } catch (err) {
      setError(err.message || 'Something went wrong.');
      setQuestions(previousQuestions);
      setWorkflowStatus('clarifying');
    } finally {
      setLoading(false);
    }
  }

  const pageTitle = role
    ? `${role}${location ? ` — ${location}` : ''}`
    : 'Your Market Brief';

  return (
    <main className="workspace">
      {/* LEFT SIDEBAR */}
      <aside className="left-panel">
        <section className="brand">
          <h2>Talent Market Scout</h2>
          <span>AI WORKBENCH</span>
        </section>

        <HiringForm
          role={role}
          setRole={setRole}
          location={location}
          setLocation={setLocation}
          loading={loading}
          onSubmit={handleStart}
        />

        <ExecutionTimeline workflowStatus={workflowStatus} />
      </aside>

      {/* RIGHT WORKSPACE */}
      <section className="right-panel">
        <header className="report-top">
          <div>
            <h2>{pageTitle}</h2>
            <p>Market intelligence report</p>
          </div>

          <span className="report-status">
            {loading
              ? 'Processing'
              : workflowStatus === 'clarifying'
              ? 'Awaiting clarification'
              : report
              ? 'Analysis completed'
              : 'Awaiting analysis'}
          </span>
        </header>

        {/* ERROR MESSAGE */}
        {error && (
          <section className="report-card error-card">
            <h3>Something went wrong</h3>
            <p>{error}</p>
            <p>Check that your FastAPI server is running on port 8000.</p>
          </section>
        )}

        {/* INITIAL STATE */}
        {!report && !currentQuestion && !loading && !error && (
          <section className="report-card">
            <h3>Welcome to Talent Market Scout</h3>
            <p>
              Enter a job role and location to discover talent demand,
              compensation benchmarks, requested skills and hiring outlook.
            </p>
          </section>
        )}

        {/* LOADING STATE */}
        {loading && (
          <section className="report-card">
            <h3>
              {workflowStatus === 'processing'
                ? 'Research in progress'
                : 'Processing'}
            </h3>

            <p>
              The backend is executing your LangGraph workflow. Gemini and
              Adzuna may be processing your request. The exact execution stage
              is not currently streamed to the frontend.
            </p>
          </section>
        )}

        {/* GEMINI CLARIFICATION */}
        {currentQuestion && !loading && (
          <ClarificationForm
            key={`${threadId}-${currentQuestion.field}-${currentQuestion.question}`}
            question={currentQuestion}
            loading={loading}
            onSubmit={handleAnswer}
          />
        )}

        {/* FINAL MARKET REPORT */}
        {report && (
          <MarketReport report={report} analysisResult={analysisResult} />
        )}
      </section>
    </main>
  );
}

export default App;
