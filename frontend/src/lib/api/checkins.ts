/** Core API checkins; shared transport and session state live in client.ts. */
import type { CheckInLog, SafetyResult } from '@/types';
import { INITIAL_CHECKINS } from '../mockData';
import { isExplicitDemoMode, getApiBaseUrl, fetchWithAuth, ApiError, parseOptionalNumeric } from './client';

// -------------------------------------------------------------
// Check-In Logs (SCR-05)
// -------------------------------------------------------------
export async function fetchCheckIns(): Promise<CheckInLog[]> {
  if (isExplicitDemoMode()) return INITIAL_CHECKINS;

  const baseUrl = getApiBaseUrl();
  try {
    const res = await fetchWithAuth(`${baseUrl}/me/check-ins`);

    if (res.ok) {
      const data = await res.json();
      const rawItems: unknown[] | null = Array.isArray(data)
        ? data
        : Array.isArray(data?.items)
        ? data.items
        : Array.isArray(data?.check_ins)
        ? data.check_ins
        : null;

      if (rawItems === null) {
        throw new ApiError('Máy chủ trả danh sách nhật ký không hợp lệ.', 502);
      }

      return rawItems.map((rawCheckIn: unknown, idx: number): CheckInLog => {
        const c = (rawCheckIn || {}) as Record<string, unknown>;
        const symptomsArr = Array.isArray(c.symptoms)
          ? (c.symptoms as string[])
          : typeof c.symptoms === 'string' && c.symptoms
          ? [c.symptoms]
          : [];

        const adherence = parseOptionalNumeric(c.adherence);
        const energyLevel = parseOptionalNumeric(c.energy_level);
        const sleepQuality = parseOptionalNumeric(c.sleep_quality);
        const soreness = parseOptionalNumeric(c.soreness);
        const note = typeof c.note === 'string' ? c.note : (typeof c.notes === 'string' ? c.notes : '');

        return {
          id: String(c.id || `chk-${idx}`),
          date: typeof c.checked_at === 'string' ? c.checked_at.split('T')[0] : new Date().toISOString().split('T')[0],
          checked_at: c.checked_at as string | undefined,
          adherence,
          energy_level: energyLevel,
          sleep_quality: sleepQuality,
          soreness,
          symptoms: symptomsArr,
          note,
          notes: note,
          safety_result: (c.safety_result as SafetyResult | null | undefined) ?? null,
          created_at: c.created_at as string | undefined,
          unusual_symptoms: symptomsArr.length > 0 ? symptomsArr.join(', ') : undefined,
        };
      });
    }

    if (res.status === 404) return [];
    if (res.status === 401) {
      throw new ApiError('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.', 401);
    }
    if (res.status === 403) {
      throw new ApiError('Bạn không có quyền truy cập nhật ký thể trạng này.', 403);
    }
    if (res.status === 409) {
      throw new ApiError('Cần đồng ý xử lý dữ liệu sức khỏe trước khi truy cập nhật ký.', 409);
    }
    if (res.status === 503) {
      throw new ApiError('Dịch vụ lưu trữ tạm thời gián đoạn. Vui lòng thử lại sau.', 503);
    }
    let detail = `Không thể lấy nhật ký check-in (${res.status})`;
    try {
      const errJson = await res.json();
      if (errJson.detail) detail = errJson.detail;
    } catch {
      // ignore
    }
    throw new ApiError(detail, res.status);
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Lỗi kết nối khi tải nhật ký thể trạng.', 503);
  }
}

export async function saveCheckIn(checkIn: Partial<CheckInLog>): Promise<CheckInLog> {
  if (isExplicitDemoMode()) {
    return {
      id: `chk-${Date.now()}`,
      date: checkIn.date || new Date().toISOString().split('T')[0],
      checked_at: checkIn.checked_at || new Date().toISOString(),
      adherence: checkIn.adherence ?? (checkIn.workout_completed ? 100 : 0),
      energy_level: checkIn.energy_level ?? 4,
      sleep_quality: checkIn.sleep_quality ?? 4,
      soreness: checkIn.soreness ?? 3,
      symptoms: checkIn.symptoms || (checkIn.unusual_symptoms ? checkIn.unusual_symptoms.split(',').map((s) => s.trim()).filter(Boolean) : []),
      note: checkIn.note || checkIn.notes || '',
      notes: checkIn.note || checkIn.notes || '',
      safety_result: checkIn.safety_result ?? null,
      workout_completed: checkIn.workout_completed ?? true,
      workout_rating: checkIn.workout_rating || 5,
      sleep_hours: checkIn.sleep_hours || 7.5,
      unusual_symptoms: checkIn.unusual_symptoms,
    };
  }

  const baseUrl = getApiBaseUrl();
  const symptomsList = checkIn.symptoms && Array.isArray(checkIn.symptoms)
    ? checkIn.symptoms
    : checkIn.unusual_symptoms
    ? checkIn.unusual_symptoms.split(',').map((s) => s.trim()).filter(Boolean)
    : [];

  const adherenceVal = parseOptionalNumeric(checkIn.adherence) ?? (checkIn.workout_completed !== undefined ? (checkIn.workout_completed ? 100 : 0) : undefined);
  const energyVal = parseOptionalNumeric(checkIn.energy_level);
  const sleepVal = parseOptionalNumeric(checkIn.sleep_quality);
  const sorenessVal = parseOptionalNumeric(checkIn.soreness);

  const payload = {
    checked_at: checkIn.checked_at || new Date().toISOString(),
    adherence: adherenceVal !== undefined ? Math.max(0, Math.min(100, adherenceVal)) : undefined,
    energy_level: energyVal !== undefined ? Math.max(1, Math.min(5, energyVal)) : undefined,
    sleep_quality: sleepVal !== undefined ? Math.max(1, Math.min(5, sleepVal)) : undefined,
    soreness: sorenessVal !== undefined ? Math.max(1, Math.min(5, sorenessVal)) : undefined,
    symptoms: symptomsList,
    note: checkIn.note || checkIn.notes || undefined,
  };

  try {
    const res = await fetchWithAuth(`${baseUrl}/me/check-ins`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    if (res.ok) {
      const saved = await res.json();
      const adherence = parseOptionalNumeric(saved.adherence);
      const energyLevel = parseOptionalNumeric(saved.energy_level);
      const sleepQuality = parseOptionalNumeric(saved.sleep_quality);
      const soreness = parseOptionalNumeric(saved.soreness);
      const symptomsArr = Array.isArray(saved.symptoms) ? saved.symptoms : [];
      const note = typeof saved.note === 'string' ? saved.note : '';

      return {
        id: String(saved.id || `chk-${Date.now()}`),
        date: typeof saved.checked_at === 'string' ? saved.checked_at.split('T')[0] : new Date().toISOString().split('T')[0],
        checked_at: saved.checked_at,
        adherence,
        energy_level: energyLevel,
        sleep_quality: sleepQuality,
        soreness,
        symptoms: symptomsArr,
        note,
        notes: note,
        safety_result: (saved.safety_result as SafetyResult | null | undefined) ?? null,
        created_at: saved.created_at,
        unusual_symptoms: symptomsArr.length > 0 ? symptomsArr.join(', ') : undefined,
      };
    }

    if (res.status === 401) {
      throw new ApiError('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.', 401);
    }
    if (res.status === 403) {
      throw new ApiError('Bạn không có quyền thực hiện check-in.', 403);
    }
    if (res.status === 409) {
      throw new ApiError('Cần đồng ý xử lý dữ liệu sức khỏe trước khi lưu check-in.', 409);
    }

    let detail = `Không thể lưu check-in (${res.status})`;
    try {
      const errJson = await res.json();
      if (errJson.detail) detail = errJson.detail;
    } catch {
      // ignore
    }
    throw new ApiError(detail, res.status);
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Lỗi kết nối khi gửi nhật ký vận động.', 503);
  }
}
