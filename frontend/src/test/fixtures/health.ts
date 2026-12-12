import type { HealthLiveResponse, HealthReadyResponse } from '../../shared/api/health';

export const healthLiveFixture: HealthLiveResponse = {
  status: 'ok',
  service: '采购系统 MVP',
  version: '0.1.0',
};

export const healthReadyFixture: HealthReadyResponse = {
  status: 'ok',
  revision: '20261212_0001',
};
