const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
const STORAGE_KEY = "nurtureher-session";

function getStoredSession() {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function persistSession(session: { access_token: string; refresh_token: string }) {
  if (typeof window !== "undefined") {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
  }
}

export function clearStoredSession() {
  if (typeof window !== "undefined") {
    window.localStorage.removeItem(STORAGE_KEY);
  }
}

export function getStoredAccessToken() {
  return getStoredSession()?.access_token || null;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const session = getStoredSession();
  const headers = new Headers(init.headers || {});
  headers.set("Content-Type", "application/json");
  if (session?.access_token) {
    headers.set("Authorization", `Bearer ${session.access_token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed: ${response.status}`);
  }

  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return response.json() as Promise<T>;
  }
  return response.text() as unknown as T;
}

export async function loginUser(email: string, password: string) {
  const data = await request<{ access_token: string; refresh_token: string }>('/api/v1/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  });
  persistSession(data);
  return data;
}

export async function registerUser(input: { email: string; name: string; password: string; phone?: string | null }) {
  const data = await request<any>('/api/v1/auth/register', {
    method: 'POST',
    body: JSON.stringify({
      email: input.email,
      name: input.name,
      password: input.password,
      phone: input.phone || null,
      role: 'mother',
      preferred_language: 'en',
    }),
  });
  return data;
}

export async function logoutUser() {
  const session = getStoredSession();
  if (!session?.refresh_token) {
    clearStoredSession();
    return;
  }
  try {
    await request<{ message: string }>('/api/v1/auth/logout', {
      method: 'POST',
      body: JSON.stringify({ refresh_token: session.refresh_token }),
    });
  } finally {
    clearStoredSession();
  }
}

export async function getCurrentUser() {
  return request<any>('/api/v1/auth/me');
}

export async function getHealthOverview() {
  return request<any>("/api/v1/wellness/dashboard");
}

export async function getPCOSHistory() {
  return request<any>("/api/v1/pcos/history");
}

export async function getPPDHistory() {
  return request<any>("/api/v1/ppd/history");
}

export async function getCaregiverContent() {
  return request<any>("/api/v1/caregiver/videos");
}

export async function getASHAStats() {
  return request<any>("/api/v1/asha/statistics");
}
