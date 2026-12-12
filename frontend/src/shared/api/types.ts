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
