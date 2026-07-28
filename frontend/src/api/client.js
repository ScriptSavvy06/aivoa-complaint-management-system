/**
 * Thin API layer. Everything the app knows about the backend lives here.
 */

const BASE = '/api';

async function request(path, options = {}) {
  const response = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    // FastAPI puts the useful message in `detail`; surface it rather than a
    // bare status code, because these are messages a QA user needs to read.
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      detail = typeof body.detail === 'string' ? body.detail : detail;
    } catch {
      /* response had no JSON body */
    }
    throw new Error(detail);
  }
  return response.status === 204 ? null : response.json();
}

export const api = {
  health: () => request('/health'),
  vocabularies: () => request('/vocabularies'),

  listComplaints: (params = {}) => {
    const query = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== '' && v != null),
    ).toString();
    return request(`/complaints${query ? `?${query}` : ''}`);
  },
  getComplaint: (id) => request(`/complaints/${id}`),
  createComplaint: (payload) =>
    request('/complaints', { method: 'POST', body: JSON.stringify(payload) }),
  updateComplaint: (id, payload) =>
    request(`/complaints/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  attachAssessment: (id, assessment) =>
    request(`/complaints/${id}/assessment`, {
      method: 'POST',
      body: JSON.stringify(assessment),
    }),
  auditTrail: (id) => request(`/complaints/${id}/audit`),
  stats: () => request('/complaints/stats'),
  checkDuplicates: (draft) =>
    request('/complaints/check-duplicates', {
      method: 'POST',
      body: JSON.stringify(draft),
    }),

  askCopilot: (payload) =>
    request('/copilot', { method: 'POST', body: JSON.stringify(payload) }),

  uploadDocument: async (file) => {
    const form = new FormData();
    form.append('file', file);
    const response = await fetch(`${BASE}/intake/document`, {
      method: 'POST',
      body: form,
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.detail || `Upload failed (${response.status})`);
    }
    return response.json();
  },
};

/**
 * Run the intake agent and consume its Server-Sent Event stream.
 *
 * EventSource cannot issue a POST, and the analysis needs a JSON body, so this
 * reads the stream off `fetch` directly. The buffer handling matters: a chunk
 * boundary can land in the middle of an event, so we only consume up to the
 * last complete "\n\n" delimiter and keep the remainder for the next read.
 */
export async function streamAnalysis(payload, onEvent, signal) {
  const response = await fetch(`${BASE}/intake/analyze`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal,
  });

  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Analysis failed (${response.status})`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split('\n\n');
    buffer = parts.pop() ?? '';

    for (const part of parts) {
      const line = part.split('\n').find((l) => l.startsWith('data: '));
      if (!line) continue;
      try {
        onEvent(JSON.parse(line.slice(6)));
      } catch {
        /* ignore keep-alive or malformed frames rather than killing the run */
      }
    }
  }
}
