/** Core API measurements; shared transport and session state live in client.ts. */
import type { InBodyMeasurement, SourceType } from '@/types';
import { INITIAL_MEASUREMENTS } from '../mockData';
import { isExplicitDemoMode, getApiBaseUrl, fetchWithAuth, parseOptionalNumeric, ApiError } from './client';

// -------------------------------------------------------------
// InBody Measurements (SCR-03)
// -------------------------------------------------------------
export async function fetchInBodyMeasurements(): Promise<InBodyMeasurement[]> {
  if (isExplicitDemoMode()) {
    return INITIAL_MEASUREMENTS;
  }

  const baseUrl = getApiBaseUrl();
  try {
    const res = await fetchWithAuth(`${baseUrl}/me/measurements?limit=50`);

    if (res.ok) {
      const data = await res.json();
      const rawItems: unknown[] = Array.isArray(data)
        ? data
        : Array.isArray(data.measurements)
        ? data.measurements
        : Array.isArray(data.items)
        ? data.items
        : [];

      return rawItems.map((rawItem: unknown): InBodyMeasurement | null => {
        const item = (rawItem || {}) as Record<string, unknown>;
        if (typeof item.id !== 'string' || typeof item.measured_at !== 'string') return null;

        const weight = parseOptionalNumeric(item.weight_kg);
        const height = parseOptionalNumeric(item.height_cm);
        const smm = parseOptionalNumeric(item.smm_kg) ?? parseOptionalNumeric(item.skeletal_muscle_mass_kg);
        const bfm = parseOptionalNumeric(item.bfm_kg) ?? parseOptionalNumeric(item.body_fat_mass_kg);
        const pbf = parseOptionalNumeric(item.pbf_percent) ?? parseOptionalNumeric(item.percent_body_fat);
        const visceral = parseOptionalNumeric(item.visceral_fat_level);
        const water = parseOptionalNumeric(item.body_water_l);
        const bmi = parseOptionalNumeric(item.bmi);
        const bmr = parseOptionalNumeric(item.bmr_kcal);

        // Record hợp lệ phải có ít nhất một metric
        if (
          weight === undefined &&
          height === undefined &&
          smm === undefined &&
          bfm === undefined &&
          pbf === undefined &&
          visceral === undefined &&
          water === undefined &&
          bmi === undefined
        ) {
          return null;
        }

        return {
          id: item.id,
          user_id: item.user_id as string | undefined,
          measured_at: item.measured_at,
          weight_kg: weight,
          height_cm: height,
          smm_kg: smm,
          bfm_kg: bfm,
          pbf_percent: pbf,
          visceral_fat_level: visceral,
          body_water_l: water,
          source_type: item.source_type as SourceType | undefined,
          confirmed_by_user: item.confirmed_by_user as boolean | undefined,
          confidence: parseOptionalNumeric(item.confidence),
          // Backward compatibility mappings
          skeletal_muscle_mass_kg: smm,
          body_fat_mass_kg: bfm,
          percent_body_fat: pbf,
          bmi,
          bmr_kcal: bmr,
          notes: (item.notes as string) || '',
          source: item.source_type === 'ocr_confirmed' ? 'ocr' : 'manual',
        };
      }).filter((item): item is InBodyMeasurement => item !== null);
    }

    let detail = `Không thể tải danh sách số đo InBody (${res.status})`;
    try {
      const errJson = await res.json();
      if (errJson.detail) detail = errJson.detail;
    } catch {
      // ignore
    }
    throw new ApiError(detail, res.status);
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Không thể kết nối đến máy chủ để lấy lịch sử đo InBody.', 503);
  }
}

export async function saveInBodyMeasurement(
  measurement: Partial<InBodyMeasurement>
): Promise<InBodyMeasurement> {
  if (isExplicitDemoMode()) {
    const entry: InBodyMeasurement = {
      id: `meas-${Date.now()}`,
      measured_at: measurement.measured_at || new Date().toISOString(),
      weight_kg: Number(measurement.weight_kg) || 70,
      height_cm: Number(measurement.height_cm) || 170,
      smm_kg: measurement.smm_kg ?? measurement.skeletal_muscle_mass_kg,
      bfm_kg: measurement.bfm_kg ?? measurement.body_fat_mass_kg,
      pbf_percent: measurement.pbf_percent ?? measurement.percent_body_fat,
      visceral_fat_level: measurement.visceral_fat_level,
      source_type: measurement.source_type || 'manual_confirmed',
      confirmed_by_user: true,
      skeletal_muscle_mass_kg: measurement.smm_kg ?? measurement.skeletal_muscle_mass_kg,
      body_fat_mass_kg: measurement.bfm_kg ?? measurement.body_fat_mass_kg,
      percent_body_fat: measurement.pbf_percent ?? measurement.percent_body_fat,
      bmi: measurement.bmi,
    };
    return entry;
  }

  const baseUrl = getApiBaseUrl();

  if (measurement.source_type === 'ocr_confirmed' && (!measurement.measured_at || measurement.confirmed_by_user !== true)) {
    throw new ApiError('Cần xác nhận chỉ số và ngày giờ đo trước khi lưu OCR.', 422);
  }

  // Đảm bảo measured_at có timezone offset hợp lệ chuẩn ISO
  let measuredAt = measurement.measured_at;
  if (!measuredAt || !measuredAt.includes('T')) {
    measuredAt = new Date().toISOString();
  } else if (!measuredAt.endsWith('Z') && !measuredAt.includes('+')) {
    measuredAt = new Date(measuredAt).toISOString();
  }

  const payload = {
    measured_at: measuredAt,
    weight_kg: parseOptionalNumeric(measurement.weight_kg),
    height_cm: parseOptionalNumeric(measurement.height_cm),
    smm_kg: parseOptionalNumeric(measurement.smm_kg ?? measurement.skeletal_muscle_mass_kg),
    bfm_kg: parseOptionalNumeric(measurement.bfm_kg ?? measurement.body_fat_mass_kg),
    pbf_percent: parseOptionalNumeric(measurement.pbf_percent ?? measurement.percent_body_fat),
    visceral_fat_level: measurement.visceral_fat_level !== undefined ? Number(measurement.visceral_fat_level) : undefined,
    body_water_l: measurement.body_water_l !== undefined ? Number(measurement.body_water_l) : undefined,
    source_type: measurement.source_type || (measurement.source === 'ocr' ? 'ocr_confirmed' : 'manual_confirmed'),
    confirmed_by_user: measurement.confirmed_by_user ?? true,
    confidence: measurement.confidence,
  };

  try {
    const res = await fetchWithAuth(`${baseUrl}/me/measurements`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    if (res.ok) {
      const data = await res.json();
      if (typeof data.id !== 'string' || typeof data.measured_at !== 'string') {
        throw new ApiError('Máy chủ trả số đo không hợp lệ.', 502);
      }
      const weight = parseOptionalNumeric(data.weight_kg);
      const height = parseOptionalNumeric(data.height_cm);
      const smm = parseOptionalNumeric(data.smm_kg) ?? parseOptionalNumeric(data.skeletal_muscle_mass_kg);
      const bfm = parseOptionalNumeric(data.bfm_kg) ?? parseOptionalNumeric(data.body_fat_mass_kg);
      const pbf = parseOptionalNumeric(data.pbf_percent) ?? parseOptionalNumeric(data.percent_body_fat);
      const visceral = parseOptionalNumeric(data.visceral_fat_level);
      const bmi = parseOptionalNumeric(data.bmi);

      return {
        id: data.id,
        measured_at: data.measured_at,
        weight_kg: weight,
        height_cm: height,
        smm_kg: smm,
        bfm_kg: bfm,
        pbf_percent: pbf,
        visceral_fat_level: visceral,
        body_water_l: parseOptionalNumeric(data.body_water_l),
        bmi,
        source_type: data.source_type,
        confirmed_by_user: data.confirmed_by_user,
        skeletal_muscle_mass_kg: smm,
        body_fat_mass_kg: bfm,
        percent_body_fat: pbf,
      };
    }

    let detail = `Không thể lưu số đo (${res.status})`;
    try {
      const errJson = await res.json();
      if (errJson.detail) detail = errJson.detail;
    } catch {
      // ignore
    }
    throw new ApiError(detail, res.status);
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Lỗi kết nối khi gửi số đo InBody lên máy chủ.', 503);
  }
}

export async function deleteInBodyMeasurement(id: string): Promise<boolean> {
  if (isExplicitDemoMode()) return true;

  const baseUrl = getApiBaseUrl();
  try {
    const res = await fetchWithAuth(`${baseUrl}/me/measurements/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    });
    if (res.ok || res.status === 204) return true;

    let detail = `Không thể xóa số đo (${res.status})`;
    try {
      const errJson = await res.json();
      if (errJson.detail) detail = errJson.detail;
    } catch {
      // ignore
    }
    throw new ApiError(detail, res.status);
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Lỗi kết nối khi xóa bản ghi đo.', 503);
  }
}
