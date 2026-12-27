// DOVIA frontend API client: timeout, error mapping, JSON handling.
export class ApiError extends Error {
  constructor(message, { code = 'error', status = 0 } = {}) {
    super(message);
    this.code = code;
    this.status = status;
  }
}

async function request(method, path, body, { timeout = 15000 } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  try {
    const res = await fetch(path, {
      method,
      headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
    let data = null;
    const text = await res.text();
    if (text) {
      try { data = JSON.parse(text); } catch { data = { raw: text }; }
    }
    if (!res.ok) {
      const rawDetail = data && (data.detail || (data.error && data.error.message));
      let detail = `HTTP ${res.status}`;
      let code = (data && data.error && data.error.code) || `http_${res.status}`;
      if (typeof rawDetail === 'string') detail = rawDetail;
      else if (rawDetail && typeof rawDetail === 'object' && !Array.isArray(rawDetail)) {
        detail = rawDetail.message || rawDetail.code || JSON.stringify(rawDetail);
        if (rawDetail.code) code = rawDetail.code;
      } else if (Array.isArray(rawDetail)) {
        detail = rawDetail.map((x) => (x && (x.msg || x.message)) || JSON.stringify(x)).join('; ');
        code = 'validation_error';
      } else if (rawDetail != null) detail = String(rawDetail);
      throw new ApiError(detail, { code, status: res.status });
    }
    return data;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err.name === 'AbortError') throw new ApiError('Request timeout', { code: 'timeout' });
    throw new ApiError(err.message || 'Network error', { code: 'network_error' });
  } finally {
    clearTimeout(timer);
  }
}

export const api = {
  get: (path, opts) => request('GET', path, undefined, opts),
  post: (path, body = {}, opts) => request('POST', path, body, opts),
  patch: (path, body = {}, opts) => request('PATCH', path, body, opts),
  del: (path, opts) => request('DELETE', path, undefined, opts),
};
