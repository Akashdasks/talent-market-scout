import './MarketReport.css';

function MarketReport({ report, analysisResult }) {
  if (!report) return null;

  const market = analysisResult?.market_analysis || {};
  const salary = market.salary_analysis || {};
  const recommendation = report.recommendations || {};
  const coverage = report.skill_coverage || {};
  const notes = report.run_notes || {};

  const currency = recommendation.currency || salary.currency || 'INR';

  function formatSalary(value) {
    if (value == null || !Number.isFinite(Number(value))) {
      return 'Not available';
    }

    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency,
      maximumFractionDigits: 0,
    }).format(value);
  }

  const annualStats = salary.annual_salary_statistics;
  const reportedStats = salary.reported_salary_statistics;

  const salaryStats = annualStats || reportedStats || null;

  const medianSalary = salaryStats?.median_salary;

  const salaryPeriod = annualStats
    ? 'INR annualized'
    : reportedStats
    ? 'INR (pay period not specified)'
    : 'Unavailable';

  const salaryRange = salaryStats?.middle_50_percent;

  const salaryMinimum = salaryRange?.minimum ?? recommendation.salary_min;

  const salaryMaximum = salaryRange?.maximum ?? recommendation.salary_max;

  function renderSkills(skills = []) {
    if (!Array.isArray(skills) || !skills.length) {
      return <p>No skills available.</p>;
    }

    return (
      <div className="skills-list">
        {skills.map((item, index) => {
          const skill = typeof item === 'string' ? item : item?.skill;

          if (!skill) return null;

          return (
            <span className="skill-tag" key={`${skill}-${index}`}>
              {skill}
              {typeof item === 'object' && item?.postings != null
                ? ` (${item.postings})`
                : ''}
            </span>
          );
        })}
      </div>
    );
  }

  return (
    <div className="market-report">
      {/* Market Overview */}
      <section className="report-card">
        <p className="section-label">MARKET OVERVIEW</p>
        <h3>{recommendation.suggested_title || 'Market Report'}</h3>
        <p>{report.summary}</p>
      </section>

      {/* Market Metrics */}
      <div className="metrics-grid">
        <article className="report-card metric-card">
          <h3>Job Postings</h3>
          <strong>{market.total_postings ?? 0}</strong>
          <p>Relevant postings analysed</p>
        </article>

        <article className="report-card metric-card">
          <h3>Median Salary</h3>
          <strong>
            {medianSalary != null ? formatSalary(medianSalary) : 'N/A'}
          </strong>
          <p>{salaryPeriod}</p>
        </article>

        <article className="report-card metric-card">
          <h3>Salary Coverage</h3>
          <strong>{salary.salary_disclosure_percentage ?? 0}%</strong>
          <p>Postings with reported salary values</p>
        </article>
      </div>

      {/* Salary Details */}
      <section className="report-card">
        <p className="section-label">COMPENSATION</p>
        <h3>Salary Analysis</h3>

        <p>
          <strong>Reported salary range:</strong>{' '}
          {salaryMinimum != null && salaryMaximum != null
            ? `${formatSalary(salaryMinimum)} – ${formatSalary(salaryMaximum)}`
            : 'Not available'}
        </p>

        <p>
          <strong>Pay period:</strong> {salaryPeriod}
        </p>

        <p>
          <strong>Postings with reported salaries:</strong>{' '}
          {salary.reported_salary_postings ?? salary.postings_with_salary ?? 0}
        </p>

        <p>
          <strong>Predicted salary postings:</strong>{' '}
          {salary.reported_predicted_salary_postings ??
            salary.predicted_salary_postings ??
            0}
        </p>

        <p>
          <strong>Unknown pay periods:</strong>{' '}
          {salary.unknown_period_postings ?? 0}
        </p>

        {salaryPeriod.includes('not specified') && (
          <p className="supporting-info">
            Salary values are displayed as reported by the source. They should
            not be interpreted as annual or monthly compensation.
          </p>
        )}
      </section>

      {/* Skill Coverage */}
      <section className="report-card">
        <p className="section-label">DATA QUALITY</p>
        <h3>Skill Extraction Coverage</h3>

        <div className="metrics-grid">
          <article className="metric-card">
            <strong>{coverage.coverage_percentage ?? 0}%</strong>
            <p>Successfully analysed</p>
          </article>

          <article className="metric-card">
            <strong>{coverage.postings_with_skills ?? 0}</strong>
            <p>Postings containing skills</p>
          </article>

          <article className="metric-card">
            <strong>{coverage.unprocessed_postings ?? 0}</strong>
            <p>Unprocessed postings</p>
          </article>
        </div>

        <p>
          <strong>Analysis status:</strong>{' '}
          {coverage.analysis_status || 'Unavailable'}
        </p>

        <p>
          <strong>Analysed:</strong> {coverage.analyzed_postings ?? 0} /{' '}
          {coverage.total_postings ?? 0}
        </p>

        <p>
          <strong>Analysed without skills:</strong>{' '}
          {coverage.postings_without_skills ?? 0}
        </p>

        <p>
          <strong>Skill presence:</strong>{' '}
          {coverage.skill_presence_percentage ?? 0}%
        </p>
      </section>

      {/* Market Insights */}
      <section className="report-card">
        <h3>Evidence-Based Market Insights</h3>

        {report.insights?.length ? (
          report.insights.map((insight, index) => (
            <article className="insight-item" key={index}>
              <h4>{insight.category}</h4>
              <p>{insight.finding}</p>

              <p className="supporting-info">
                Confidence: <strong>{insight.confidence}</strong>
                {' · '}
                Supporting postings: {insight.postings_count}
              </p>
            </article>
          ))
        ) : (
          <p>No market insights available.</p>
        )}
      </section>

      {/* Hiring Recommendations */}
      <section className="report-card">
        <h3>Hiring Recommendations</h3>

        <p>
          <strong>Role searched:</strong>{' '}
          {recommendation.suggested_title || 'Not available'}
        </p>

        <p>
          <strong>Salary range:</strong>{' '}
          {salaryMinimum != null && salaryMaximum != null
            ? `${formatSalary(salaryMinimum)} – ${formatSalary(salaryMaximum)}`
            : 'Not available'}
        </p>

        <p>
          <strong>Salary basis:</strong> {salaryPeriod}
        </p>

        <h4>Job Description</h4>
        <p>{recommendation.description || 'No job description available.'}</p>

        <h4>Top Requested Skills</h4>
        {renderSkills(recommendation.top_skills)}
      </section>

      {/* Hiring Outlook */}
      <section className="report-card">
        <p className="section-label">TALENT MARKET ASSESSMENT</p>
        <h3>Hiring Outlook</h3>
        <h2>{report.hiring_outlook}</h2>
        <p>{report.outlook_reason}</p>
      </section>

      {/* Run Notes */}
      <section className="report-card">
        <h3>Run Notes</h3>

        <p>
          <strong>Postings analysed:</strong> {notes.postings_analyzed ?? 0}
        </p>

        <h4>Questions Asked</h4>
        {notes.questions_asked?.length ? (
          <ul>
            {notes.questions_asked.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        ) : (
          <p>None</p>
        )}

        <h4>Answers Received</h4>
        {notes.answers_received?.length ? (
          <ul>
            {notes.answers_received.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        ) : (
          <p>None</p>
        )}

        <h4>Assumptions and Limitations</h4>
        {notes.assumptions?.length ? (
          <ul>
            {notes.assumptions.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        ) : (
          <p>None</p>
        )}
      </section>
    </div>
  );
}

export default MarketReport;
