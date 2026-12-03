/** Core API health; shared transport and session state live in client.ts. */
import type { BackendHealth } from '@/types';
import { getApiBaseUrl } from './client';

// -------------------------------------------------------------
// Health Check (SCR-01, SCR-07)
// -------------------------------------------------------------
export async function checkBackendHealth(): Promise<BackendHealth> {
  const url = `${getApiBaseUrl()}/health/ready`;
  const start = performance.now();
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 5000);

    const res = await fetch(url, {
      signal: controller.signal,
      headers: { Accept: 'application/json' },
    });
    clearTimeout(timer);

    const latency = Math.round(performance.now() - start);
    if (res.ok || res.status === 503) {
      const data = await res.json();
      const isHealthy = res.ok && data.status === 'ready';
      return {
        status: isHealthy ? 'healthy' : 'degraded',
        platform_state: data.status,
        can_serve_traffic: isHealthy,
        latency_ms: latency,
        timestamp: new Date().toISOString(),
        dependencies: data.dependencies,
      };
    }
    return {
      status: 'degraded',
      latency_ms: latency,
      timestamp: new Date().toISOString(),
    };
  } catch {
    return {
      status: 'offline',
      latency_ms: Math.round(performance.now() - start),
      timestamp: new Date().toISOString(),
    };
  }
}
