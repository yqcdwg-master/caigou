import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  createUploadIntent,
  sha256File,
  triggerBrowserDownload,
  uploadFileToSignedUrl,
} from './attachments';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('attachments API', () => {
  it('计算稳定的 SHA-256 十六进制值', async () => {
    const file = new File(['abc'], 'sample.txt', { type: 'text/plain' });

    await expect(sha256File(file)).resolves.toBe(
      'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad',
    );
  });

  it('创建上传意图时发送 camelCase JSON', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          id: 'attachment-1',
          uploadUrl: 'http://storage.test/upload',
        }),
        { status: 201, headers: { 'Content-Type': 'application/json' } },
      ),
    );
    vi.stubGlobal('fetch', fetchMock);

    await createUploadIntent({
      fileName: '规格书.pdf',
      contentType: 'application/pdf',
      sizeBytes: 3,
      sha256: 'a'.repeat(64),
      orgId: 'org-1',
    });

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('/api/v1/attachments/upload-intents');
    expect(init.method).toBe('POST');
    expect(JSON.parse(String(init.body))).toEqual({
      fileName: '规格书.pdf',
      contentType: 'application/pdf',
      sizeBytes: 3,
      sha256: 'a'.repeat(64),
      orgId: 'org-1',
    });
  });

  it('向签名地址直传文件且不附加业务 Authorization', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 200 }));
    vi.stubGlobal('fetch', fetchMock);
    const file = new File(['pdf'], '规格书.pdf', { type: 'application/pdf' });

    await uploadFileToSignedUrl('http://storage.test/upload?signature=redacted', file, file.type);

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('http://storage.test/upload?signature=redacted');
    expect(init.method).toBe('PUT');
    expect(init.body).toBe(file);
    expect((init.headers as Record<string, string>).Authorization).toBeUndefined();
    expect((init.headers as Record<string, string>)['Content-Type']).toBe('application/pdf');
  });

  it('签名上传失败映射为不含 URL 的明确错误', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 500 })));

    await expect(
      uploadFileToSignedUrl(
        'http://storage.test/upload?signature=must-not-leak',
        new File(['pdf'], '规格书.pdf', { type: 'application/pdf' }),
        'application/pdf',
      ),
    ).rejects.toMatchObject({
      code: 'ATTACHMENT_UPLOAD_FAILED',
      detail: '对象存储返回 HTTP 500，请稍后重试。',
    });
  });

  it('创建临时锚点触发浏览器下载并清理节点', () => {
    const click = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => undefined);

    triggerBrowserDownload('https://storage.test/download/file.pdf', '规格书.pdf');

    expect(click).toHaveBeenCalledOnce();
    expect(document.querySelector('a[download="规格书.pdf"]')).toBeNull();
  });
});
