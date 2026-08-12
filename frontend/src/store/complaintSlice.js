import { createAsyncThunk, createSlice } from '@reduxjs/toolkit';
import { api } from '../api/client';
import { pushToast } from './uiSlice';

export const EMPTY_FORM = {
  complaint_source: '',
  customer_name: '',
  product_name: '',
  product_category: '',
  product_strength: '',
  batch_number: '',
  manufacturing_date: '',
  expiry_date: '',
  quantity_affected: '',
  quantity_uom: 'kg',
  complaint_type: '',
  complaint_date: '',
  description: '',
  initial_severity: '',
  priority: '',
};

/** The API rejects '' for dates and numbers, so blanks become nulls on the wire. */
function serialiseForm(form) {
  const out = {};
  for (const [key, value] of Object.entries(form)) {
    out[key] = value === '' ? null : value;
  }
  if (out.quantity_affected != null) {
    const n = Number(out.quantity_affected);
    out.quantity_affected = Number.isFinite(n) ? n : null;
  }
  return out;
}

export const fetchVocabularies = createAsyncThunk('complaint/vocab', () =>
  api.vocabularies(),
);

export const fetchComplaints = createAsyncThunk('complaint/list', (params) =>
  api.listComplaints(params),
);

export const fetchStats = createAsyncThunk('complaint/stats', () => api.stats());

export const loadComplaint = createAsyncThunk('complaint/load', (id) =>
  api.getComplaint(id),
);

export const saveComplaint = createAsyncThunk(
  'complaint/save',
  async (_, { getState, dispatch, rejectWithValue }) => {
    const { complaint, intake } = getState();
    try {
      const payload = {
        ...serialiseForm(complaint.form),
        status: complaint.status,
        source_document_name: intake.documentName,
        source_text: intake.sourceText || null,
        extraction_confidence: Object.keys(intake.confidence).length
          ? intake.confidence
          : null,
        assessment: intake.assessment,
      };

      // An already-saved complaint is patched, not duplicated -- a second
      // "Save" must not create a second regulated record for the same event.
      const saved = complaint.complaintId
        ? await api.updateComplaint(complaint.complaintId, {
            ...serialiseForm(complaint.form),
            status: complaint.status,
          })
        : await api.createComplaint(payload);

      dispatch(
        pushToast({
          kind: 'success',
          message: `${saved.complaint_number} saved.`,
        }),
      );
      dispatch(fetchComplaints());
      dispatch(fetchStats());
      return saved;
    } catch (error) {
      dispatch(pushToast({ kind: 'error', message: error.message }));
      return rejectWithValue(error.message);
    }
  },
);

const initialState = {
  form: { ...EMPTY_FORM },
  status: 'Pending Triage',
  complaintId: null,
  complaintNumber: null,
  // Tracks which fields the agent populated, so the UI can badge them and the
  // reviewer always knows what they are accepting versus what they typed.
  aiFilled: {},
  touched: {},
  saving: false,
  saveError: null,
  vocabularies: {},
  list: [],
  listLoading: false,
  stats: {},
  auditTrail: [],
};

const complaintSlice = createSlice({
  name: 'complaint',
  initialState,
  reducers: {
    setField(state, action) {
      const { field, value } = action.payload;
      state.form[field] = value;
      state.touched[field] = true;
      // Once a human edits a field it is no longer an AI value.
      delete state.aiFilled[field];
    },
    setStatus(state, action) {
      state.status = action.payload;
    },
    resetForm(state) {
      state.form = { ...EMPTY_FORM };
      state.aiFilled = {};
      state.touched = {};
      state.complaintId = null;
      state.complaintNumber = null;
      state.status = 'Pending Triage';
      state.saveError = null;
    },
    /** Merge an agent extraction into the form without clobbering human input. */
    applyExtraction(state, action) {
      const { form, confidence } = action.payload;
      for (const [field, value] of Object.entries(form || {})) {
        if (!(field in state.form)) continue;
        if (value === null || value === undefined || value === '') continue;
        if (state.touched[field]) continue;
        state.form[field] = String(value);
        state.aiFilled[field] = confidence?.[field] ?? null;
      }
    },
    /** Apply Copilot-assisted edits to the form. */
    applyEdit(state, action) {
      const { edits, confidence } = action.payload;
      for (const [field, value] of Object.entries(edits || {})) {
        if (!(field in state.form)) continue;
        if (value === null || value === undefined) continue;
        // Convert to string for form, except for numbers and dates
        if (typeof value === 'number' || value instanceof Date) {
          state.form[field] = value;
        } else {
          state.form[field] = String(value);
        }
        // Mark as touched (reviewed by human via copilot confirmation)
        state.touched[field] = true;
        // Clear AI-filled badge since this is now human-reviewed
        delete state.aiFilled[field];
      }
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchVocabularies.fulfilled, (state, action) => {
        state.vocabularies = action.payload;
      })
      .addCase(fetchComplaints.pending, (state) => {
        state.listLoading = true;
      })
      .addCase(fetchComplaints.fulfilled, (state, action) => {
        state.list = action.payload;
        state.listLoading = false;
      })
      .addCase(fetchComplaints.rejected, (state) => {
        state.listLoading = false;
      })
      .addCase(fetchStats.fulfilled, (state, action) => {
        state.stats = action.payload;
      })
      .addCase(loadComplaint.fulfilled, (state, action) => {
        const c = action.payload;
        for (const key of Object.keys(EMPTY_FORM)) {
          state.form[key] = c[key] == null ? '' : String(c[key]);
        }
        state.complaintId = c.id;
        state.complaintNumber = c.complaint_number;
        state.status = c.status;
        state.aiFilled = {};
        state.touched = {};
      })
      .addCase(saveComplaint.pending, (state) => {
        state.saving = true;
        state.saveError = null;
      })
      .addCase(saveComplaint.fulfilled, (state, action) => {
        state.saving = false;
        state.complaintId = action.payload.id;
        state.complaintNumber = action.payload.complaint_number;
        state.status = action.payload.status;
      })
      .addCase(saveComplaint.rejected, (state, action) => {
        state.saving = false;
        state.saveError = action.payload || 'Save failed';
      });
  },
});

export const { setField, setStatus, resetForm, applyExtraction, applyEdit } =
  complaintSlice.actions;
export default complaintSlice.reducer;
