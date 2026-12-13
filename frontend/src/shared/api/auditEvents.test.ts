import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  exportAuditEvents,
  listAuditEvents,
  parseDownloadFileName,
  triggerCsvDownload,
} from './auditEvents';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('audit events API', () => {
  it('仅把非空筛选条件写入查询字符串', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ data: [], page: { nextCursor: null } }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    await listAuditEvents({
      aggregateType: 'attachment',
      action: 'attachment.revoked',
      aggregateId: undefined,
      actorId: '',
      cursor: 'next-page',
    });

    const [url] = fetchMock.mock.calls[0] as [string];
    expect(url).toBe(
      '/api/v1/audit-events?aggregateType=attachment&action=attachment.revoked&cursor=next-page',
    );
  });

  it('导出携带当前筛选且不发送游标和行数覆盖', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response('created_at,action\n2026-12-13,test\n', {
        status: 200,
        headers: {
          'Content-Type': 'text/csv',
          'Content-Disposition': "attachment; filename*=UTF-8''audit-%E5%AF%BC%E5%87%BA.csv",
        },
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const download = await exportAuditEvents({
      aggregateType: 'attachment',
      cursor: 'page-2',
      limit: 100,
    });

    const [url] = fetchMock.mock.calls[0] as [string];
    expect(url).toBe('/api/v1/audit-events/export?aggregateType=attachment');
    expect(download.fileName).toBe('audit-导出.csv');
    expect(download.blob.type).toBe('text/csv');
  });

  it('兼容普通和 RFC 5987 文件名', () => {
    expect(parseDownloadFileName('attachment; filename="audit.csv"')).toBe('audit.csv');
    expect(parseDownloadFileName("attachment; filename*=UTF-8''audit%20report.csv")).toBe(
      'audit report.csv',
    );
    expect(parseDownloadFileName('attachment')).toBe('audit-events.csv');
  });

  it('创建并清理 CSV Blob 下载地址', () => {
    const createObjectUrl = vi.fn(() => 'blob:temporary');
    const revokeObjectUrl = vi.fn();
    Object.defineProperty(URL, 'createObjectURL', {
      configurable: true,
      writable: true,
      value: createObjectUrl,
    });
    Object.defineProperty(URL, 'revokeObjectURL', {
      configurable: true,
      writable: true,
      value: revokeObjectUrl,
    });
    const click = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => undefined);

    triggerCsvDownload(new Blob(['a,b'], { type: 'text/csv' }), 'audit.csv');

    expect(createObjectUrl).toHaveBeenCalledOnce();
    expect(click).toHaveBeenCalledOnce();
    expect(revokeObjectUrl).toHaveBeenCalledWith('blob:temporary');
    expect(document.querySelector('a[download="audit.csv"]')).toBeNull();
  });
});
