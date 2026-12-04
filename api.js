/*
 * Shared API client.
 *
 * Every view uses this helper so the base URL, API key, JSON/multipart
 * encoding and error reporting live in one place.
 */
window.API = (() => {
  const BASE_URL = window.API_BASE_URL || "http://localhost:8000";
  const API_KEY = window.API_KEY || "demo-key-change-in-production";

  function extractMessage(payload, fallback) {
    if (!payload) return fallback;
    if (typeof payload === "string") return payload;
    if (typeof payload.detail === "string") return payload.detail;
    if (payload.detail && typeof payload.detail === "object") {
      return payload.detail.message || JSON.stringify(payload.detail);
    }
    if (typeof payload.message === "string") return payload.message;
    return fallback;
  }

  async function request(path, options = {}) {
    const headers = { ...(options.headers || {}) };
    if (options.auth !== false) headers["X-API-Key"] = API_KEY;

    let response;
    try {
      response = await fetch(`${BASE_URL}${path}`, { ...options, headers });
    } catch (error) {
      const message = `Falha de comunicação com o backend: ${error.message}`;
      if (window.showToast) window.showToast(message);
      throw new Error(message);
    }

    const contentType = response.headers.get("content-type") || "";
    let payload = null;
    if (contentType.includes("application/json")) {
      payload = await response.json().catch(() => null);
    } else {
      payload = await response.text().catch(() => "");
    }

    if (!response.ok) {
      const message = extractMessage(payload, `Erro HTTP ${response.status}`);
      if (window.showToast) window.showToast(message);
      const error = new Error(message);
      error.status = response.status;
      error.payload = payload;
      throw error;
    }
    return payload;
  }

  return {
    BASE_URL,
    request,
    get: (path) => request(path),
    postJSON: (path, body) =>
      request(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }),
    putJSON: (path, body) =>
      request(path, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }),
    postForm: (path, formData) =>
      request(path, { method: "POST", body: formData }),
  };
})();
