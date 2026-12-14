import { apiBlobRequest, apiRequest } from './client';

export interface AuditEvent {
  id: string;
  traceId: string;
  actorId: string | null;
  action: string;
  aggregateType: string;
  aggregateId: string;
  beforeJson: Record<string, unknown> | null;
  afterJson: Record<string, unknown> | null;
  reason: string | null;
  ipAddress: string | null;
  occurredAt: string;
}

export interface AuditEventQuery {
  aggregateType?: string;
  aggregateId?: string;
  actorId?: string;
  action?: string;
  occurredFrom?: string;
  occurredTo?: string;
  limit?: number;
  cursor?: string;
}

export interface AuditEventPage {
  nextCursor: string | null;
}

export interface AuditEventList {
  data: AuditEvent[];
  page: AuditEventPage;
}

export interface AuditCsvDownload {
  blob: Blob;
  fileName: string;
}

const QUERY_PARAMETERS: ReadonlyArray<[keyof AuditEventQuery, string]> = [
  ['aggregateType', 'aggregateType'],
  ['aggregateId', 'aggregateId'],
  ['actorId', 'actorId'],
  ['action', 'action'],
  ['occurredFrom', 'occurredFrom'],
  ['occurredTo', 'occurredTo'],
  ['limit', 'limit'],
  ['cursor', 'cursor'],
];

function appendQuery(path: string, query: AuditEventQuery): string {
  const search = new URLSearchParams();
  for (const [key, parameter] of QUERY_PARAMETERS) {
    const value = query[key];
    if (value !== undefined && value !== '') {
      search.set(parameter, String(value));
    }
  }
  const suffix = search.toString();
  return suffix === '' ? path : `${path}?${suffix}`;
}

export function listAuditEvents(query: AuditEventQuery = {}): Promise<AuditEventList> {
  return apiRequest<AuditEventList>(appendQuery('/audit-events', query));
}

export async function exportAuditEvents(
  query: AuditEventQuery = {},
): Promise<AuditCsvDownload> {
  const withCursorRemoved: AuditEventQuery = { ...query };
  delete withCursorRemoved.cursor;
  delete withCursorRemoved.limit;
  const response = await apiBlobRequest(appendQuery('/audit-events/export', withCursorRemoved), {
    headers: { Accept: 'text/csv' },
  });
  return {
    blob: response.data,
    fileName:
      response.headers.get('Content-Disposition') === null
        ? 'audit-events.csv'
        : parseDownloadFileName(response.headers.get('Content-Disposition') as string),
  };
}

/** 兼容 RFC 5987 `filename*` 与普通 `filename`。 */
export function parseDownloadFileName(header: string): string {
  const encoded = /filename\*=UTF-8''([^;]+)/i.exec(header)?.[1];
  if (encoded) {
    try {
      return decodeURIComponent(encoded.trim().replace(/^"|"$/g, ''));
    } catch {
      return 'audit-events.csv';
    }
  }
  const plain = /filename="?([^";]+)"?/i.exec(header)?.[1];
  return plain?.trim() || 'audit-events.csv';
}

export function triggerCsvDownload(blob: Blob, fileName: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = fileName;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
