import './HiringForm.css';

function HiringForm({
  role,
  setRole,
  location,
  setLocation,
  loading,
  onSubmit,
}) {
  return (
    <section className="panel-section">
      <p className="section-label">HIRING REQUEST</p>

      <form onSubmit={onSubmit}>
        <label htmlFor="role">Job role / title</label>
        <input
          id="role"
          value={role}
          onChange={e => setRole(e.target.value)}
          placeholder="e.g. Mid-Level Data Analyst"
          required
        />

        <label htmlFor="location">Location</label>
        <input
          id="location"
          value={location}
          onChange={e => setLocation(e.target.value)}
          placeholder="e.g. Bangalore"
          required
        />

        <button className="primary-button" type="submit" disabled={loading}>
          {loading ? 'Analysing market...' : 'Search'}
        </button>
      </form>
    </section>
  );
}

export default HiringForm;
