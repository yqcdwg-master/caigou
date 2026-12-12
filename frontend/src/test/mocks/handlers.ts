import { http, HttpResponse } from 'msw';
import { healthLiveFixture, healthReadyFixture } from '../fixtures/health';

export const handlers = [
  http.get(/\/api\/v1\/health\/live$/, () =>
    HttpResponse.json(healthLiveFixture, {
      headers: { 'X-Trace-Id': 'live-trace' },
    }),
  ),
  http.get(/\/api\/v1\/health\/ready$/, () =>
    HttpResponse.json(healthReadyFixture, {
      headers: { 'X-Trace-Id': 'ready-trace-header' },
    }),
  ),
];
