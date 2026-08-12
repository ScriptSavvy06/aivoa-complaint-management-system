import { createAsyncThunk, createSlice } from '@reduxjs/toolkit';
import { api } from '../api/client';

const GREETING = {
  role: 'assistant',
  content:
    'Upload a complaint document or paste the text above and I will extract the details and populate the form for you. Once a complaint is loaded you can ask me anything about it — risk, regulatory reportability, likely root cause, or what to ask the customer next.',
};

export const askCopilot = createAsyncThunk(
  'copilot/ask',
  async (question, { getState, rejectWithValue }) => {
    const { complaint, intake, copilot } = getState();
    try {
      const response = await api.askCopilot({
        question,
        complaint_id: complaint.complaintId,
        draft: complaint.form,
        source_text: intake.sourceText || null,
        assessment: intake.assessment,
        // Last few turns only; the backend trims again, but sending less keeps
        // the request small on a long conversation.
        history: copilot.messages.slice(-6).map(({ role, content }) => ({
          role,
          content,
        })),
      });
      // Return the full response object, not just the answer
      return response;
    } catch (error) {
      return rejectWithValue(error.message);
    }
  },
);

const copilotSlice = createSlice({
  name: 'copilot',
  initialState: { messages: [GREETING], sending: false },
  reducers: {
    clearChat(state) {
      state.messages = [GREETING];
    },
    pushSystemMessage(state, action) {
      state.messages.push({ role: 'assistant', content: action.payload });
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(askCopilot.pending, (state, action) => {
        state.sending = true;
        state.messages.push({ role: 'user', content: action.meta.arg });
      })
      .addCase(askCopilot.fulfilled, (state, action) => {
        state.sending = false;
        state.messages.push({ role: 'assistant', content: action.payload.answer });
      })
      .addCase(askCopilot.rejected, (state, action) => {
        state.sending = false;
        state.messages.push({
          role: 'assistant',
          content: `I could not answer that: ${action.payload}`,
        });
      });
  },
});

export const { clearChat, pushSystemMessage } = copilotSlice.actions;
export default copilotSlice.reducer;
