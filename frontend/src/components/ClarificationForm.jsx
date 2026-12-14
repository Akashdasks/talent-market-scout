import { useState } from 'react';
import './ClarificationForm.css';

function ClarificationForm({ question, loading, onSubmit }) {
  const [answer, setAnswer] = useState('');

  function handleSubmit(event) {
    event.preventDefault();

    if (!answer.trim()) return;

    onSubmit(answer.trim());
    setAnswer('');
  }

  if (!question) return null;

  return (
    <section className="report-card clarification-card">
      <div className="clarification-header">
        <span className="section-label">CLARIFICATION</span>
      </div>

      <h3>Let's refine your hiring request</h3>

      <p>{question.question}</p>

      <form onSubmit={handleSubmit}>
        <input
          type="text"
          value={answer}
          onChange={e => setAnswer(e.target.value)}
          placeholder="Type your answer..."
          required
        />

        <button
          className="primary-button"
          type="submit"
          disabled={loading || !answer.trim()}
        >
          {loading ? 'Submitting...' : 'Continue'}
        </button>
      </form>
    </section>
  );
}

export default ClarificationForm;
