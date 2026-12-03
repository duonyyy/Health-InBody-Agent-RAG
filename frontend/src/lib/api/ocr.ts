/** Private OCR transport. Evidence stays in the review session, never in storage. */
import type { InBodyMeasurement, OcrResult } from '@/types';
import { isExplicitDemoMode, getApiBaseUrl, fetchWithAuth, ApiError } from './client';

export const OCR_METRICS = [
  { key: 'height_cm', label: 'Chiều cao (cm)', min: 50, max: 250 },
  { key: 'weight_kg', label: 'Cân nặng (kg)', min: 20, max: 400 },
  { key: 'smm_kg', label: 'Cơ xương SMM (kg)', min: 0, max: 200 },
  { key: 'bfm_kg', label: 'Khối mỡ BFM (kg)', min: 0, max: 250 },
  { key: 'pbf_percent', label: 'Tỷ lệ mỡ PBF (%)', min: 0, max: 80 },
  { key: 'visceral_fat_level', label: 'Mỡ nội tạng (cấp độ)', min: 0, max: 50 },
  { key: 'body_water_l', label: 'Nước cơ thể (L)', min: 0, max: 200 },
] as const;
export type OcrMetric = typeof OCR_METRICS[number]['key'];
export type OcrValues = Partial<Record<OcrMetric, number>>;

export function ocrValues(result: OcrResult): OcrValues {
  return Object.fromEntries(OCR_METRICS.flatMap(({ key }) => {
    const field = result.extracted_fields[key];
    return field ? [[key, field.value]] : [];
  }));
}

export function confirmedOcrMeasurement(values: OcrValues, measuredAt: string, confirmed: boolean): Partial<InBodyMeasurement> {
  if (!confirmed) throw new Error('Vui lòng xác nhận đã đối chiếu số liệu với phiếu gốc.');
  const date = new Date(measuredAt);
  if (!measuredAt || !Number.isFinite(date.getTime()) || date.getTime() > Date.now()) {
    throw new Error('Vui lòng chọn ngày giờ đo hợp lệ, không ở tương lai.');
  }
  const present = OCR_METRICS.filter(({ key }) => values[key] !== undefined);
  if (!present.length) throw new Error('Cần ít nhất một chỉ số đã kiểm tra trước khi lưu.');
  for (const metric of present) {
    const value = values[metric.key]!;
    if (!Number.isFinite(value) || value < metric.min || value > metric.max) {
      throw new Error(`${metric.label} phải trong khoảng ${metric.min}–${metric.max}.`);
    }
  }
  return { ...values, measured_at: date.toISOString(), source: 'ocr',
    source_type: 'ocr_confirmed', confirmed_by_user: true };
}

function validateResult(value: unknown): OcrResult {
  const data = value as OcrResult;
  if (!data || data.document_type !== 'inbody_result' || data.status !== 'needs_confirmation' ||
      !['inbody-v1', 'inbody-paddle-v1', 'inbody-paddle-v2'].includes(data.parser_version) ||
      !data.extracted_fields || !Array.isArray(data.warnings) || !Array.isArray(data.unresolved_fields)) {
    throw new ApiError('Dịch vụ OCR trả dữ liệu không hợp lệ.', 502);
  }
  for (const [key, field] of Object.entries(data.extracted_fields)) {
    const metric = OCR_METRICS.find(item => item.key === key);
    if (!metric || !field || !Number.isFinite(field.value) || field.value < metric.min || field.value > metric.max) {
      throw new ApiError('Dịch vụ OCR trả chỉ số không hợp lệ.', 502);
    }
  }
  return data;
}

export async function uploadInBodyOcrFile(file: File, signal?: AbortSignal): Promise<OcrResult> {
  if (file.size === 0 || file.size > 10 * 1024 * 1024) {
    throw new ApiError('Tệp phải có nội dung và không lớn hơn 10 MiB.', 413);
  }
  if (!/\.(jpe?g|png|webp)$/i.test(file.name) || !['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
    throw new ApiError('Vui lòng chọn ảnh JPG, PNG hoặc WebP.', 400);
  }
  if (isExplicitDemoMode()) {
    return { document_type: 'inbody_result', parser_version: 'inbody-paddle-v1', status: 'needs_confirmation',
      extracted_fields: {}, unresolved_fields: OCR_METRICS.map(item => item.key),
      warnings: ['Đang ở chế độ minh họa; ảnh chưa được xử lý. Vui lòng nhập chỉ số thật.'] };
  }
  const controller = new AbortController();
  const abort = () => controller.abort();
  if (signal?.aborted) controller.abort();
  signal?.addEventListener('abort', abort, { once: true });
  const timer = setTimeout(abort, 110000);
  try {
    const body = new FormData();
    body.append('file', file);
    const res = await fetchWithAuth(`${getApiBaseUrl()}/me/inbody-ocr`, { method: 'POST', body, signal: controller.signal });
    if (res.ok) return validateResult(await res.json());
    const messages: Record<number, string> = {
      404: 'Chức năng quét phiếu chưa được bật. Bạn có thể nhập chỉ số thủ công.',
      409: 'Bạn cần đồng ý xử lý dữ liệu sức khỏe trong Hồ sơ trước khi quét.',
      413: 'Tệp vượt giới hạn 10 MiB.',
      429: 'OCR đang xử lý phiếu khác. Vui lòng thử lại sau.',
      502: 'Dịch vụ OCR tạm thời không khả dụng. Bạn có thể nhập thủ công.',
      503: 'Dịch vụ OCR chưa sẵn sàng. Bạn có thể nhập thủ công.',
      504: 'Quét phiếu quá thời gian chờ. Vui lòng thử ảnh rõ hơn hoặc nhập thủ công.',
    };
    throw new ApiError(messages[res.status] || 'Không đọc được ảnh phiếu InBody. Vui lòng kiểm tra tệp.', res.status);
  } catch (error) {
    if (signal?.aborted) throw error;
    if (error instanceof ApiError) throw error;
    throw new ApiError(controller.signal.aborted ? 'Quét phiếu quá thời gian chờ.' : 'Không kết nối được dịch vụ OCR.', controller.signal.aborted ? 504 : 503);
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', abort);
  }
}
