import { configureStore } from '@reduxjs/toolkit';
import complaintReducer from './complaintSlice';
import copilotReducer from './copilotSlice';
import intakeReducer from './intakeSlice';
import uiReducer from './uiSlice';

export const store = configureStore({
  reducer: {
    complaint: complaintReducer,
    intake: intakeReducer,
    copilot: copilotReducer,
    ui: uiReducer,
  },
});
