import { useEffect, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { api } from '../api/client';
import { SEVERITY_TONE } from '../constants';
import { fetchComplaints, loadComplaint } from '../store/complaintSlice';

export default function ComplaintRegister() {
  const dispatch = useDispatch();
  const { list, listLoading, vocabularies, complaintId } = useSelector(
    (s) => s.complaint,
  );
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [auditFor, setAuditFor] = useState(null);
  const [audit, setAudit] = useState([]);

  useEffect(() => {
    const timer = setTimeout(
      () => dispatch(fetchComplaints({ search, status })),
      250, // debounce: the register refetches as the reviewer types
    );
    return () => clearTimeout(timer);
  }, [dispatch, search, status]);

  const showAudit = async (id) => {
    if (auditFor === id) {
      setAuditFor(null);
      return;
    }
    setAuditFor(id);
    setAudit(await api.auditTrail(id).catch(() => []));
  };

  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>Complaint Register</h2>
          <p className="card-sub">
            Records are never deleted — status changes supersede them, and every
            write is captured in the audit trail.
          </p>
        </div>
        <div className="register-filters">
          <input
            placeholder="Search number, customer, product, batch…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            {(vocabularies.status || []).map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="card-body no-pad">
        <div className="table-wrap">
          <table className="register">
            <thead>
              <tr>
                <th>Number</th>
                <th>Customer</th>
                <th>Product</th>
                <th>Batch</th>
                <th>Type</th>
                <th>Date</th>
                <th>Severity</th>
                <th>Status</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {listLoading && (
                <tr>
                  <td colSpan={9} className="table-empty">
                    Loading…
                  </td>
                </tr>
              )}
              {!listLoading && list.length === 0 && (
                <tr>
                  <td colSpan={9} className="table-empty">
                    No complaints on file. Run <code>python -m app.seed</code> to load
                    the demonstration records.
                  </td>
                </tr>
              )}
              {list.map((row) => (
                <RegisterRow
                  key={row.id}
                  row={row}
                  active={row.id === complaintId}
                  expanded={auditFor === row.id}
                  audit={audit}
                  onOpen={() => dispatch(loadComplaint(row.id))}
                  onAudit={() => showAudit(row.id)}
                />
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}

function RegisterRow({ row, active, expanded, audit, onOpen, onAudit }) {
  return (
    <>
      <tr className={active ? 'active-row' : ''}>
        <td className="mono">{row.complaint_number}</td>
        <td>{row.customer_name || '—'}</td>
        <td>{row.product_name || '—'}</td>
        <td className="mono">{row.batch_number || '—'}</td>
        <td className="tight">{row.complaint_type || '—'}</td>
        <td className="mono">{row.complaint_date || '—'}</td>
        <td>
          {row.initial_severity ? (
            <span className={`sev sev-${SEVERITY_TONE[row.initial_severity] || 'low'}`}>
              {row.initial_severity}
            </span>
          ) : (
            '—'
          )}
        </td>
        <td>
          <span className="status-pill">{row.status}</span>
        </td>
        <td className="row-actions">
          <button type="button" onClick={onOpen}>
            Open
          </button>
          <button type="button" onClick={onAudit}>
            {expanded ? 'Hide trail' : 'Audit trail'}
          </button>
        </td>
      </tr>
      {expanded && (
        <tr className="audit-row">
          <td colSpan={9}>
            <div className="audit">
              {audit.length === 0 && <p className="muted">No audit entries.</p>}
              {audit.map((entry) => (
                <div key={entry.id} className="audit-entry">
                  <span className={`audit-actor ${entry.actor_kind}`}>
                    {entry.actor_kind === 'ai' ? '✦' : '●'} {entry.actor}
                  </span>
                  <span className="audit-action">{entry.action}</span>
                  <span className="audit-time">
                    {new Date(entry.created_at).toLocaleString()}
                  </span>
                  {entry.details && (
                    <pre className="audit-details">
                      {JSON.stringify(entry.details, null, 2)}
                    </pre>
                  )}
                </div>
              ))}
            </div>
          </td>
        </tr>
      )}
    </>
  );
}
