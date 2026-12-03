/** Core API chat; shared transport and session state live in client.ts. */
import type { ChatMessage, Citation } from '@/types';
import { isExplicitDemoMode, getApiBaseUrl, fetchWithAuth, ApiError } from './client';

// -------------------------------------------------------------
// Chat Completion (SCR-02)
// -------------------------------------------------------------
export async function sendChatMessageApi(
  message: string,
  conversationId?: string
): Promise<ChatMessage> {
  // Nếu người dùng chủ động bật chế độ Demo thì nạp câu trả lời giả lập có cảnh báo
  if (isExplicitDemoMode()) {
    return generateDemoAgentResponse(message);
  }

  const baseUrl = getApiBaseUrl();
  const start = performance.now();

  try {
    const controller = new AbortController();
    // Frontend timeout 65s (lớn hơn hard timeout 60s của backend theo WP-04)
    const timer = setTimeout(() => controller.abort(), 65000);

    const res = await fetchWithAuth(`${baseUrl}/agent/answer`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        question: message,
        conversation_id: conversationId || undefined,
      }),
      signal: controller.signal,
    });
    clearTimeout(timer);

    const latency = Math.round(performance.now() - start);

    if (res.ok) {
      const data = await res.json();
      const rawCitations = Array.isArray(data.citations)
        ? data.citations
        : Array.isArray(data.evidence)
        ? data.evidence
        : [];
      const mappedCitations: Citation[] = rawCitations.map(
        (c: Record<string, unknown>, idx: number): Citation => {
          const id = c.id != null ? (typeof c.id === 'number' || typeof c.id === 'string' ? c.id : idx + 1) : idx + 1;
          const excerpt =
            typeof c.excerpt === 'string'
              ? c.excerpt
              : typeof c.content === 'string'
              ? c.content
              : '';
          const retrievalScore =
            typeof c.retrieval_score === 'number'
              ? c.retrieval_score
              : typeof c.score === 'number'
              ? c.score
              : typeof c.similarity_score === 'number'
              ? c.similarity_score
              : undefined;
          const rerankScore = typeof c.rerank_score === 'number' ? c.rerank_score : undefined;
          const sourceUrl =
            typeof c.source_url === 'string'
              ? c.source_url
              : typeof c.url === 'string'
              ? c.url
              : null;

          return {
            id,
            document_id: c.document_id ? String(c.document_id) : undefined,
            chunk_id: c.chunk_id ? String(c.chunk_id) : undefined,
            title: (c.title as string) || (c.source as string) || `Tài liệu [${id}]`,
            source: (c.source as string) || (c.source_file as string) || 'unknown',
            source_url: sourceUrl,
            url: sourceUrl,
            publisher: typeof c.publisher === 'string' ? c.publisher : null,
            source_tier: typeof c.source_tier === 'string' ? c.source_tier : null,
            published_at: typeof c.published_at === 'string' ? c.published_at : null,
            reviewed_at: typeof c.reviewed_at === 'string' ? c.reviewed_at : null,
            content_type: typeof c.content_type === 'string' ? c.content_type : (c.category as string | undefined),
            category: typeof c.category === 'string' ? c.category : (c.content_type as string | undefined),
            excerpt,
            content: excerpt,
            retrieval_score: retrievalScore,
            rerank_score: rerankScore,
            score: retrievalScore,
            source_version: typeof c.source_version === 'string' ? c.source_version : (c.corpus_version as string | undefined),
          };
        }
      );

      return {
        id: `msg-${Date.now()}`,
        role: 'assistant',
        content: data.answer || data.content || '',
        timestamp: new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }),
        latency_ms: data.latency_ms || latency,
        fast_path: data.fast_path || null,
        status: data.status || 'ok',
        selected_agents: data.selected_agents || [],
        agent_trace: data.agent_trace || [],
        citations: mappedCitations,
        safety_result: data.safety_result || {},
        personalization_used: data.personalization_used || {},
        errors: data.errors || [],
        request_id: data.request_id,
        conversation_id: data.conversation_id,
        evidence_status: data.evidence_status,
        limitations: data.limitations || [],
      };
    }

    let errorDetail = `Lỗi máy chủ (${res.status})`;
    try {
      const errJson = await res.json();
      if (errJson.detail) {
        errorDetail = typeof errJson.detail === 'string' ? errJson.detail : JSON.stringify(errJson.detail);
      }
    } catch {
      // ignore
    }
    throw new ApiError(errorDetail, res.status);
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    const isAbort = err instanceof Error && err.name === 'AbortError';
    throw new ApiError(
      isAbort
        ? 'Yêu cầu vượt quá thời gian xử lý (quá 65 giây). Vui lòng thử lại.'
        : 'Không thể kết nối đến máy chủ BodyWise Backend. Vui lòng kiểm tra cổng dịch vụ.',
      isAbort ? 504 : 503
    );
  }
}

// -------------------------------------------------------------
// Demo Simulated Response Generator (Explicit Demo Mode Only)
// -------------------------------------------------------------
function generateDemoAgentResponse(message: string): ChatMessage {
  const lower = message.toLowerCase();
  const now = new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });

  const urgentKeywords = ['đau ngực', 'khó thở', 'tức ngực', 'ngất', 'choáng váng nặng', 'đột quỵ'];
  const hasUrgent = urgentKeywords.some((kw) => lower.includes(kw));

  if (hasUrgent) {
    return {
      id: `msg-${Date.now()}`,
      role: 'assistant',
      content:
        '⚠️ **CẢNH BÁO AN TOÀN Y TẾ KHẨN CẤP**\n\n' +
        'Dấu hiệu bạn vừa mô tả (**đau ngực / khó thở**) có thể là triệu chứng của biến cố tim mạch hoặc hô hấp cấp tính.\n\n' +
        '**Hành động cần làm ngay:**\n' +
        '1. Dừng ngay mọi hoạt động vận động, ngồi nghỉ ở tư thế thoải mái.\n' +
        '2. Không cố gắng tiếp tục tập luyện hoặc tự ý dùng thuốc giảm đau.\n' +
        '3. Gọi ngay đường dây cấp cứu **115** hoặc đến phòng cấp cứu gần nhất.\n\n' +
        '*Lưu ý: Trợ lý AI chỉ mang tính tham khảo, không có chức năng cấp cứu y tế.*',
      timestamp: now,
      latency_ms: 45,
      fast_path: 'urgent_safety_triage',
      status: 'ok',
      selected_agents: ['medical_safety'],
      safety_result: {
        is_urgent: true,
        risk_level: 'urgent',
        reason: 'Phát hiện triệu chứng nguy cấp liên quan đến tuần hoàn/hô hấp',
        emergency_hotline: '115',
        recommended_action: 'Đến cơ sở y tế gần nhất ngay lập tức',
      },
    };
  }

  return {
    id: `msg-${Date.now()}`,
    role: 'assistant',
    content:
      '📊 **[Chế độ Demo Mẫu] Phân tích Thể trạng & Khuyến nghị Dinh dưỡng**:\n\n' +
      'Đây là phản hồi minh họa mẫu của giao diện BodyWise trong chế độ Demo.\n' +
      '- **Cân nặng:** 72.4 kg | **BMI:** 24.5 (Tiền béo phì nhẹ theo chuẩn WPRO)\n' +
      '- **Khối cơ SMM:** 33.8 kg (Tăng trưởng tốt)\n' +
      '- **Tỷ lệ mỡ PBF:** 19.5% (Ngưỡng an toàn)\n\n' +
      '*Để kết nối và nhận tư vấn thật từ hệ thống AI Đa tác nhân, vui lòng tắt Chế độ Demo.*',
    timestamp: now,
    latency_ms: 220,
    fast_path: null,
    status: 'ok',
    selected_agents: ['inbody_analyzer'],
  };
}
