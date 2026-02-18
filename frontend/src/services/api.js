/**
 * API Service — connects frontend to FastAPI backend.
 * Replace BASE_URL with your deployed backend URL.
 */

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

class ApiError extends Error {
  constructor(status, message, data) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

// ── Core fetch wrapper ──────────────────────────────
async function request(endpoint, options = {}) {
  const token = localStorage.getItem('access_token');
  
  const config = {
    headers: {
      'Content-Type': 'application/json',
      ...(token && { Authorization: `Bearer ${token}` }),
      ...options.headers,
    },
    ...options,
  };

  const response = await fetch(`${BASE_URL}${endpoint}`, config);
  
  if (response.status === 204) return null;
  
  const data = await response.json().catch(() => null);
  
  if (!response.ok) {
    // Auto-logout on 401
    if (response.status === 401) {
      localStorage.removeItem('access_token');
      window.location.href = '/';
    }
    throw new ApiError(response.status, data?.detail || 'Ошибка сервера', data);
  }
  
  return data;
}

// ── Auth ─────────────────────────────────────────────
export const auth = {
  async register(email, password, fullName) {
    const data = await request('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password, full_name: fullName }),
    });
    localStorage.setItem('access_token', data.access_token);
    return data;
  },

  async login(email, password) {
    const data = await request('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    localStorage.setItem('access_token', data.access_token);
    return data;
  },

  async me() {
    return request('/auth/me');
  },

  logout() {
    localStorage.removeItem('access_token');
    window.location.href = '/';
  },

  isAuthenticated() {
    return !!localStorage.getItem('access_token');
  },
};

// ── Businesses ───────────────────────────────────────
export const businesses = {
  async list() {
    return request('/businesses/');
  },

  async create(data) {
    return request('/businesses/', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async update(id, data) {
    return request(`/businesses/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  },

  async delete(id) {
    return request(`/businesses/${id}`, { method: 'DELETE' });
  },
};

// ── Reviews ──────────────────────────────────────────
export const reviews = {
  async list(params = {}) {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== null && v !== undefined && v !== '') query.set(k, v);
    });
    const qs = query.toString();
    return request(`/reviews/${qs ? '?' + qs : ''}`);
  },

  async get(id) {
    return request(`/reviews/${id}`);
  },

  async create(data) {
    return request('/reviews/', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async delete(id) {
    return request(`/reviews/${id}`, { method: 'DELETE' });
  },
};

// ── AI Responses ─────────────────────────────────────
export const responses = {
  async generate(reviewId, tone = 'friendly', aiProvider = 'auto') {
    return request('/responses/generate', {
      method: 'POST',
      body: JSON.stringify({
        review_id: reviewId,
        tone,
        ai_provider: aiProvider,
      }),
    });
  },

  async create(data) {
    return request('/responses/', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async update(id, text) {
    return request(`/responses/${id}`, {
      method: 'PUT',
      body: JSON.stringify({ text }),
    });
  },

  async delete(id) {
    return request(`/responses/${id}`, { method: 'DELETE' });
  },
};

// ── Google Integration ───────────────────────────────
export const integrations = {
  async googleConnect() {
    return request('/integrations/google/connect');
  },

  async googleLocations() {
    return request('/integrations/google/locations');
  },

  async googleSync(businessId) {
    return request(`/integrations/google/sync?business_id=${businessId}`, {
      method: 'POST',
    });
  },

  async googleSyncStatus(businessId) {
    return request(`/integrations/google/sync-status?business_id=${businessId}`);
  },

  async googleDisconnect() {
    return request('/integrations/google/disconnect', { method: 'DELETE' });
  },
};

// ── Analytics ────────────────────────────────────────
export const analytics = {
  async summary(businessId) {
    const qs = businessId ? `?business_id=${businessId}` : '';
    return request(`/analytics/summary${qs}`);
  },

  async trends(businessId, days = 30) {
    const params = new URLSearchParams({ days });
    if (businessId) params.set('business_id', businessId);
    return request(`/analytics/trends?${params}`);
  },
};

// ── Health check ─────────────────────────────────────
export async function healthCheck() {
  try {
    const data = await fetch(`${BASE_URL}/health`).then(r => r.json());
    return data.status === 'healthy';
  } catch {
    return false;
  }
}

export default { auth, businesses, reviews, responses, integrations, analytics, healthCheck };
