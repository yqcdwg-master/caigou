import { describe, expect, it } from 'vitest';
import { isProblemDetails, parseProblemResponse } from './problem';
import type { ProblemDetails } from './types';

const validProblem: ProblemDetails = {
  type: 'about:blank',
  title: 'Not Found',
  status: 404,
  code: 'RESOURCE_NOT_FOUND',
  detail: '资源不存在',
  instance: '/api/v1/not-exist',
  traceId: 'body-trace',
  fieldErrors: [{ field: 'id', message: '无效', code: 'INVALID' }],
  details: { reason: 'missing' },
};

function problemResponse(
  body: unknown,
  status = 404,
  headers: Record<string, string> = {},
): Response {
  return new Response(typeof body === 'string' ? body : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/problem+json', ...headers },
  });
}

describe('isProblemDetails', () => {
  it('接受合法 problem 结构', () => {
    expect(isProblemDetails(validProblem)).toBe(true);
  });

  it('拒绝缺少必需字段的结构', () => {
    expect(isProblemDetails({ type: 'about:blank', title: 'x' })).toBe(false);
    expect(isProblemDetails({ ...validProblem, status: '404' })).toBe(false);
    expect(isProblemDetails({ ...validProblem, fieldErrors: [{ field: 1 }] })).toBe(false);
    expect(isProblemDetails(null)).toBe(false);
    expect(isProblemDetails('text')).toBe(false);
  });
});

describe('parseProblemResponse', () => {
  it('解析合法 problem 并保留全部字段', async () => {
    const error = await parseProblemResponse(problemResponse(validProblem), 'request-trace');

    expect(error).toMatchObject({
      kind: 'problem',
      status: 404,
      code: 'RESOURCE_NOT_FOUND',
      title: 'Not Found',
      detail: '资源不存在',
      instance: '/api/v1/not-exist',
      traceId: 'body-trace',
      fieldErrors: [{ field: 'id', message: '无效', code: 'INVALID' }],
      details: { reason: 'missing' },
    });
  });

  it('响应体 traceId 优先于响应头', async () => {
    const error = await parseProblemResponse(
      problemResponse(validProblem, 404, { 'X-Trace-Id': 'header-trace' }),
      'request-trace',
    );

    expect(error.traceId).toBe('body-trace');
  });

  it('响应体缺少 traceId 时回填响应头', async () => {
    const withoutTraceId = { ...validProblem, traceId: undefined };
    const error = await parseProblemResponse(
      problemResponse(withoutTraceId, 404, { 'X-Trace-Id': 'header-trace' }),
      'request-trace',
    );

    expect(error.traceId).toBe('header-trace');
  });

  it('响应体 traceId 为空字符串时回退响应头', async () => {
    const emptyTraceId = { ...validProblem, traceId: '' };
    const error = await parseProblemResponse(
      problemResponse(emptyTraceId, 404, { 'X-Trace-Id': 'header-trace' }),
      'request-trace',
    );

    expect(error.traceId).toBe('header-trace');
  });

  it('响应体和响应头都缺少 traceId 时使用请求生成的 traceId', async () => {
    const withoutTraceId = { ...validProblem, traceId: undefined };
    const error = await parseProblemResponse(problemResponse(withoutTraceId), 'request-trace');

    expect(error.traceId).toBe('request-trace');
  });

  it('非 JSON 响应降级为 INVALID_RESPONSE', async () => {
    const error = await parseProblemResponse(problemResponse('<html>oops</html>', 502), 'req');

    expect(error).toMatchObject({
      kind: 'invalid-response',
      status: 502,
      code: 'INVALID_RESPONSE',
      traceId: 'req',
    });
  });

  it('缺少必需字段的 JSON 降级为 INVALID_RESPONSE', async () => {
    const error = await parseProblemResponse(problemResponse({ code: 'X' }, 400), 'req');

    expect(error).toMatchObject({
      kind: 'invalid-response',
      status: 400,
      code: 'INVALID_RESPONSE',
    });
  });

  it('空响应体降级为 UNKNOWN_ERROR', async () => {
    const response = new Response(null, { status: 500 });
    const error = await parseProblemResponse(response, 'req');

    expect(error).toMatchObject({
      kind: 'invalid-response',
      status: 500,
      code: 'UNKNOWN_ERROR',
    });
  });
});
