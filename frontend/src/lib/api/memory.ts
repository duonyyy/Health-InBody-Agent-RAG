/** Core API memory; shared transport and session state live in client.ts. */
import type { MemoryProposal } from '@/types';
import { INITIAL_MEMORY_FACTS } from '../mockData';
import { isExplicitDemoMode, getApiBaseUrl, fetchWithAuth, ApiError, parseOptionalNumeric } from './client';

// -------------------------------------------------------------
// Memory Facts (SCR-05)
// -------------------------------------------------------------
export async function fetchMemoryFacts(): Promise<MemoryProposal[]> {
  if (isExplicitDemoMode()) return INITIAL_MEMORY_FACTS;

  const baseUrl = getApiBaseUrl();
  try {
    const res = await fetchWithAuth(`${baseUrl}/me/memory/facts`);

    if (res.ok) {
      const data = await res.json();
      const rawItems: unknown[] | null = Array.isArray(data)
        ? data
        : Array.isArray(data?.items)
        ? data.items
        : Array.isArray(data?.facts)
        ? data.facts
        : null;

      if (rawItems === null) {
        throw new ApiError('Máy chủ trả danh sách ký ức không hợp lệ.', 502);
      }

      return rawItems.map((rawFact: unknown, idx: number): MemoryProposal => {
        const f = (rawFact || {}) as Record<string, unknown>;
        const statusStr = typeof f.status === 'string' ? f.status.toLowerCase() : '';
        const status: 'pending' | 'confirmed' | 'rejected' =
          statusStr === 'confirmed' ? 'confirmed' : statusStr === 'rejected' ? 'rejected' : 'pending';
        return {
          id: String(f.id || `fact-${idx}`),
          fact: (f.text as string) || (f.fact as string) || '',
          category: (f.kind as string) || (f.category as string) || 'personalization',
          confidence: parseOptionalNumeric(f.confidence) ?? 0.95,
          status,
          created_at: f.created_at as string | undefined,
        };
      });
    }

    if (res.status === 404) return [];
    if (res.status === 401) {
      throw new ApiError('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.', 401);
    }
    if (res.status === 403) {
      throw new ApiError('Bạn không có quyền truy cập danh sách ký ức này.', 403);
    }
    if (res.status === 409) {
      throw new ApiError('Cần đồng ý cá nhân hóa trước khi truy cập ký ức.', 409);
    }
    if (res.status === 503) {
      throw new ApiError('Dịch vụ lưu trữ tạm thời gián đoạn. Vui lòng thử lại sau.', 503);
    }

    let detail = `Không thể tải ký ức (${res.status})`;
    try {
      const errJson = await res.json();
      if (errJson.detail) detail = errJson.detail;
    } catch {
      // ignore
    }
    throw new ApiError(detail, res.status);
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Lỗi kết nối khi tải danh sách ký ức cá nhân hóa.', 503);
  }
}

export async function updateMemoryFactStatus(
  id: string,
  status: 'confirmed' | 'rejected'
): Promise<void> {
  if (isExplicitDemoMode()) return;

  const baseUrl = getApiBaseUrl();
  if (status === 'confirmed') {
    const res = await fetchWithAuth(`${baseUrl}/me/memory/facts/${encodeURIComponent(id)}/confirm`, {
      method: 'POST',
    });
    if (!res.ok) throw new ApiError(`Không thể xác nhận ký ức (${res.status})`, res.status);
  } else {
    await deleteMemoryFact(id);
  }
}

export async function deleteMemoryFact(id: string): Promise<void> {
  if (isExplicitDemoMode()) return;

  const baseUrl = getApiBaseUrl();
  const res = await fetchWithAuth(`${baseUrl}/me/memory/facts/${encodeURIComponent(id)}`, {
    method: 'DELETE',
  });
  if (!res.ok && res.status !== 204 && res.status !== 404) {
    throw new ApiError(`Không thể xóa ký ức (${res.status})`, res.status);
  }
}
