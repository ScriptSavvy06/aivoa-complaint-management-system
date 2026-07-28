import { useDispatch, useSelector } from 'react-redux';
import { setField } from '../store/complaintSlice';

const PLACEHOLDER = 'Awaiting AI extraction…';

/**
 * One form control.
 *
 * The AI badge is the point of this component: any value the agent supplied is
 * visibly marked with its confidence, and the mark disappears the instant the
 * reviewer edits it. A QA reviewer signing a regulated record has to be able to
 * tell at a glance which values they authored and which they are accepting.
 */
export default function Field({
  name,
  label,
  type = 'text',
  options,
  rows,
  suffix,
  span,
}) {
  const dispatch = useDispatch();
  const value = useSelector((s) => s.complaint.form[name]);
  const confidence = useSelector((s) => s.complaint.aiFilled[name]);
  const evidence = useSelector((s) => s.intake.evidence[name]);
  // Selecting the boolean rather than the object keeps this component from
  // re-rendering every time any other field's badge changes.
  const isAi = useSelector((s) => name in s.complaint.aiFilled);

  const onChange = (e) =>
    dispatch(setField({ field: name, value: e.target.value }));

  const confidenceTone =
    confidence == null ? 'unknown' : confidence >= 0.8 ? 'high' : confidence >= 0.5 ? 'med' : 'low';

  return (
    <div className={`field ${span ? 'field-span' : ''}`}>
      <div className="field-head">
        <label htmlFor={name}>{label}</label>
        {isAi && (
          <span
            className={`ai-badge ai-${confidenceTone}`}
            title={
              evidence
                ? `Extracted from: “${evidence}”`
                : 'Populated by the AI intake assistant'
            }
          >
            AI
            {confidence != null && ` ${Math.round(confidence * 100)}%`}
          </span>
        )}
      </div>

      <div className={`control ${isAi ? 'control-ai' : ''}`}>
        {options ? (
          <select id={name} value={value} onChange={onChange}>
            <option value="">{PLACEHOLDER}</option>
            {options.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        ) : rows ? (
          <textarea
            id={name}
            rows={rows}
            value={value}
            onChange={onChange}
            placeholder={PLACEHOLDER}
          />
        ) : (
          <input
            id={name}
            type={type}
            value={value}
            onChange={onChange}
            placeholder={type === 'date' ? '' : PLACEHOLDER}
          />
        )}
        {suffix && <span className="control-suffix">{suffix}</span>}
      </div>
    </div>
  );
}
