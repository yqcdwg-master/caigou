import type { ApiError, FieldError, ProblemDetails } from './types';

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isFieldError(value: unknown): value is FieldError {
  return (
    isRecord(value) &&
    typeof value.field === 'string' &&
    typeof value.message === 'string' &&
    (value.code === undefined || typeof value.code === 'string')
  );
}

function hasValidOptionalFields(value: Record<string, unknown>): boolean {
  return (
    (value.detail === undefined || typeof value.detail === 'string') &&
    (value.instance === undefined || typeof value.instance === 'string') &&
    (value.traceId === undefined || typeof value.traceId === 'string') &&
    (value.details === undefined || isRecord(value.details)) &&
    (value.fieldErrors === undefined ||
      (Array.isArray(value.fieldErrors) && value.fieldErrors.every(isFieldError)))
  );
}

/** 校验解析后的 JSON 是否为合法 problem+json 结构。 */
export function isProblemDetails(value: unknown): value is ProblemDetails {
  if (!isRecord(value)) {
    return false;
  }

  const hasRequiredFields =
    typeof value.type === 'string' &&
    typeof value.title === 'string' &&
    typeof value.status === 'number' &&
    typeof value.code === 'string';

  return hasRequiredFields && hasValidOptionalFields(value);
}

export function getResponseTraceId(response: Response): string | undefined {
  const traceId = response.headers.get('X-Trace-Id');
  return traceId && traceId.trim() !== '' ? traceId : undefined;
}

function buildInvalidResponse(
  response: Response,
  traceId: string,
  code: 'INVALID_RESPONSE' | 'UNKNOWN_ERROR',
  cause?: unknown,
): ApiError {
  return {
    kind: 'invalid-response',
    status: response.status,
    code,
    title: response.statusText || `HTTP ${response.status}`,
    traceId,
    cause,
  };
}

/**
 * 将非 2xx 响应解析为统一 `ApiError`。
 * 合法 problem+json 映射为 `problem`，其余情况降级为 `invalid-response`。
 */
export async function parseProblemResponse(
  response: Response,
  requestTraceId: string,
): Promise<ApiError> {
  const headerTraceId = getResponseTraceId(response);
  const fallbackTraceId = headerTraceId ?? requestTraceId;

  let text: string;
  try {
    text = await response.text();
  } catch (cause) {
    return buildInvalidResponse(response, fallbackTraceId, 'INVALID_RESPONSE', cause);
  }

  if (text.trim() === '') {
    return buildInvalidResponse(response, fallbackTraceId, 'UNKNOWN_ERROR');
  }

  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch (cause) {
    return buildInvalidResponse(response, fallbackTraceId, 'INVALID_RESPONSE', cause);
  }

  if (!isProblemDetails(parsed)) {
    return buildInvalidResponse(response, fallbackTraceId, 'INVALID_RESPONSE');
  }

  const bodyTraceId =
    typeof parsed.traceId === 'string' && parsed.traceId.trim() !== ''
      ? parsed.traceId
      : undefined;

  return {
    kind: 'problem',
    status: response.status,
    code: parsed.code,
    title: parsed.title,
    detail: parsed.detail,
    instance: parsed.instance,
    traceId: bodyTraceId ?? fallbackTraceId,
    fieldErrors: parsed.fieldErrors,
    details: parsed.details,
  };
}
