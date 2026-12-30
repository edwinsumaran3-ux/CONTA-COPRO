const API_BASE = '/api/v1';
const TENANT_DEFAULT = '11111111-1111-1111-1111-111111111111';

function parseJwt(token: string): Record<string, unknown> | null {
  try {
    const parts = token.split('.');
    if (parts.length !== 3) return null;
    return JSON.parse(atob(parts[1].replace(/-/g, '+').replace(/_/g, '/')));
  } catch {
    return null;
  }
}

function isTokenAlive(token: string | null | undefined): boolean {
  if (!token) return false;
  const payload = parseJwt(token);
  if (!payload) return false;
  return ((payload.exp as number) || 0) * 1000 > Date.now() + 30_000;
}

let refreshInFlight: Promise<string> | null = null;

async function refreshAccessToken(): Promise<string> {
  const refreshToken = localStorage.getItem('refresh_token');
  if (!refreshToken) return '';

  try {
    const response = await fetch(`${API_BASE}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    if (!response.ok) throw new Error('Refresh rejected');

    const data = await response.json() as { access_token?: string; refresh_token?: string };
    if (!data.access_token || !data.refresh_token) throw new Error('Invalid refresh response');
    localStorage.setItem('access_token', data.access_token);
    localStorage.setItem('refresh_token', data.refresh_token);
    return data.access_token;
  } catch {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    return '';
  }
}

export async function getAuthToken(
  candidate?: string | null,
): Promise<string> {
  if (isTokenAlive(candidate)) return candidate as string;

  const stored = localStorage.getItem('access_token');
  if (isTokenAlive(stored)) return stored as string;

  if (!refreshInFlight) refreshInFlight = refreshAccessToken();
  try {
    const refreshed = await refreshInFlight;
    return isTokenAlive(refreshed) ? refreshed : '';
  } finally {
    refreshInFlight = null;
  }
}

export function authHeaders(token: string, tenantId: string = TENANT_DEFAULT) {
  return {
    Authorization: `Bearer ${token}`,
    'X-Tenant-Id': tenantId,
    'Content-Type': 'application/json',
  };
}

export { TENANT_DEFAULT, API_BASE };
