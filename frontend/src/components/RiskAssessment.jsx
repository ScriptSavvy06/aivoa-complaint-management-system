import { useState } from 'react';
import { useSelector } from 'react-redux';
import { RISK_TONE } from '../constants';

const TABS = [
  { id: 'risk', label: 'Risk Assessment' },
  { id: 'quality', label: 'Completeness & Duplicates' },
  { id: 'rca', label: 'Root Cause & CAPA' },
  { id: 'summary', label: 'Summary' },
];

export default function RiskAssessment() {
  const assessment = useSelector((s) => s.intake.assessment);
  const running = useSelector((s) => s.intake.running);
  const [tab, setTab] = useState('risk');

  if (!assessment) {
    return (
      <section className="card">
        <div className="card-head">
          <h2>AI Copilot Risk Assessment</h2>
        </div>
        <div className="card-body">
          <div className="skeleton-stack">
            {running ? 'Assessment in progress…' : 'No assessment yet.'}
          </div>
        </div>
      </section>
    );
  }

  const { risk = {}, models_used = {}, latency_ms } = assessment;

  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>AI Copilot Risk Assessment</h2>
          <p className="card-sub">
            {Object.entries(models_used)
              .map(([step, model]) => `${step}: ${model}`)
              .join(' · ') || 'No model calls recorded'}
            {latency_ms ? ` · ${(latency_ms / 1000).toFixed(1)}s total model time` : ''}
          </p>
        </div>
        {risk.risk_level && (
          <span className={`risk-chip risk-${RISK_TONE[risk.risk_level] || 'medium'}`}>
            {risk.risk_level} · {risk.risk_score}/100
          </span>
        )}
      </div>

      <div className="tabs">
        {TABS.map((t) => (
          <button
            key={t.id}
            className={tab === t.id ? 'active' : ''}
            onClick={() => setTab(t.id)}
            type="button"
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="card-body">
        {tab === 'risk' && <RiskTab risk={risk} />}
        {tab === 'quality' && <QualityTab assessment={assessment} />}
        {tab === 'rca' && <RcaTab assessment={assessment} />}
        {tab === 'summary' && <SummaryTab assessment={assessment} />}
      </div>
    </section>
  );
}

function RiskTab({ risk }) {
  if (!risk.risk_level) return <Empty>Risk assessment unavailable.</Empty>;

  return (
    <div className="panel-grid">
      <div className="panel panel-wide">
        <RiskMeter level={risk.risk_level} score={risk.risk_score} />
        <p className="panel-text">{risk.rationale}</p>
        <div className="mini-grid">
          <Mini label="Probability" value={risk.probability} />
          <Mini label="Detectability" value={risk.detectability} />
          <Mini label="Batch impact" value={risk.batch_impact} />
        </div>
      </div>

      <Panel title="Patient safety impact">{risk.patient_safety_impact}</Panel>
      <Panel title="Severity of harm">{risk.severity_of_harm}</Panel>
      <Panel title="GMP systems implicated">{risk.gmp_impact}</Panel>

      <div
        className={`panel panel-flag ${risk.regulatory_reportable ? 'flag-on' : 'flag-off'}`}
      >
        <div className="panel-title">
          Regulatory reportability
          <span className="flag-pill">
            {risk.regulatory_reportable ? 'REPORTABLE' : 'Not reportable'}
          </span>
        </div>
        <p className="panel-text">{risk.regulatory_rationale}</p>
      </div>

      <Panel title="Recall consideration">{risk.recall_consideration}</Panel>

      {risk.immediate_actions?.length > 0 && (
        <div className="panel panel-wide">
          <div className="panel-title">Immediate actions (next 24–48 h)</div>
          <ol className="action-list">
            {risk.immediate_actions.map((action, i) => (
              <li key={i}>{action}</li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}

function QualityTab({ assessment }) {
  const completeness = assessment.completeness || {};
  const duplicates = assessment.duplicates || [];

  return (
    <div className="panel-grid">
      <div className="panel panel-wide">
        <div className="panel-title">
          Complaint completeness
          <span className="score-pill">{completeness.score ?? 0}%</span>
        </div>

        <div className="progress-track thin">
          <div
            className={`progress-fill ${completeness.missing_mandatory?.length ? 'warn' : 'ok'}`}
            style={{ width: `${completeness.score ?? 0}%` }}
          />
        </div>

        <div className="chip-row">
          <span
            className={`chip ${completeness.ready_for_investigation ? 'chip-ok' : 'chip-warn'}`}
          >
            {completeness.ready_for_investigation
              ? 'Ready for investigation'
              : 'Not ready — information outstanding'}
          </span>
          {completeness.narrative_quality && (
            <span className="chip">Narrative: {completeness.narrative_quality}</span>
          )}
        </div>

        {completeness.missing_mandatory?.length > 0 && (
          <div className="notice notice-error compact">
            <strong>Missing mandatory fields</strong>
            <p>{completeness.missing_mandatory.join(', ')}</p>
            <small>Required by 21 CFR 211.198(b) before the complaint file is complete.</small>
          </div>
        )}

        {completeness.missing_recommended?.length > 0 && (
          <div className="notice notice-warn compact">
            <strong>Recommended fields not captured</strong>
            <p>{completeness.missing_recommended.join(', ')}</p>
          </div>
        )}

        {completeness.gaps?.length > 0 && (
          <>
            <div className="panel-title sub">Investigation gaps</div>
            <ul className="gap-list">
              {completeness.gaps.map((gap, i) => (
                <li key={i}>
                  <strong>{gap.field}</strong> — {gap.issue}
                  <span className="gap-why">{gap.why_it_matters}</span>
                </li>
              ))}
            </ul>
          </>
        )}

        {completeness.customer_follow_up?.length > 0 && (
          <>
            <div className="panel-title sub">Suggested questions for the customer</div>
            <ol className="action-list">
              {completeness.customer_follow_up.map((q, i) => (
                <li key={i}>{q}</li>
              ))}
            </ol>
          </>
        )}
      </div>

      <div className="panel panel-wide">
        <div className="panel-title">
          Duplicate detection
          <span className="score-pill">{duplicates.length} match(es)</span>
        </div>
        {duplicates.length === 0 ? (
          <p className="panel-text muted">
            No duplicate or related complaint found on file. Scored deterministically
            on batch, product, customer, defect type and narrative similarity.
          </p>
        ) : (
          <div className="dup-list">
            {duplicates.map((dup) => (
              <div key={dup.complaint_id} className="dup">
                <div className="dup-head">
                  <span className="dup-number">{dup.complaint_number}</span>
                  <span
                    className={`dup-label ${dup.score >= 82 ? 'strong' : dup.score >= 68 ? 'medium' : 'weak'}`}
                  >
                    {dup.label} · {dup.score}%
                  </span>
                </div>
                <div className="dup-meta">
                  {dup.product_name} · Batch {dup.batch_number} · {dup.complaint_type} ·{' '}
                  {dup.complaint_date} · {dup.status}
                </div>
                <ul className="dup-reasons">
                  {dup.matched_on.map((reason, i) => (
                    <li key={i}>{reason}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function RcaTab({ assessment }) {
  const causes = assessment.root_causes || [];
  const capa = assessment.capa || {};
  const questions = assessment.investigation_questions || [];

  return (
    <div className="panel-grid">
      <div className="panel panel-wide">
        <div className="panel-title">Root cause hypotheses (ranked)</div>
        {causes.length === 0 ? (
          <Empty>No hypotheses generated.</Empty>
        ) : (
          <div className="cause-list">
            {causes.map((cause, i) => (
              <div key={i} className="cause">
                <div className="cause-head">
                  <span className="cause-rank">{i + 1}</span>
                  <span className="cause-title">{cause.hypothesis}</span>
                  <span className={`likelihood likelihood-${(cause.likelihood || '').toLowerCase()}`}>
                    {cause.likelihood}
                  </span>
                  <span className="cause-cat">{cause.category}</span>
                </div>
                <p className="panel-text">{cause.rationale}</p>
                {cause.how_to_verify && (
                  <p className="verify">
                    <strong>Verify by:</strong> {cause.how_to_verify}
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <Panel title="Immediate correction" list={capa.immediate_correction} />
      <Panel title="Corrective actions" list={capa.corrective_actions} />
      <Panel title="Preventive actions" list={capa.preventive_actions} />
      <Panel title="Effectiveness check">{capa.effectiveness_check}</Panel>

      {questions.length > 0 && (
        <div className="panel panel-wide">
          <div className="panel-title">Questions the investigation must answer</div>
          <ol className="action-list">
            {questions.map((q, i) => (
              <li key={i}>{q}</li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}

function SummaryTab({ assessment }) {
  return (
    <div className="panel-grid">
      <div className="panel panel-wide">
        <div className="panel-title">QA management summary</div>
        {assessment.summary ? (
          <p className="summary-text">{assessment.summary}</p>
        ) : (
          <Empty>No summary generated.</Empty>
        )}
      </div>
    </div>
  );
}

function RiskMeter({ level, score }) {
  const tone = RISK_TONE[level] || 'medium';
  return (
    <div className="meter">
      <div className={`meter-score meter-${tone}`}>{score}</div>
      <div className="meter-body">
        <div className="meter-level">{level} risk</div>
        <div className="meter-track">
          <div className={`meter-fill meter-${tone}`} style={{ width: `${score}%` }} />
        </div>
        <div className="meter-scale">
          <span>Low</span>
          <span>Medium</span>
          <span>High</span>
          <span>Critical</span>
        </div>
      </div>
    </div>
  );
}

function Panel({ title, children, list }) {
  const empty = list ? !list.length : !children;
  return (
    <div className="panel">
      <div className="panel-title">{title}</div>
      {empty ? (
        <p className="panel-text muted">Not assessed.</p>
      ) : list ? (
        <ul className="action-list">
          {list.map((item, i) => (
            <li key={i}>{item}</li>
          ))}
        </ul>
      ) : (
        <p className="panel-text">{children}</p>
      )}
    </div>
  );
}

function Mini({ label, value }) {
  return (
    <div className="mini">
      <div className="mini-label">{label}</div>
      <div className="mini-value">{value || '—'}</div>
    </div>
  );
}

function Empty({ children }) {
  return <p className="panel-text muted">{children}</p>;
}
