import { useDispatch, useSelector } from 'react-redux';
import Field from './Field';
import { resetForm, saveComplaint, setStatus } from '../store/complaintSlice';
import { clearIntake } from '../store/intakeSlice';
import { clearChat } from '../store/copilotSlice';
import { MANDATORY } from '../constants';

export default function ComplaintForm() {
  const dispatch = useDispatch();
  const { form, status, saving, complaintNumber, vocabularies } = useSelector(
    (s) => s.complaint,
  );

  const missing = MANDATORY.filter((f) => !form[f.name]);
  const canSave = missing.length === 0;

  const handleReset = () => {
    dispatch(resetForm());
    dispatch(clearIntake());
    dispatch(clearChat());
  };

  return (
    <section className="card form-card">
      <div className="card-head">
        <div>
          <h1>Log Customer Complaint</h1>
          <p className="card-sub">API &amp; FDF Quality Assurance Module</p>
        </div>
        <div className="head-right">
          {complaintNumber && (
            <span className="record-id">{complaintNumber}</span>
          )}
          <select
            className="status-chip"
            value={status}
            onChange={(e) => dispatch(setStatus(e.target.value))}
            title="Complaint status"
          >
            {(vocabularies.status || [status]).map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="card-body">
        <FormSection index="1" title="Origin & Customer Details">
          <Field
            name="complaint_source"
            label="Complaint Source"
            options={vocabularies.complaint_source}
          />
          <Field name="customer_name" label="Customer Name" />
        </FormSection>

        <FormSection index="2" title="Product & Batch Identification">
          <Field name="product_name" label="Product Name" />
          <Field name="product_strength" label="Product Strength / Grade" />
          <Field name="batch_number" label="Batch / Lot Number" />
          <Field
            name="product_category"
            label="Product Category"
            options={vocabularies.product_category}
          />
          <Field name="manufacturing_date" label="Manufacturing Date" type="date" />
          <Field name="expiry_date" label="Expiry Date" type="date" />
          <Field
            name="quantity_affected"
            label="Quantity Affected"
            type="number"
            suffix={form.quantity_uom || 'kg'}
          />
          <Field name="quantity_uom" label="Unit of Measure" />
        </FormSection>

        <FormSection index="3" title="Complaint Details">
          <Field
            name="complaint_type"
            label="Complaint Type"
            options={vocabularies.complaint_type}
          />
          <Field name="complaint_date" label="Complaint Date" type="date" />
          <Field
            name="description"
            label="Detailed Complaint Description"
            rows={5}
            span
          />
        </FormSection>

        <FormSection index="4" title="Initial Assessment & Priority">
          <Field
            name="initial_severity"
            label="Initial Severity"
            options={vocabularies.initial_severity}
          />
          <Field name="priority" label="Priority" options={vocabularies.priority} />
        </FormSection>
      </div>

      <div className="card-foot">
        <button type="button" className="btn btn-ghost" onClick={handleReset}>
          Reset Form
        </button>

        <div className="foot-right">
          {!canSave && (
            <span className="foot-hint">
              {missing.length} mandatory field{missing.length > 1 ? 's' : ''} remaining:{' '}
              {missing.map((f) => f.label).join(', ')}
            </span>
          )}
          <button
            type="button"
            className="btn btn-primary"
            disabled={!canSave || saving}
            onClick={() => dispatch(saveComplaint())}
          >
            {saving ? 'Saving…' : complaintNumber ? 'Update Complaint' : 'Save Complaint'}
          </button>
        </div>
      </div>
    </section>
  );
}

function FormSection({ index, title, children }) {
  return (
    <fieldset className="form-section">
      <legend>
        <span className="section-index">{index}</span>
        <span>{title}</span>
      </legend>
      <div className="field-grid">{children}</div>
    </fieldset>
  );
}
