const API_BASE = '/api';

export function getToken() {
  return localStorage.getItem('sportsphere_token');
}

export function setToken(token) {
  if (token) localStorage.setItem('sportsphere_token', token);
  else localStorage.removeItem('sportsphere_token');
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = { ...(options.headers || {}) };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  // Don't set Content-Type for FormData (CSV upload)
  if (options.body && !(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });

  // Read the response body once so we never hit "body stream already read"
  const rawText = await res.text();
  let data = null;

  if (rawText) {
    try {
      data = JSON.parse(rawText);
    } catch {
      data = rawText;
    }
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;

    if (data && typeof data === 'object') {
      if (Array.isArray(data.detail)) {
        message = data.detail
          .map((e) => `${e.loc ? e.loc.slice(1).join('.') + ': ' : ''}${e.msg}`)
          .join(' | ');
      } else {
        message = data.detail || data.message || JSON.stringify(data);
      }
    } else if (typeof data === 'string' && data.trim()) {
      message = data;
    }

    throw new Error(message);
  }

  return data;
}

export const api = {
  // Auth
  register: (payload) => request('/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  login: (payload) => request('/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  me: () => request('/auth/me'),

  // Tournaments
  listTournaments: () => request('/tournaments'),
  createTournament: (payload) => request('/tournaments', { method: 'POST', body: JSON.stringify(payload) }),
  getTournament: (id) => request(`/tournaments/${id}`),
  deleteTournament: (id) => request(`/tournaments/${id}`, { method: 'DELETE' }),
  getTournamentMatches: (id) => request(`/tournaments/${id}/matches`),
  generateFixtures: (id) => request(`/tournaments/${id}/fixtures`, { method: 'POST' }),
  getPointsTable: (id) => request(`/tournaments/${id}/points-table`),

  // Teams
  listTeams: (tournamentId) => request(`/teams${tournamentId ? `?tournament_id=${encodeURIComponent(tournamentId)}` : ''}`),
  createTeam: (payload) => request('/teams', { method: 'POST', body: JSON.stringify(payload) }),
  approveTeam: (id) => request(`/teams/${id}/approve`, { method: 'POST' }),

  // Matches
  getMatch: (id) => request(`/matches/${id}`),
  updateMatch: (id, payload) => request(`/matches/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),

  // Analytics
  getTeamWinRates: (tournamentId) => request(`/analytics/team-win-rates?tournament_id=${encodeURIComponent(tournamentId)}`),
  getTrends: (tournamentId) => request(`/analytics/trends?tournament_id=${encodeURIComponent(tournamentId)}`),

  // ML
  predictMatch: (payload) => request('/ml/predict-match', { method: 'POST', body: JSON.stringify(payload) }),
  getPlayerTiers: () => request('/ml/player-tiers'),

  // AI & Reports
  chat: (payload) => request('/ai/chat', { method: 'POST', body: JSON.stringify(payload) }),
  matchReport: (payload) => request('/ai/match-report', { method: 'POST', body: JSON.stringify(payload) }),
  briefing: (payload) => request('/ai/briefing', { method: 'POST', body: JSON.stringify(payload) }),
  listReports: () => request('/reports'),
  getReport: (id) => request(`/reports/${id}`),
  downloadReportUrl: (id) => `${API_BASE}/reports/${id}/download`,

  // Data & Warehouse
  uploadCsv: (sport, file) => {
    const formData = new FormData();
    formData.append('file', file);
    return request(`/data/upload-csv?sport=${encodeURIComponent(sport)}`, {
      method: 'POST',
      body: formData,
    });
  },
  getWarehouseSummary: () => request('/data/warehouse/summary'),
  getWarehouseWinRates: () => request('/data/warehouse/win-rates'),
  getHeadToHead: (params) => request(`/data/warehouse/head-to-head?${new URLSearchParams(params).toString()}`),
};