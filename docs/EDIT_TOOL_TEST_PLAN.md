# Edit Complaint Tool - Manual E2E Test Plan

## Overview
This document describes the manual end-to-end test for the Edit Complaint Tool feature.

## Test Scenario: Apollo Pharmacy Amoxicillin Complaint

### Prerequisites
1. Backend server running (FastAPI)
2. Frontend server running (Vite dev server)
3. PostgreSQL database initialized
4. Copilot API configured (Groq)

### Steps

#### Step 1: Initial Complaint Intake
1. Open http://localhost:5173 (or Vite dev URL)
2. Navigate to "Intake Assistant" tab
3. Paste the following complaint text into the intake form:
```
Apollo Pharmacy reported discolored capsules in amoxicillin capsules 500 mg. 
The stock was received yesterday with significant discoloration observed. 
Quality team is investigating.
```

#### Step 2: Extract & Assess with AI
1. Click "Extract & Assess with AI" button
2. Wait for the agent to complete extraction and assessment
3. Verify the following fields are populated:
   - **customer_name**: Should show "Apollo Pharmacy"
   - **product_name**: Should show "amoxicillin capsules" or similar
   - **product_strength**: Should show "500 mg"
   - **complaint_type**: Should show "Contamination - Discoloration" or similar
   - **initial_severity**: Should be populated (High/Critical)
   - **priority**: Should be populated
4. Note which fields are EMPTY (expected to be empty initially):
   - batch_number
   - manufacturing_date
   - expiry_date
   - quantity_affected
   - quantity_uom

#### Step 3: Navigate to Complaint Register
1. Click "Complaint Register" tab
2. The form from Step 2 should be displayed on the left side
3. Right panel shows the Copilot chat

#### Step 4: Use Copilot to Correct Batch Number and Quantity
1. In the Copilot chat box (right panel), type:
```
Sorry, the batch number is BMX24602 and the affected quantity is 48 capsules.
```
2. Press Enter or click Send
3. Wait for Copilot response

#### Step 5: CRITICAL VERIFICATION - Auto-Update WITHOUT Manual Entry
1. **Batch Number Field**: Should automatically update to "BMX24602"
   - No manual typing required
   - Field should change visibly on left form panel
2. **Quantity Affected Field**: Should automatically update to "48"
   - No manual typing required
   - Field should change visibly on left form panel
3. **Quantity Unit Field**: Should automatically update to "capsules"
   - No manual typing required
   - Field should change visibly on left form panel
4. **Toast Notification**: Should appear saying "Updated: batch_number, quantity_affected, quantity_uom"

#### Step 6: Verify Field Preservation
1. Check that unrelated fields are UNCHANGED:
   - customer_name: Still "Apollo Pharmacy" ✓
   - product_name: Still shows amoxicillin ✓
   - product_strength: Still shows 500 mg ✓
   - complaint_type: Still shows contamination type ✓
   - initial_severity: Still shows high/critical ✓
   - priority: Still shows urgent ✓

#### Step 7: Verify Form Completeness
1. Visually inspect the form
2. All previously empty critical fields should now be filled:
   - batch_number: "BMX24602" ✓
   - quantity_affected: "48" ✓
   - quantity_uom: "capsules" ✓
3. Risk assessment may show "needs recomputation" or recompute automatically

#### Step 8: Verify Audit Trail / History
1. Check if there's an audit trail or edit history (if implemented)
2. Should show that batch_number, quantity_affected, and quantity_uom were updated via Copilot

#### Step 9: Save Complaint
1. Click "Save Complaint" button (if available)
2. Wait for confirmation
3. Note the complaint number generated

#### Step 10: Persistence Verification
1. Reload the page (Ctrl+R)
2. If the complaint list is visible, click on the saved complaint
3. Verify that all edits persist:
   - batch_number: Still "BMX24602"
   - quantity_affected: Still "48"
   - quantity_uom: Still "capsules"
   - All other fields unchanged

### Expected Outcomes

✅ **PASS Criteria:**
1. Batch number automatically updated without manual typing
2. Quantity fields automatically updated without manual typing
3. Unit of measure automatically filled
4. Related fields NOT modified (preservation test)
5. Toast notification appears confirming updates
6. Form marked as "touched" for edited fields
7. Changes persist after save/reload
8. No errors in browser console
9. No errors in backend logs
10. All 28 copilot_edit tests pass

❌ **FAIL Criteria:**
1. Form fields not updated after copilot response
2. Wrong values in fields (e.g., batch as quantity)
3. Unrelated fields modified unexpectedly
4. Changes lost after reload
5. Errors in console or logs
6. Toast notification doesn't appear

## Troubleshooting

### Copilot doesn't provide edits
- Check that the response includes `{"answer": "...", "edits": {...}}` format
- Backend may not have parsed JSON correctly
- Check backend logs for validation errors

### Fields not updating
- Check Redux DevTools to see if applyEdit action was dispatched
- Check browser console for JavaScript errors
- Verify complaintSlice.applyEdit reducer is being called

### Wrong values populated
- Check test results from test_copilot_edit.py (should all pass)
- Backend validation may not be normalizing correctly
- Check app/services/copilot_edit.py logic

### Edits not persisting
- Verify complaint was actually saved to database
- Check database for the complaint record
- Verify form submission endpoint isn't rolling back edits

## Regression Tests

Before considering the feature complete, run:

### Backend Tests
```bash
cd backend
python -m pytest tests/test_copilot_edit.py -v  # Should pass all 28
python -m pytest tests/ -v  # Should pass all tests (79 total)
```

### Frontend Build
```bash
cd frontend
npm run build  # Should complete with no errors
```

### Manual Tests
1. Normal Q&A still works (no edits returned)
2. Invalid edits are rejected silently
3. Unknown fields are ignored
4. Risk assessment workflow still works
5. Extraction pipeline still works (intake assessment)
6. Existing complaint records can still be edited
