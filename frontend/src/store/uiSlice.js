import { createSlice, nanoid } from '@reduxjs/toolkit';

const uiSlice = createSlice({
  name: 'ui',
  initialState: { toasts: [], activePanel: 'intake' },
  reducers: {
    pushToast: {
      reducer(state, action) {
        state.toasts.push(action.payload);
      },
      prepare({ kind = 'info', message }) {
        return { payload: { id: nanoid(), kind, message } };
      },
    },
    dismissToast(state, action) {
      state.toasts = state.toasts.filter((t) => t.id !== action.payload);
    },
    setActivePanel(state, action) {
      state.activePanel = action.payload;
    },
  },
});

export const { pushToast, dismissToast, setActivePanel } = uiSlice.actions;
export default uiSlice.reducer;
