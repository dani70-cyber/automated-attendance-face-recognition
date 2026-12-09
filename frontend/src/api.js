// Small fetch wrapper for the Flask API (same origin via the Vite /api proxy).
// The CSRF token comes from /auth/me or login and is kept in memory only.
let csrfToken = "";
let onUnauthorized = null;

export const setCsrfToken = (t) => { csrfToken = t || ""; };
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn; };

export class ApiError extends Error {
  constructor(status, message, data = null) {
    super(message);
    this.status = status;
    this.data = data;   // parsed JSON body, e.g. {result: "duplicate"} on attendance 409
  }
}

export async function api(path, { method = "GET", body } = {}) {
  const headers = {};
  // FormData (camera frames): the browser sets the multipart Content-Type and boundary itself.
  const isForm = typeof FormData !== "undefined" && body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  if (method !== "GET") headers["X-CSRF-Token"] = csrfToken;   // required by the backend on every state-changing call

  let res;
  try {
    res = await fetch(`/api${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
      credentials: "same-origin",
    });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Is the backend running?");
  }

  let data = null;
  try { data = await res.json(); } catch { /* empty or non-JSON body */ }

  if (!res.ok) {
    if (res.status === 401 && path !== "/auth/login" && onUnauthorized) onUnauthorized();   // session expired
    throw new ApiError(res.status, (data && data.error) || `Request failed (${res.status})`, data);
  }
  return data;
}
