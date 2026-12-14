import { Button, Space, Table, Tag, Typography } from 'antd';
import type { TableProps } from 'antd';
import { useState } from 'react';
import {
  createDownloadUrl,
  triggerBrowserDownload,
} from '../api/attachments';
import type { Attachment } from '../api/attachments';
import { isApiError } from '../api/types';
import type { ApiError } from '../api/types';
import { useSession } from '../../app/auth/AuthProvider';
import { isActionAllowed } from '../permissions/allowedActions';
import { ProblemAlert } from './ProblemAlert';

export interface AttachmentListProps {
  attachments: readonly Attachment[];
  subject?: { type: string; id: string };
  onDownloadError?: (error: ApiError) => void;
}

const STATUS_TEXT: Record<string, string> = {
  PENDING: '等待上传',
  UPLOADED: '已上传',
  CLEAN: '可用',
  INFECTED: '已隔离',
  REJECTED: '已拒绝',
  REVOKED: '已撤销',
};

function statusLabel(status: string): string {
  return STATUS_TEXT[status] ?? status;
}

function statusColor(status: string): string {
  if (status === 'CLEAN') {
    return 'success';
  }
  if (status === 'INFECTED' || status === 'REJECTED') {
    return 'error';
  }
  if (status === 'REVOKED') {
    return 'default';
  }
  return 'processing';
}

function displayError(cause: unknown): ApiError {
  if (isApiError(cause)) {
    return cause;
  }
  return {
    kind: 'problem',
    status: 0,
    code: 'ATTACHMENT_DOWNLOAD_FAILED',
    title: '附件下载失败',
    detail: cause instanceof Error ? cause.message : '发生未知错误，请重试。',
    traceId: `local-${Date.now().toString(16)}`,
  };
}

export function AttachmentList({
  attachments,
  subject,
  onDownloadError,
}: AttachmentListProps) {
  const { allowedActions } = useSession();
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const canDownload = isActionAllowed(allowedActions, 'attachment:download');

  async function handleDownload(attachment: Attachment): Promise<void> {
    if (downloadingId !== null) {
      return;
    }
    setDownloadingId(attachment.id);
    setError(null);
    try {
      const authorization = await createDownloadUrl(attachment.id, {
        subjectType: subject?.type,
        subjectId: subject?.id,
      });
      triggerBrowserDownload(authorization.downloadUrl, authorization.fileName);
    } catch (cause) {
      const nextError = displayError(cause);
      setError(nextError);
      onDownloadError?.(nextError);
    } finally {
      setDownloadingId(null);
    }
  }

  const columns: TableProps<Attachment>['columns'] = [
    {
      title: '文件名',
      dataIndex: 'fileName',
      key: 'fileName',
    },
    {
      title: '大小',
      dataIndex: 'sizeBytes',
      key: 'sizeBytes',
      render: (size: number) => `${size} 字节`,
    },
    {
      title: '上传状态',
      dataIndex: 'uploadStatus',
      key: 'uploadStatus',
      render: (status: string) => <Tag>{statusLabel(status)}</Tag>,
    },
    {
      title: '扫描状态',
      dataIndex: 'scanStatus',
      key: 'scanStatus',
      render: (status: string) => <Tag color={statusColor(status)}>{statusLabel(status)}</Tag>,
    },
    {
      title: '创建时间',
      dataIndex: 'createdAt',
      key: 'createdAt',
    },
  ];

  if (canDownload) {
    columns.push({
      title: '操作',
      key: 'actions',
      render: (_value, attachment) => (
        <Button
          type="link"
          aria-label={`下载 ${attachment.fileName}`}
          disabled={downloadingId !== null}
          loading={downloadingId === attachment.id}
          onClick={() => void handleDownload(attachment)}
        >
          下载
        </Button>
      ),
    });
  }

  return (
    <Space orientation="vertical" size={12} style={{ width: '100%' }}>
      <Typography.Title level={5} style={{ margin: 0 }}>
        附件列表
      </Typography.Title>
      {error ? <ProblemAlert error={error} /> : null}
      <Table<Attachment>
        rowKey="id"
        columns={columns}
        dataSource={[...attachments]}
        pagination={false}
        locale={{ emptyText: '暂无附件' }}
      />
    </Space>
  );
}
