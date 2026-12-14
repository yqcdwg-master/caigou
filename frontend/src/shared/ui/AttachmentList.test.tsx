import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { meFixture } from '../../test/fixtures/me';
import { server } from '../../test/mocks/server';
import { resetMockSession, setMockSession } from '../../test/mocks/oidc';
import type { Attachment } from '../api/attachments';
import { AttachmentList } from './AttachmentList';

vi.mock('../../app/auth/AuthProvider', () => import('../../test/mocks/oidc'));

const attachment: Attachment = {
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
};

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
    allowedActions: ['attachment:download'],
  });
});

afterEach(() => {
  server.resetHandlers();
});

afterAll(() => {
  server.close();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe('AttachmentList', () => {
  it('展示元数据并在授权后触发短期地址下载', async () => {
    const user = userEvent.setup();
    let requestBody: Record<string, unknown> | undefined;
    server.use(
      http.post(
        /\/api\/v1\/attachments\/attachment-1\/download-url$/,
        async ({ request }) => {
          requestBody = (await request.json()) as Record<string, unknown>;
          return HttpResponse.json({
            downloadUrl: 'https://storage.test/download/file.pdf',
            expiresAt: '2026-12-13T00:05:00Z',
            fileName: '规格书.pdf',
            contentType: 'application/pdf',
            sha256: 'a'.repeat(64),
          });
        },
      ),
    );
    const click = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => undefined);

    render(
      <AttachmentList
        attachments={[attachment]}
        subject={{ type: 'purchase_request', id: 'subject-1' }}
      />,
    );

    expect(screen.getByText('规格书.pdf')).toBeInTheDocument();
    expect(screen.getAllByText('可用')).toHaveLength(2);
    await user.click(screen.getByRole('button', { name: '下载 规格书.pdf' }));

    await waitFor(() => expect(click).toHaveBeenCalledOnce());
    expect(requestBody).toEqual({
      subjectType: 'purchase_request',
      subjectId: 'subject-1',
    });
  });

  it('无 attachment:download 时隐藏下载操作', () => {
    setMockSession({ isAuthenticated: true, principal: meFixture, allowedActions: [] });

    render(<AttachmentList attachments={[attachment]} />);

    expect(screen.queryByRole('button', { name: /下载/ })).not.toBeInTheDocument();
  });

  it('下载被拒绝时展示错误并调用回调', async () => {
    const user = userEvent.setup();
    const onDownloadError = vi.fn();
    server.use(
      http.post(/\/api\/v1\/attachments\/attachment-1\/download-url$/, () =>
        HttpResponse.json(
          {
            type: 'about:blank',
            title: '附件不可用',
            status: 409,
            code: 'ATTACHMENT_REVOKED',
            detail: '该附件已被撤销。',
            traceId: 'download-trace',
          },
          { status: 409, headers: { 'Content-Type': 'application/problem+json' } },
        ),
      ),
    );

    render(
      <AttachmentList attachments={[attachment]} onDownloadError={onDownloadError} />,
    );
    await user.click(screen.getByRole('button', { name: '下载 规格书.pdf' }));

    expect(await screen.findByText('ATTACHMENT_REVOKED')).toBeInTheDocument();
    expect(onDownloadError).toHaveBeenCalledWith(
      expect.objectContaining({ code: 'ATTACHMENT_REVOKED' }),
    );
  });
});
