export interface ProblemDetails {
  type: string;
  title: string;
  status: number;
  code: string;
  detail?: string;
  instance?: string;
  traceId?: string;
  fieldErrors?: FieldError[];
  details?: Record<string, unknown>;
}

export interface FieldError {
  field: string;
  message: string;
  code?: string;
}

export type ApiErrorKind = 'problem' | 'timeout' | 'network' | 'invalid-response';

export interface ApiError {
  kind: ApiErrorKind;
  status: number;
  code: string;
  title: string;
  detail?: string;
  instance?: string;
  traceId: string;
  fieldErrors?: FieldError[];
  details?: Record<string, unknown>;
  cause?: unknown;
}

/** 运行时收窄未知异常是否为统一 `ApiError`。 */
export function isApiError(error: unknown): error is ApiError {
  if (typeof error !== 'object' || error === null) {
    return false;
  }
  const candidate = error as Partial<ApiError>;
  return (
    typeof candidate.kind === 'string' &&
    typeof candidate.status === 'number' &&
    typeof candidate.code === 'string' &&
    typeof candidate.title === 'string' &&
    typeof candidate.traceId === 'string'
  );
}
