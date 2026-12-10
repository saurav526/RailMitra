/**
 * RailMitra API client.
 * NOTE: VITE_API_BASE_URL is public and embedded into the client bundle at build time.
 * Never store secrets in VITE_* environment variables.
 */

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

/**
 * @param {string} path
 * @param {RequestInit} [options]
 * @returns {Promise<any>}
 */
async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const msg = data?.error?.message || data?.detail || `Request failed (${res.status})`;
    const err = new Error(msg);
    err.status = res.status;
    throw err;
  }
  return data;
}

export const api = {
  /** @param {{session_id: string, message: string, channel?: string, language_hint?: string}} body */
  sendChat: (body) => request("/chat", { method: "POST", body: JSON.stringify(body) }),

  /** @param {string} lang */
  getSuggestions: (lang = "en") => request(`/chat/suggestions?lang=${encodeURIComponent(lang)}`),

  /** @param {string} sessionId @param {string} language */
  setSessionLanguage: (sessionId, language) =>
    request(`/sessions/${sessionId}/language`, {
      method: "PUT",
      body: JSON.stringify({ language }),
    }),

  /** @param {string} trainNo @param {boolean} [detail=true] */
  getTrainStatus: (trainNo, detail = true) =>
    request(`/trains/${encodeURIComponent(trainNo)}/status?detail=${detail}`),

  /** @param {string} trainNo */
  getTrainLocation: (trainNo) => request(`/trains/${encodeURIComponent(trainNo)}/location`),

  /** @param {string} trainNo */
  getTrainMeta: (trainNo) => request(`/trains/${encodeURIComponent(trainNo)}`),

  /** @param {string} trainNo */
  getTrainRoute: (trainNo) => request(`/trains/${encodeURIComponent(trainNo)}/route`),

  /** @param {string} from @param {string} to @param {string} [date] */
  getTrainsBetween: (from, to, date) => {
    const params = new URLSearchParams({ from, to });
    if (date) params.set("date", date);
    return request(`/trains/between?${params.toString()}`);
  },

  /** @param {number} [limit=3000] */
  listTrains: (limit = 3000) => request(`/trains?limit=${limit}`),

  /** @param {boolean} [junctionsOnly=false] @param {number} [limit=7000] */
  listStations: (junctionsOnly = false, limit = 7000) =>
    request(`/stations?junctions_only=${junctionsOnly}&limit=${limit}`),

  /** @param {string} query */
  searchStations: (query) =>
    request(`/stations/search?q=${encodeURIComponent(query)}&limit=6`),

  /** @param {string} code @param {number} [hours=4] */
  getStationBoard: (code, hours = 4) =>
    request(`/stations/${encodeURIComponent(code)}/board?hours=${hours}`),
};
