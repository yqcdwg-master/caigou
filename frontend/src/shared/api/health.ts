import { apiRequest, createTraceId } from './client';

export interface HealthLiveResponse {
  status: string;
  service: string;
  version: string;
}

export interface HealthReadyResponse {
  status: string;
  revision: string;
}

export interface HealthResult<T> {
  data: T;
  /** 本次请求生成并携带的追踪 ID。 */
  traceId: string;
}

async function requestHealth<T>(path: string): Promise<HealthResult<T>> {
  const traceId = createTraceId();
  const data = await apiRequest<T>(path, { traceId });
  return { data, traceId };
}

export function getHealthLive(): Promise<HealthResult<HealthLiveResponse>> {
  return requestHealth<HealthLiveResponse>('/health/live');
}

export function getHealthReady(): Promise<HealthResult<HealthReadyResponse>> {
  return requestHealth<HealthReadyResponse>('/health/ready');
}
