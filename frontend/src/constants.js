/**
 * Mirrors MANDATORY_FIELDS in backend/app/domain.py.
 *
 * Duplicated on purpose: the client needs to disable the Save button without a
 * round-trip, but the backend still enforces the same rule. The frontend copy
 * is a convenience, not the authority.
 */
export const MANDATORY = [
  { name: 'customer_name', label: 'Customer Name' },
  { name: 'product_name', label: 'Product Name' },
  { name: 'batch_number', label: 'Batch / Lot Number' },
  { name: 'complaint_type', label: 'Complaint Type' },
  { name: 'complaint_date', label: 'Complaint Date' },
  { name: 'description', label: 'Description' },
];

export const RISK_TONE = {
  Critical: 'critical',
  High: 'high',
  Medium: 'medium',
  Low: 'low',
};

export const SEVERITY_TONE = {
  Critical: 'critical',
  Major: 'high',
  Minor: 'low',
};
