import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { meFixture } from '../../test/fixtures/me';
import { server } from '../../test/mocks/server';
import { resetMockSession, setMockSession } from '../../test/mocks/oidc';
import { AttachmentUploader } from './AttachmentUploader';

vi.mock('../../app/auth/AuthProvider', () => import('../../test/mocks/oidc'));

beforeAll(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:5173/api/v1');
  server.listen({ onUnhandledRequest: 'error' });
  const interceptedFetch = globalThis.fetch;
  vi.stubGlobal('fetch', (input: RequestInfo | URL, init?: RequestInit) =>
    interceptedFetch(input, init ? { ...init, signal: undefined } : init),
  );
});

beforeEach(() => {
  resetMockSession();
  setMockSession({
    isAuthenticated: true,
    principal: meFixture,
    allowedActions: ['attachment:create'],
  });
});

afterEach(() => {
  server.resetHandlers();
  vi.restoreAllMocks();
});

afterAll(() => {
  server.close();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe('AttachmentUploader', () => {
  it('无 attachment:create 时不渲染上传控件', () => {
    setMockSession({ isAuthenticated: true, principal: meFixture, allowedActions: [] });

    render(<AttachmentUploader orgId="org-1" />);

    expect(screen.queryByRole('button', { name: /选择文件并上传/ })).not.toBeInTheDocument();
  });

  it('执行哈希、上传意图、直传和确认并展示可用状态', async () => {
    const user = userEvent.setup();
    const requests: string[] = [];
    let intentBody: Record<string, unknown> | undefined;
    server.use(
      http.post(/\/api\/v1\/attachments\/upload-intents$/, async ({ request }) => {
        requests.push('intent');
        intentBody = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json(
          {
            id: 'attachment-1',
            orgId: 'org-1',
            fileName: '规格书.pdf',
            contentType: 'application/pdf',
            sizeBytes: 3,
            sha256: 'a'.repeat(64),
            uploadStatus: 'PENDING',
            scanStatus: 'PENDING',
            version: 1,
            createdBy: 'user-1',
            createdAt: '2026-12-13T00:00:00Z',
            completedAt: null,
            uploadUrl: 'http://storage.test/upload?signature=redacted',
            uploadExpiresAt: '2026-12-13T00:05:00Z',
          },
          { status: 201 },
        );
      }),
      http.put('http://storage.test/upload', () => {
        requests.push('upload');
        return new HttpResponse(null, { status: 200 });
      }),
      http.post(/\/api\/v1\/attachments\/attachment-1\/complete$/, () => {
        requests.push('complete');
        return HttpResponse.json({
          id: 'attachment-1',
          orgId: 'org-1',
          fileName: '规格书.pdf',
          contentType: 'application/pdf',
          sizeBytes: 3,
          sha256: 'a'.repeat(64),
          uploadStatus: 'CLEAN',
          scanStatus: 'CLEAN',
          version: 2,
          createdBy: 'user-1',
          createdAt: '2026-12-13T00:00:00Z',
          completedAt: '2026-12-13T00:01:00Z',
          uploadUrl: null,
          uploadExpiresAt: null,
        });
      }),
    );

    render(<AttachmentUploader orgId="org-1" />);
    await user.upload(
      screen.getByLabelText('选择附件'),
      new File(['pdf'], '规格书.pdf', { type: 'application/pdf' }),
    );

    expect(await screen.findByText('规格书.pdf 已上传')).toBeInTheDocument();
    expect(screen.getByText('application/pdf / 3 字节')).toBeInTheDocument();
    expect(screen.getByText(/CLEAN \/ CLEAN/)).toBeInTheDocument();
    expect(screen.getByText(new RegExp(`SHA-256 ${'a'.repeat(64)}$`))).toBeInTheDocument();
    expect(requests).toEqual(['intent', 'upload', 'complete']);
    expect(intentBody).toMatchObject({
      fileName: '规格书.pdf',
      contentType: 'application/pdf',
      sizeBytes: 3,
      orgId: 'org-1',
    });
    expect(intentBody?.sha256).toMatch(/^[a-f0-9]{64}$/);
  });

  it('服务端拒绝时展示 Problem Details 并退出加载状态', async () => {
    const user = userEvent.setup();
    server.use(
      http.post(/\/api\/v1\/attachments\/upload-intents$/, () =>
        HttpResponse.json(
          {
            type: 'about:blank',
            title: '附件校验失败',
            status: 422,
            code: 'ATTACHMENT_TYPE_NOT_ALLOWED',
            detail: '不允许上传该文件类型。',
            traceId: 'upload-trace',
          },
          { status: 422, headers: { 'Content-Type': 'application/problem+json' } },
        ),
      ),
    );

    render(<AttachmentUploader orgId="org-1" />);
    await user.upload(
      screen.getByLabelText('选择附件'),
      new File(['html'], 'unsafe.html', { type: 'text/html' }),
    );

    expect(await screen.findByText('ATTACHMENT_TYPE_NOT_ALLOWED')).toBeInTheDocument();
    expect(screen.getByText('upload-trace')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /选择文件并上传/ })).toBeEnabled();
  });

  it('上传进行中忽略第二个文件事件', async () => {
    const user = userEvent.setup();
    let intentCalls = 0;
    let resolveIntent: (response: Response) => void = () => undefined;
    const intentGate = new Promise<Response>((resolve) => {
      resolveIntent = resolve;
    });
    server.use(
      http.post(/\/api\/v1\/attachments\/upload-intents$/, async () => {
        intentCalls += 1;
        return intentGate;
      }),
    );

    render(<AttachmentUploader orgId="org-1" />);
    const input = screen.getByLabelText('选择附件');
    const first = user.upload(input, new File(['one'], 'one.pdf', { type: 'application/pdf' }));
    await waitFor(() => expect(intentCalls).toBe(1));
    const second = user.upload(input, new File(['two'], 'two.pdf', { type: 'application/pdf' }));
    await second;
    expect(intentCalls).toBe(1);
    resolveIntent(
      HttpResponse.json(
        {
          id: 'attachment-1',
          uploadUrl: null,
        },
        { status: 201 },
      ),
    );
    await first;
  });

  it('文件哈希失败时不创建上传意图并允许重新选择', async () => {
    const user = userEvent.setup();
    const file = new File(['pdf'], 'broken.pdf', { type: 'application/pdf' });
    Object.defineProperty(file, 'arrayBuffer', {
      configurable: true,
      value: vi.fn().mockRejectedValue(new Error('文件读取失败')),
    });

    render(<AttachmentUploader orgId="org-1" />);
    await user.upload(screen.getByLabelText('选择附件'), file);

    expect(await screen.findByText('文件处理失败')).toBeInTheDocument();
    expect(screen.getByText('文件读取失败')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /选择文件并上传/ })).toBeEnabled();
  });

  it('直传失败时不调用完成确认，修正网络后可重试', async () => {
    const user = userEvent.setup();
    let uploadCalls = 0;
    let completeCalls = 0;
    server.use(
      http.post(/\/api\/v1\/attachments\/upload-intents$/, () =>
        HttpResponse.json(
          {
            id: 'attachment-retry',
            orgId: 'org-1',
            fileName: 'retry.pdf',
            contentType: 'application/pdf',
            sizeBytes: 3,
            sha256: 'b'.repeat(64),
            uploadStatus: 'PENDING',
            scanStatus: 'PENDING',
            version: 1,
            createdBy: 'user-1',
            createdAt: '2026-12-13T00:00:00Z',
            completedAt: null,
            uploadUrl: 'http://storage.test/upload?signature=retry',
            uploadExpiresAt: '2026-12-13T00:05:00Z',
          },
          { status: 201 },
        ),
      ),
      http.put('http://storage.test/upload', () => {
        uploadCalls += 1;
        return new HttpResponse(null, { status: uploadCalls === 1 ? 503 : 200 });
      }),
      http.post(/\/api\/v1\/attachments\/attachment-retry\/complete$/, () => {
        completeCalls += 1;
        return HttpResponse.json({
          id: 'attachment-retry',
          orgId: 'org-1',
          fileName: 'retry.pdf',
          contentType: 'application/pdf',
          sizeBytes: 3,
          sha256: 'b'.repeat(64),
          uploadStatus: 'CLEAN',
          scanStatus: 'CLEAN',
          version: 2,
          createdBy: 'user-1',
          createdAt: '2026-12-13T00:00:00Z',
          completedAt: '2026-12-13T00:01:00Z',
          uploadUrl: null,
          uploadExpiresAt: null,
        });
      }),
    );

    render(<AttachmentUploader orgId="org-1" />);
    const file = new File(['pdf'], 'retry.pdf', { type: 'application/pdf' });
    await user.upload(screen.getByLabelText('选择附件'), file);

    expect(await screen.findByText('ATTACHMENT_UPLOAD_FAILED')).toBeInTheDocument();
    expect(completeCalls).toBe(0);
    expect(screen.getByRole('button', { name: /选择文件并上传/ })).toBeEnabled();

    await user.upload(screen.getByLabelText('选择附件'), file);

    expect(await screen.findByText('retry.pdf 已上传')).toBeInTheDocument();
    expect(uploadCalls).toBe(2);
    expect(completeCalls).toBe(1);
  });
});
