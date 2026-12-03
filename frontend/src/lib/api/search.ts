/** Core API search; shared transport and session state live in client.ts. */
import type { Citation } from '@/types';
import { INITIAL_CORPUS_DOCS } from '../mockData';
import { isExplicitDemoMode, getApiBaseUrl, fetchWithAuth, ApiError } from './client';

// -------------------------------------------------------------
// Knowledge Corpus Search (SCR-06)
// -------------------------------------------------------------
export async function searchCorpusApi(query: string, category?: string): Promise<Citation[]> {
  if (isExplicitDemoMode()) {
    const q = query.toLowerCase();
    return INITIAL_CORPUS_DOCS.filter((doc) => {
      const matchCategory = !category || category === 'all' || doc.category === category;
      const matchQuery = !query || doc.title.toLowerCase().includes(q) || doc.content.toLowerCase().includes(q);
      return matchCategory && matchQuery;
    });
  }

  const baseUrl = getApiBaseUrl();
  try {
    const res = await fetchWithAuth(`${baseUrl}/search`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        query: query.trim(),
        limit: 8,
        use_rerank: false,
      }),
    });

    if (res.ok) {
      const data = await res.json();
      const rawResults: unknown[] = Array.isArray(data.results) ? data.results : [];

      return rawResults.map((rawItem: unknown, idx: number): Citation => {
        const r = (rawItem || {}) as Record<string, unknown>;
        const payload = (r.payload || {}) as Record<string, unknown>;
        const metadata = (r.metadata || {}) as Record<string, unknown>;
        return {
          id: String(r.id || `cit-${idx}`),
          title: (payload.title as string) || (r.title as string) || (metadata.title as string) || 'Tài liệu hướng dẫn y tế',
          source: (payload.source as string) || (r.source as string) || (metadata.source as string) || 'Qdrant Knowledge Base',
          content: (payload.content as string) || (r.content as string) || (r.text as string) || '',
          score: typeof r.similarity_score === 'number' ? r.similarity_score : typeof r.score === 'number' ? r.score : undefined,
          category: (payload.category as string) || (r.category as string) || 'y_te_inbody',
        };
      });
    }

    let detail = `Lỗi tìm kiếm (${res.status})`;
    try {
      const errJson = await res.json();
      if (errJson.detail) detail = errJson.detail;
    } catch {
      // ignore
    }
    throw new ApiError(detail, res.status);
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Không thể kết nối đến công cụ tra cứu tri thức Qdrant.', 503);
  }
}
