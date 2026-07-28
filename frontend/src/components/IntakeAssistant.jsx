import { useRef, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import CopilotChat from './CopilotChat';
import {
  clearIntake,
  runAnalysis,
  setMode,
  setSourceText,
  uploadDocument,
} from '../store/intakeSlice';

const ACCEPT = '.pdf,.docx,.txt,.eml,.md';

export default function IntakeAssistant() {
  const dispatch = useDispatch();
  const intake = useSelector((s) => s.intake);
  const fileInput = useRef(null);
  const [dragging, setDragging] = useState(false);

  const handleFiles = (files) => {
    if (files?.[0]) dispatch(uploadDocument(files[0]));
  };

  const onDrop = (event) => {
    event.preventDefault();
    setDragging(false);
    handleFiles(event.dataTransfer.files);
  };

  const busy = intake.running || intake.uploading;
  const hasText = intake.sourceText.trim().length >= 20;

  return (
    <section className="card assistant-card">
      <div className="card-head">
        <div>
          <h2>
            <span className="spark">✦</span> AI Complaint Intake Assistant
          </h2>
          <p className="card-sub">LangGraph · Groq</p>
        </div>
        <span className="beta-chip">BETA</span>
      </div>

      <div className="card-body assistant-body">
        <div className="mode-toggle">
          <button
            className={intake.mode === 'upload' ? 'active' : ''}
            onClick={() => dispatch(setMode('upload'))}
            type="button"
          >
            Upload document
          </button>
          <button
            className={intake.mode === 'paste' ? 'active' : ''}
            onClick={() => dispatch(setMode('paste'))}
            type="button"
          >
            Paste text / email
          </button>
        </div>

        {intake.mode === 'upload' ? (
          <>
            <div
              className={`dropzone ${dragging ? 'dragging' : ''} ${intake.documentName ? 'loaded' : ''}`}
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={onDrop}
              onClick={() => fileInput.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => e.key === 'Enter' && fileInput.current?.click()}
            >
              <input
                ref={fileInput}
                type="file"
                accept={ACCEPT}
                hidden
                onChange={(e) => handleFiles(e.target.files)}
              />
              <div className="dropzone-icon">⇪</div>
              {intake.uploading ? (
                <p>Reading document…</p>
              ) : intake.documentName ? (
                <>
                  <p className="dropzone-file">{intake.documentName}</p>
                  <p className="dropzone-meta">
                    {intake.characters.toLocaleString()} characters extracted · click to
                    replace
                  </p>
                </>
              ) : (
                <>
                  <p>
                    Drag &amp; drop complaint document here
                    <br />
                    or <span className="link">click to browse</span>
                  </p>
                </>
              )}
            </div>
            <div className="format-note">
              Supported formats: PDF, DOCX, TXT, EML · Max file size 10 MB
            </div>
          </>
        ) : (
          <textarea
            className="paste-area"
            rows={9}
            placeholder="Paste the complaint email or letter here…"
            value={intake.sourceText}
            onChange={(e) => dispatch(setSourceText(e.target.value))}
          />
        )}

        <div className="assistant-actions">
          <button
            type="button"
            className="btn btn-primary btn-block"
            disabled={!hasText || busy}
            onClick={() => dispatch(runAnalysis())}
          >
            {intake.running ? 'Analysing…' : 'Extract & Assess with AI'}
          </button>
          {(intake.sourceText || intake.documentName) && !busy && (
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => dispatch(clearIntake())}
            >
              Clear
            </button>
          )}
        </div>

        {(intake.running || intake.progress > 0) && <ExtractionProgress intake={intake} />}

        {intake.warnings.length > 0 && (
          <div className="notice notice-warn">
            <strong>Validation notes</strong>
            <ul>
              {intake.warnings.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
          </div>
        )}

        {intake.errors.length > 0 && (
          <div className="notice notice-error">
            <strong>Issues</strong>
            <ul>
              {intake.errors.map((e, i) => (
                <li key={i}>{e}</li>
              ))}
            </ul>
          </div>
        )}

        <CopilotChat />
      </div>
    </section>
  );
}

/**
 * Progress is driven entirely by events the graph emits, so the stage list is
 * a real reflection of which LangGraph nodes have finished — not a timer.
 */
function ExtractionProgress({ intake }) {
  return (
    <div className="progress-block">
      <div className="progress-head">
        <span>Extraction progress</span>
        <span className="progress-pct">{intake.progress}%</span>
      </div>
      <div className="progress-track">
        <div className="progress-fill" style={{ width: `${intake.progress}%` }} />
      </div>
      <p className="progress-message">{intake.message}</p>

      {intake.pipeline.length > 0 && (
        <ol className="stage-list">
          {intake.pipeline.map((stage) => {
            const done = intake.completedNodes.includes(stage.id);
            const active =
              !done &&
              intake.running &&
              intake.completedNodes.length ===
                intake.pipeline.findIndex((s) => s.id === stage.id);
            return (
              <li
                key={stage.id}
                className={done ? 'done' : active ? 'active' : 'pending'}
              >
                <span className="stage-dot">{done ? '✓' : active ? '•' : ''}</span>
                {stage.label}
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
