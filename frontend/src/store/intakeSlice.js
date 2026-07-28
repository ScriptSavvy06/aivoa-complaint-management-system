import { createAsyncThunk, createSlice } from '@reduxjs/toolkit';
import { api, streamAnalysis } from '../api/client';
import { applyExtraction } from './complaintSlice';
import { pushToast } from './uiSlice';

/** Read an uploaded file into text without starting the analysis yet. */
export const uploadDocument = createAsyncThunk(
  'intake/upload',
  async (file, { dispatch, rejectWithValue }) => {
    try {
      const result = await api.uploadDocument(file);
      dispatch(
        pushToast({
          kind: 'success',
          message: `Read ${result.document_name} (${result.characters.toLocaleString()} characters).`,
        }),
      );
      return result;
    } catch (error) {
      dispatch(pushToast({ kind: 'error', message: error.message }));
      return rejectWithValue(error.message);
    }
  },
);

/**
 * Run the LangGraph pipeline, dispatching each streamed event into the store.
 *
 * The form is populated the moment the `result` event lands rather than after
 * the whole request settles, which is what makes the fields appear to fill
 * themselves in while the assessment panels are still rendering.
 */
export const runAnalysis = createAsyncThunk(
  'intake/analyze',
  async (_, { getState, dispatch, rejectWithValue }) => {
    const { intake, complaint } = getState();
    if (!intake.sourceText || intake.sourceText.trim().length < 20) {
      const message = 'Upload a document or paste at least 20 characters of complaint text.';
      dispatch(pushToast({ kind: 'error', message }));
      return rejectWithValue(message);
    }

    // Send whatever the reviewer already typed so the agent fills only blanks.
    const prefilled = Object.fromEntries(
      Object.entries(complaint.form).filter(
        ([field, value]) => value !== '' && complaint.touched[field],
      ),
    );

    let payload = null;
    try {
      await streamAnalysis(
        {
          text: intake.sourceText,
          document_name: intake.documentName,
          prefilled,
          existing_complaint_id: complaint.complaintId,
        },
        (event) => {
          if (event.type === 'result') {
            payload = event.data;
            dispatch(
              applyExtraction({
                form: event.data.form,
                confidence: event.data.confidence,
              }),
            );
          }
          dispatch(intakeSlice.actions.streamEvent(event));
        },
      );
    } catch (error) {
      dispatch(pushToast({ kind: 'error', message: error.message }));
      return rejectWithValue(error.message);
    }

    if (payload?.errors?.length) {
      dispatch(pushToast({ kind: 'error', message: payload.errors[0] }));
    } else if (payload) {
      const risk = payload.assessment?.risk?.risk_level;
      dispatch(
        pushToast({
          kind: 'success',
          message: risk
            ? `Analysis complete — risk assessed as ${risk}.`
            : 'Analysis complete.',
        }),
      );
    }
    return payload;
  },
);

const initialState = {
  mode: 'upload',
  documentName: null,
  sourceText: '',
  characters: 0,
  uploading: false,
  running: false,
  progress: 0,
  message: '',
  pipeline: [],
  completedNodes: [],
  log: [],
  assessment: null,
  confidence: {},
  evidence: {},
  warnings: [],
  errors: [],
};

const intakeSlice = createSlice({
  name: 'intake',
  initialState,
  reducers: {
    setMode(state, action) {
      state.mode = action.payload;
    },
    setSourceText(state, action) {
      state.sourceText = action.payload;
      state.characters = action.payload.length;
      if (!action.payload) state.documentName = null;
    },
    clearIntake() {
      return { ...initialState };
    },
    streamEvent(state, action) {
      const event = action.payload;
      switch (event.type) {
        case 'pipeline':
          state.pipeline = event.stages;
          break;
        case 'progress':
          state.progress = event.progress ?? state.progress;
          state.message = event.message ?? state.message;
          if (event.message) {
            state.log.push({ node: event.node, message: event.message });
          }
          if (event.node && !state.completedNodes.includes(event.node)) {
            state.completedNodes.push(event.node);
          }
          break;
        case 'result':
          state.assessment = event.data.assessment;
          state.confidence = event.data.confidence || {};
          state.evidence = event.data.evidence || {};
          state.warnings = event.data.warnings || [];
          state.errors = event.data.errors || [];
          state.progress = 100;
          break;
        case 'error':
          state.errors.push(event.message);
          state.message = event.message;
          break;
        default:
          break;
      }
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(uploadDocument.pending, (state) => {
        state.uploading = true;
      })
      .addCase(uploadDocument.fulfilled, (state, action) => {
        state.uploading = false;
        state.documentName = action.payload.document_name;
        state.sourceText = action.payload.text;
        state.characters = action.payload.characters;
      })
      .addCase(uploadDocument.rejected, (state) => {
        state.uploading = false;
      })
      .addCase(runAnalysis.pending, (state) => {
        state.running = true;
        state.progress = 0;
        state.message = 'Starting…';
        state.log = [];
        state.completedNodes = [];
        state.assessment = null;
        state.warnings = [];
        state.errors = [];
      })
      .addCase(runAnalysis.fulfilled, (state) => {
        state.running = false;
        state.progress = 100;
      })
      .addCase(runAnalysis.rejected, (state, action) => {
        state.running = false;
        state.message = action.payload || 'Analysis failed';
      });
  },
});

export const { setMode, setSourceText, clearIntake } = intakeSlice.actions;
export default intakeSlice.reducer;
