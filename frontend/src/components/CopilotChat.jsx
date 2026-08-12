import { useEffect, useRef, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { askCopilot } from '../store/copilotSlice';
import { applyEdit } from '../store/complaintSlice';
import { pushToast } from '../store/uiSlice';

const SUGGESTIONS = [
  'Is this reportable to the regulator?',
  'What should I ask the customer next?',
  'Justify the severity classification.',
];

export default function CopilotChat() {
  const dispatch = useDispatch();
  const { messages, sending } = useSelector((s) => s.copilot);
  const hasContext = useSelector(
    (s) => Boolean(s.intake.assessment) || Boolean(s.complaint.form.product_name),
  );
  const [draft, setDraft] = useState('');
  const scroller = useRef(null);

  useEffect(() => {
    scroller.current?.scrollTo({
      top: scroller.current.scrollHeight,
      behavior: 'smooth',
    });
  }, [messages.length, sending]);

  const send = (question) => {
    const text = (question ?? draft).trim();
    if (!text || sending) return;
    dispatch(askCopilot(text)).then((action) => {
      // Action is fulfilled when the thunk completes
      if (action.payload && action.payload.edits) {
        const { edits, edit_confidence } = action.payload;
        dispatch(
          applyEdit({
            edits,
            confidence: edit_confidence,
          }),
        );
        const editedFields = Object.keys(edits).join(', ');
        dispatch(
          pushToast({
            kind: 'info',
            message: `Updated: ${editedFields}`,
          }),
        );
      }
    });
    setDraft('');
  };

  return (
    <div className="copilot">
      <div className="copilot-head">AI Assistant</div>

      <div className="copilot-log" ref={scroller}>
        {messages.map((message, index) => (
          <div key={index} className={`bubble bubble-${message.role}`}>
            {message.role === 'assistant' && <span className="bubble-avatar">✦</span>}
            <div className="bubble-text">{message.content}</div>
          </div>
        ))}
        {sending && (
          <div className="bubble bubble-assistant">
            <span className="bubble-avatar">✦</span>
            <div className="bubble-text typing">
              <span />
              <span />
              <span />
            </div>
          </div>
        )}
      </div>

      {hasContext && messages.length <= 1 && (
        <div className="suggestions">
          {SUGGESTIONS.map((s) => (
            <button key={s} type="button" onClick={() => send(s)}>
              {s}
            </button>
          ))}
        </div>
      )}

      <form
        className="copilot-input"
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="Ask me anything about this complaint…"
          disabled={sending}
        />
        <button type="submit" disabled={sending || !draft.trim()} aria-label="Send">
          ➤
        </button>
      </form>

      <p className="disclaimer">
        AI responses may contain errors. All values require QA review before the
        record is approved.
      </p>
    </div>
  );
}
