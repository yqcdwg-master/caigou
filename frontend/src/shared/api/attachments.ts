import { apiRequest, createTraceId } from './client';
import type { ApiError } from './types';

export interface Attachment {
  id: string;
  orgId: string;
  fileName: string;
  contentType: string;
  sizeBytes: number;
  sha256: string;
  uploadStatus: string;
  scanStatus: string;
  version: number;
  createdBy: string | null;
  createdAt: string;
  completedAt: string | null;
  uploadUrl: string | null;
  uploadExpiresAt: string | null;
}

export interface UploadIntentInput {
  fileName: string;
  contentType: string;
  sizeBytes: number;
  sha256: string;
  orgId: string | null;
}

export interface DownloadUrlInput {
  subjectType?: string;
  subjectId?: string;
}

export interface DownloadAuthorization {
  downloadUrl: string;
  expiresAt: string;
  fileName: string;
  contentType: string;
  sha256: string;
}

export function createUploadIntent(input: UploadIntentInput): Promise<Attachment> {
  return apiRequest<Attachment>('/attachments/upload-intents', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  });
}

export function completeUpload(attachmentId: string): Promise<Attachment> {
  return apiRequest<Attachment>(`/attachments/${attachmentId}/complete`, {
    method: 'POST',
  });
}

export function getAttachment(attachmentId: string): Promise<Attachment> {
  return apiRequest<Attachment>(`/attachments/${attachmentId}`);
}

export function createDownloadUrl(
  attachmentId: string,
  input: DownloadUrlInput = {},
): Promise<DownloadAuthorization> {
  return apiRequest<DownloadAuthorization>(
    `/attachments/${attachmentId}/download-url`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(input),
    },
  );
}

/** 浏览器计算 SHA-256，十六进制结果与服务端上传意图字段一致。 */
export async function sha256File(file: File): Promise<string> {
  if (!globalThis.crypto?.subtle) {
    throw new Error('当前浏览器不支持文件哈希计算。');
  }
  const data =
    typeof file.arrayBuffer === 'function'
      ? await file.arrayBuffer()
      : await new Promise<ArrayBuffer>((resolve, reject) => {
          const reader = new FileReader();
          reader.addEventListener('load', () => {
            if (reader.result instanceof ArrayBuffer) {
              resolve(reader.result);
              return;
            }
            reject(new Error('无法读取文件内容。'));
          });
          reader.addEventListener('error', () => reject(new Error('无法读取文件内容。')));
          reader.readAsArrayBuffer(file);
        });
  const digest = await globalThis.crypto.subtle.digest('SHA-256', data);
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join(
    '',
  );
}

/**
 * 对象存储签名 URL 不接受业务 API Bearer token。
 * 失败响应不记录或回显带签名的完整 URL。
 */
export async function uploadFileToSignedUrl(
  uploadUrl: string,
  file: File,
  contentType: string,
): Promise<void> {
  let response: Response;
  try {
    response = await fetch(uploadUrl, {
      method: 'PUT',
      headers: { 'Content-Type': contentType },
      body: file,
    });
  } catch (cause) {
    throw storageError(createTraceId(), '无法连接附件存储。', cause);
  }

  if (!response.ok) {
    throw storageError(
      createTraceId(),
      `对象存储返回 HTTP ${response.status}，请稍后重试。`,
    );
  }
}

export function triggerBrowserDownload(url: string, fileName: string): void {
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = fileName;
  anchor.rel = 'noopener';
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
}

function storageError(traceId: string, detail: string, cause?: unknown): ApiError {
  return {
    kind: 'problem',
    status: 0,
    code: 'ATTACHMENT_UPLOAD_FAILED',
    title: '附件上传失败',
    detail,
    traceId,
    cause,
  };
}
