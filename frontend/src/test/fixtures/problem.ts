import type { ProblemDetails } from '../../shared/api/types';

export const notReadyProblem: ProblemDetails = {
  type: 'about:blank',
  title: 'Service Unavailable',
  status: 503,
  code: 'NOT_READY',
  detail: '数据库未就绪',
  instance: '/api/v1/health/ready',
  traceId: 'ready-trace',
};

export const notFoundProblem: ProblemDetails = {
  type: 'about:blank',
  title: 'Not Found',
  status: 404,
  code: 'RESOURCE_NOT_FOUND',
  detail: '请求的资源不存在',
  instance: '/api/v1/health/live',
  traceId: 'not-found-trace',
};
