import './ExecutionTimeline.css';

const steps = [
  'Intake',
  'Clarify HITL',
  'Plan & Fetch',
  'Batch Analyse',
  'Write Brief',
];

function ExecutionTimeline({ workflowStatus }) {
  function getStepStatus(index) {
    if (workflowStatus === 'completed') {
      return 'completed';
    }

    if (workflowStatus === 'idle') {
      return 'pending';
    }

    if (index === 0) {
      return 'completed';
    }

    if (workflowStatus === 'clarifying' || workflowStatus === 'resuming') {
      return index === 1 ? 'active' : 'pending';
    }

    // The backend does not currently stream intermediate stages.
    // Do not claim that a particular stage is active.
    if (workflowStatus === 'processing') {
      return 'pending';
    }

    return 'pending';
  }

  return (
    <section className="panel-section execution-section">
      <p className="section-label">LANGGRAPH EXECUTION STATE</p>

      {workflowStatus === 'processing' && (
        <p className="supporting-info">
          Backend execution in progress. Individual stage updates are not
          currently available.
        </p>
      )}

      <div className="timeline">
        {steps.map((step, index) => {
          const status = getStepStatus(index);

          return (
            <div className="timeline-item" key={step}>
              <div className={`timeline-dot ${status}-dot`} />

              <div>
                <strong>
                  {index + 1}. {step}
                </strong>

                <p>
                  {status === 'completed'
                    ? 'Completed'
                    : status === 'active'
                    ? 'In progress'
                    : 'Pending'}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}

export default ExecutionTimeline;
