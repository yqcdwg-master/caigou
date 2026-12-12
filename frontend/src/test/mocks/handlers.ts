import { http, HttpResponse } from 'msw';
import { healthLiveFixture, healthReadyFixture } from '../fixtures/health';
import { iamUserDetailFixture, iamUserListFixture } from '../fixtures/iamUsers';
import { meFixture } from '../fixtures/me';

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
  http.get(/\/api\/v1\/me$/, () =>
    HttpResponse.json(meFixture, {
      headers: { 'X-Trace-Id': 'me-trace' },
    }),
  ),
  http.get(/\/api\/v1\/iam\/users$/, () =>
    HttpResponse.json(iamUserListFixture, {
      headers: { 'X-Trace-Id': 'iam-users-trace' },
    }),
  ),
  http.get(/\/api\/v1\/iam\/users\/[^/]+$/, () =>
    HttpResponse.json(iamUserDetailFixture, {
      headers: { 'X-Trace-Id': 'iam-user-trace' },
    }),
  ),
];
