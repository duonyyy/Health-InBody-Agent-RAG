/** Core API goals; shared transport and session state live in client.ts. */
import type { UserGoal } from '@/types';
import { isExplicitDemoMode, fetchWithAuth, getApiBaseUrl, ApiError } from './client';

export async function fetchCurrentGoal(): Promise<UserGoal | null> {
  if (isExplicitDemoMode()) return null;
  const res = await fetchWithAuth(`${getApiBaseUrl()}/me/goals/current`);
  if (!res.ok) throw new ApiError(`Không thể tải mục tiêu (${res.status}).`, res.status);
  const data = await res.json();
  return data.goal || null;
}

export async function saveCurrentGoal(goal: UserGoal): Promise<UserGoal> {
  if (!goal.goal_type) throw new ApiError('Vui lòng chọn loại mục tiêu.', 422);
  const res = await fetchWithAuth(`${getApiBaseUrl()}/me/goals/current`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      goal_type: goal.goal_type,
      target_weight_kg: goal.target_weight_kg,
      target_date: goal.target_date || undefined,
      status: 'active',
    }),
  });
  if (!res.ok) {
    throw new ApiError(res.status === 409
      ? 'Cần đồng ý xử lý dữ liệu sức khỏe hoặc điều chỉnh tốc độ thay đổi cân nặng mục tiêu.'
      : `Không thể lưu mục tiêu (${res.status}).`, res.status);
  }
  return await res.json();
}
