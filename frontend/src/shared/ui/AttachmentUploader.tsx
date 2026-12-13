import { Alert, Button, Space, Tag, Typography } from 'antd';
import { useRef, useState } from 'react';
import type { ChangeEvent } from 'react';
import {
  completeUpload,
  createUploadIntent,
  sha256File,
  uploadFileToSignedUrl,
} from '../api/attachments';
import type { Attachment } from '../api/attachments';
import { isApiError } from '../api/types';
import type { ApiError } from '../api/types';
import { useSession } from '../../app/auth/AuthProvider';
import { isActionAllowed } from '../permissions/allowedActions';
import { ProblemAlert } from './ProblemAlert';

export type AttachmentUploadStage =
  | 'idle'
  | 'hashing'
  | 'intent'
  | 'uploading'
  | 'confirming'
  | 'complete'
  | 'error';

export interface AttachmentUploaderProps {
  orgId?: string;
  disabled?: boolean;
  onCompleted?: (attachment: Attachment) => void;
}

const STAGE_TEXT: Record<AttachmentUploadStage, string> = {
  idle: '选择文件后开始上传',
  hashing: '正在计算文件哈希…',
  intent: '正在创建上传意图…',
  uploading: '正在上传文件…',
  confirming: '正在校验文件…',
  complete: '附件已可用',
  error: '上传失败',
};

function localError(title: string, detail: string): ApiError {
  return {
    kind: 'problem',
    status: 0,
    code: 'ATTACHMENT_LOCAL_ERROR',
    title,
    detail,
    traceId: `local-${Date.now().toString(16)}`,
  };
}

function statusText(stage: AttachmentUploadStage): string {
  return STAGE_TEXT[stage];
}

export function AttachmentUploader({
  orgId,
  disabled = false,
  onCompleted,
}: AttachmentUploaderProps) {
  const { allowedActions } = useSession();
  const inputRef = useRef<HTMLInputElement>(null);
  const submittingRef = useRef(false);
  const [stage, setStage] = useState<AttachmentUploadStage>('idle');
  const [submitting, setSubmitting] = useState(false);
  const [fileName, setFileName] = useState('');
  const [fileDetails, setFileDetails] = useState<{
    contentType: string;
    sizeBytes: number;
  } | null>(null);
  const [attachment, setAttachment] = useState<Attachment | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  if (!isActionAllowed(allowedActions, 'attachment:create')) {
    return null;
  }

  const busy = submitting;

  async function handleFileChange(event: ChangeEvent<HTMLInputElement>): Promise<void> {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file || submittingRef.current) {
      return;
    }

    submittingRef.current = true;
    setSubmitting(true);
    setFileName(file.name);
    setFileDetails({
      contentType: file.type || '未知类型',
      sizeBytes: file.size,
    });
    setAttachment(null);
    setError(null);
    setStage('hashing');

    try {
      const sha256 = await sha256File(file);
      setStage('intent');
      const created = await createUploadIntent({
        fileName: file.name,
        contentType: file.type || 'application/octet-stream',
        sizeBytes: file.size,
        sha256,
        orgId: orgId ?? null,
      });
      if (!created.uploadUrl) {
        throw localError('上传地址缺失', '服务端未返回可用的短期上传地址。');
      }

      setStage('uploading');
      await uploadFileToSignedUrl(
        created.uploadUrl,
        file,
        file.type || 'application/octet-stream',
      );
      setStage('confirming');
      const completed = await completeUpload(created.id);
      setAttachment(completed);
      setStage('complete');
      onCompleted?.(completed);
    } catch (cause) {
      setError(
        isApiError(cause)
          ? cause
          : localError(
              '文件处理失败',
              cause instanceof Error ? cause.message : '发生未知错误，请重试。',
            ),
      );
      setStage('error');
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  }

  return (
    <section aria-labelledby="attachment-uploader-title">
      <Space orientation="vertical" size={12} style={{ width: '100%' }}>
        <div>
          <Typography.Title id="attachment-uploader-title" level={5} style={{ margin: 0 }}>
            上传附件
          </Typography.Title>
          <Typography.Paragraph type="secondary" style={{ marginBottom: 0 }}>
            文件会上传到受保护的附件存储，完成类型、大小和哈希校验后才可用。
          </Typography.Paragraph>
        </div>
        <input
          ref={inputRef}
          aria-label="选择附件"
          type="file"
          hidden
          disabled={disabled || busy}
          onChange={(event) => void handleFileChange(event)}
        />
        <Space wrap>
          <Button
            type="primary"
            disabled={disabled || busy}
            loading={busy}
            onClick={() => inputRef.current?.click()}
          >
            选择文件并上传
          </Button>
          {fileName ? <Typography.Text>{fileName}</Typography.Text> : null}
          {fileDetails ? (
            <Typography.Text type="secondary">
              {fileDetails.contentType} / {fileDetails.sizeBytes} 字节
            </Typography.Text>
          ) : null}
          <Tag color={stage === 'error' ? 'error' : stage === 'complete' ? 'success' : 'processing'}>
            {statusText(stage)}
          </Tag>
        </Space>
        {attachment ? (
          <Alert
            type="success"
            showIcon
            title={`${attachment.fileName} 已上传`}
            description={`${attachment.uploadStatus} / ${attachment.scanStatus}，大小 ${attachment.sizeBytes} 字节，SHA-256 ${attachment.sha256}`}
          />
        ) : null}
        {error ? <ProblemAlert error={error} /> : null}
      </Space>
    </section>
  );
}
