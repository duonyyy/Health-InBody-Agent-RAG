/** Core API profile; shared transport and session state live in client.ts. */
import type { UserProfile } from '@/types';
import { INITIAL_PROFILE } from '../mockData';
import { isExplicitDemoMode, getApiBaseUrl, fetchWithAuth, ApiError } from './client';

// -------------------------------------------------------------
// Profile & Personalization (SCR-05)
// -------------------------------------------------------------
export async function fetchUserProfile(): Promise<UserProfile> {
  if (isExplicitDemoMode()) {
    return INITIAL_PROFILE;
  }

  const baseUrl = getApiBaseUrl();
  try {
    const res = await fetchWithAuth(`${baseUrl}/me/profile`);

    if (res.ok) {
      const data = await res.json();
      return {
        user_id: data.user_id || '',
        display_name: data.display_name || '',
        age: data.age,
        age_range: data.age_range,
        birth_date: data.birth_date,
        sex: data.sex_at_birth === 'female' || data.sex_at_birth === 'male' ? data.sex_at_birth : undefined,
        sex_at_birth: data.sex_at_birth,
        height_cm: data.height_cm == null ? undefined : Number(data.height_cm),
        activity_level: data.activity_level || undefined,
        goal: data.goal,
        health_conditions: data.medical_conditions || data.health_conditions || [],
        medical_conditions: data.medical_conditions || [],
        dietary_restrictions: data.dietary_preferences || data.dietary_restrictions || [],
        dietary_preferences: data.dietary_preferences || [],
        exercise_constraints: data.exercise_constraints || [],
        consent_flags: data.consent_flags || { health_data_processing: false, personalization: false },
        acknowledged_disclaimer: Boolean(data.acknowledged_disclaimer),
        created_at: data.created_at,
        updated_at: data.updated_at,
      };
    }

    throw new ApiError(`Không thể tải hồ sơ (${res.status}).`, res.status);
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Không thể kết nối tới máy chủ để tải hồ sơ cá nhân.', 503);
  }
}

export async function saveUserProfile(profile: Partial<UserProfile>): Promise<UserProfile> {
  if (isExplicitDemoMode()) {
    return { ...INITIAL_PROFILE, ...profile };
  }

  const baseUrl = getApiBaseUrl();
  const payload: Record<string, unknown> = {
    display_name: profile.display_name,
    height_cm: profile.height_cm ? Number(profile.height_cm) : undefined,
    sex_at_birth: profile.sex_at_birth || profile.sex,
    activity_level: profile.activity_level,
    goal: profile.goal,
    dietary_preferences: profile.dietary_preferences || profile.dietary_restrictions,
    exercise_constraints: profile.exercise_constraints,
    medical_conditions: profile.medical_conditions || profile.health_conditions,
    consent_flags: profile.consent_flags,
  };

  if (profile.age_range) {
    payload.age_range = profile.age_range;
    payload.birth_date = null;
  } else if (profile.birth_date) {
    payload.birth_date = profile.birth_date;
  }

  try {
    const res = await fetchWithAuth(`${baseUrl}/me/profile`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    if (res.ok) {
      return await fetchUserProfile();
    }

    throw new ApiError(res.status === 409
      ? 'Không thể lưu dữ liệu sức khỏe khi chưa đồng ý xử lý dữ liệu.'
      : `Không thể cập nhật hồ sơ (${res.status}).`, res.status);
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Lỗi kết nối khi cập nhật hồ sơ cá nhân.', 503);
  }
}
