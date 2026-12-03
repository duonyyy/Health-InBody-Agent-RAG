/** Core API auth; shared transport and session state live in client.ts. */
import { getApiBaseUrl, ApiError, saveTokens } from './client';

export async function authenticateAccount(username: string, password: string, register = false): Promise<void> {
  const res = await fetch(`${getApiBaseUrl()}/auth/${register ? 'register' : 'login'}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new ApiError(typeof data.detail === 'string' ? data.detail : `Đăng nhập thất bại (${res.status}).`, res.status);
  }
  const data = await res.json();
  if (data.token_type !== 'bearer' || typeof data.access_token !== 'string') {
    throw new ApiError('Máy chủ trả phiên đăng nhập không hợp lệ.', 502);
  }
  saveTokens(data.access_token, typeof data.refresh_token === 'string' ? data.refresh_token : null);
}
