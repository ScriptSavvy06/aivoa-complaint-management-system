import { useEffect, useState } from 'react';
import { useSelector } from 'react-redux';
import { api } from '../api/client';

export default function Header() {
  const stats = useSelector((s) => s.complaint.stats);
  const [health, setHealth] = useState(null);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth({ status: 'down' }));
  }, []);

  const critical = stats.by_severity?.Critical ?? 0;

  return (
    <header className="topbar">
      <div className="topbar-brand">
        <div className="topbar-mark">Q</div>
        <div>
          <div className="topbar-title">AIVOA Quality Management System</div>
          <div className="topbar-sub">Customer Complaint Module · API &amp; FDF</div>
        </div>
      </div>

      <div className="topbar-stats">
        <Stat label="On file" value={stats.total ?? '—'} />
        <Stat label="Open" value={stats.open ?? '—'} />
        <Stat label="Critical" value={critical} tone={critical ? 'critical' : undefined} />
        <Stat
          label="Reportable"
          value={stats.regulatory_reportable ?? '—'}
          tone={stats.regulatory_reportable ? 'warn' : undefined}
        />
      </div>

      <div className={`topbar-health ${health?.llm_configured ? 'ok' : 'bad'}`}>
        <span className="dot" />
        {health === null
          ? 'Connecting…'
          : health.llm_configured
            ? `Groq · ${health.models.fast}`
            : 'GROQ_API_KEY not set'}
      </div>
    </header>
  );
}

function Stat({ label, value, tone }) {
  return (
    <div className={`stat ${tone ? `stat-${tone}` : ''}`}>
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
    </div>
  );
}
