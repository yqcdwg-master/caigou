import {
  Button,
  Card,
  Descriptions,
  Drawer,
  Input,
  Space,
  Table,
  Tag,
  Typography,
} from 'antd';
import type { TableProps } from 'antd';
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import {
  exportAuditEvents,
  listAuditEvents,
  triggerCsvDownload,
} from '../../shared/api/auditEvents';
import type {
  AuditEvent,
  AuditEventList,
  AuditEventQuery,
} from '../../shared/api/auditEvents';
import { isApiError } from '../../shared/api/types';
import type { ApiError } from '../../shared/api/types';
import { ActionButton } from '../../shared/ui/ActionButton';
import { ProblemAlert } from '../../shared/ui/ProblemAlert';
import { useSession } from '../auth/AuthProvider';

interface AuditFormValues {
  aggregateType: string;
  aggregateId: string;
  actorId: string;
  action: string;
  occurredFrom: string;
  occurredTo: string;
}

const EMPTY_FORM: AuditFormValues = {
  aggregateType: '',
  aggregateId: '',
  actorId: '',
  action: '',
  occurredFrom: '',
  occurredTo: '',
};

const AUDIT_LIST_STALE_TIME_MS = 30_000;

function formToQuery(values: AuditFormValues): AuditEventQuery {
  const query: AuditEventQuery = {};
  if (values.aggregateType.trim()) {
    query.aggregateType = values.aggregateType.trim();
  }
  if (values.aggregateId.trim()) {
    query.aggregateId = values.aggregateId.trim();
  }
  if (values.actorId.trim()) {
    query.actorId = values.actorId.trim();
  }
  if (values.action.trim()) {
    query.action = values.action.trim();
  }
  if (values.occurredFrom) {
    query.occurredFrom = new Date(values.occurredFrom).toISOString();
  }
  if (values.occurredTo) {
    query.occurredTo = new Date(values.occurredTo).toISOString();
  }
  return query;
}

function jsonSummary(value: Record<string, unknown> | null): string {
  if (value === null) {
    return '—';
  }
  const text = JSON.stringify(value);
  return text.length > 100 ? `${text.slice(0, 100)}…` : text;
}

function unknownError(cause: unknown): ApiError {
  if (isApiError(cause)) {
    return cause;
  }
  return {
    kind: 'problem',
    status: 0,
    code: 'AUDIT_EXPORT_FAILED',
    title: '审计导出失败',
    detail: cause instanceof Error ? cause.message : '发生未知错误，请重试。',
    traceId: `local-${Date.now().toString(16)}`,
  };
}

export function AuditEventsPage() {
  const { allowedActions } = useSession();
  const queryClient = useQueryClient();
  const [form, setForm] = useState<AuditFormValues>({ ...EMPTY_FORM });
  const [applied, setApplied] = useState<AuditEventQuery>({});
  const [cursor, setCursor] = useState<string | null>(null);
  const [cursorHistory, setCursorHistory] = useState<Array<string | null>>([]);
  const [detail, setDetail] = useState<AuditEvent | null>(null);
  const [pageError, setPageError] = useState<ApiError | null>(null);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<ApiError | null>(null);
  const handledCursorError = useRef<ApiError | null>(null);

  const query = useQuery<AuditEventList, ApiError>({
    queryKey: ['audit-events', applied, cursor],
    placeholderData: keepPreviousData,
    staleTime: AUDIT_LIST_STALE_TIME_MS,
    queryFn: () =>
      listAuditEvents({
        ...applied,
        cursor: cursor ?? undefined,
      }),
  });

  const previousCursor = cursorHistory.at(-1) ?? null;
  const fallbackPage =
    query.isError
      ? queryClient.getQueryData<AuditEventList>([
          'audit-events',
          applied,
          previousCursor,
        ])
      : undefined;
  const visiblePage = query.data ?? fallbackPage;
  const visibleError = pageError ?? (query.isError ? query.error : null);

  useEffect(() => {
    if (
      !query.isError ||
      !query.error ||
      cursor === null ||
      cursorHistory.length === 0 ||
      handledCursorError.current === query.error
    ) {
      return;
    }
    handledCursorError.current = query.error;
    setPageError(query.error);
    setCursor(cursorHistory[cursorHistory.length - 1]);
    setCursorHistory((history) => history.slice(0, -1));
  }, [cursor, cursorHistory, query.error, query.isError]);

  function applyFilters(): void {
    handledCursorError.current = null;
    setPageError(null);
    setApplied(formToQuery(form));
    setCursor(null);
    setCursorHistory([]);
  }

  function resetFilters(): void {
    handledCursorError.current = null;
    setPageError(null);
    setForm({ ...EMPTY_FORM });
    setApplied({});
    setCursor(null);
    setCursorHistory([]);
  }

  function updateForm<Key extends keyof AuditFormValues>(
    key: Key,
    value: AuditFormValues[Key],
  ): void {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function nextPage(): void {
    const nextCursor = query.data?.page.nextCursor;
    if (!nextCursor) {
      return;
    }
    handledCursorError.current = null;
    setPageError(null);
    setCursorHistory((history) => [...history, cursor]);
    setCursor(nextCursor);
  }

  function previousPage(): void {
    if (cursorHistory.length === 0) {
      return;
    }
    handledCursorError.current = null;
    setPageError(null);
    setCursor(cursorHistory[cursorHistory.length - 1]);
    setCursorHistory((history) => history.slice(0, -1));
  }

  async function handleExport(): Promise<void> {
    setExporting(true);
    setExportError(null);
    try {
      const download = await exportAuditEvents(applied);
      triggerCsvDownload(download.blob, download.fileName);
    } catch (cause) {
      setExportError(unknownError(cause));
    } finally {
      setExporting(false);
    }
  }

  const columns: TableProps<AuditEvent>['columns'] = [
    {
      title: '发生时间',
      dataIndex: 'occurredAt',
      key: 'occurredAt',
      width: 210,
    },
    {
      title: '动作',
      dataIndex: 'action',
      key: 'action',
      render: (action: string) => <Typography.Text code>{action}</Typography.Text>,
    },
    {
      title: '业务对象',
      key: 'aggregate',
      render: (_value, event) => (
        <Typography.Text>
          {event.aggregateType} / {event.aggregateId}
        </Typography.Text>
      ),
    },
    {
      title: '操作人',
      dataIndex: 'actorId',
      key: 'actorId',
      render: (actorId: string | null) => actorId ?? '系统',
    },
    {
      title: '原因',
      dataIndex: 'reason',
      key: 'reason',
      render: (reason: string | null) => reason ?? '—',
    },
    {
      title: '操作',
      key: 'detail',
      render: (_value, event) => (
        <Button type="link" onClick={() => setDetail(event)}>
          查看详情
        </Button>
      ),
    },
  ];

  return (
    <div>
      <Typography.Title level={3}>审计记录</Typography.Title>
      <Typography.Paragraph type="secondary">
        按业务对象、操作人、动作和时间追溯关键变化。查询结果与导出范围均由服务端授权控制。
      </Typography.Paragraph>

      <Card style={{ marginBottom: 16 }}>
        <Space orientation="vertical" size={12} style={{ width: '100%' }}>
          <Space wrap>
            <Input
              aria-label="业务对象类型"
              placeholder="业务对象类型，例如 attachment"
              value={form.aggregateType}
              style={{ width: 240 }}
              onChange={(event) => updateForm('aggregateType', event.target.value)}
            />
            <Input
              aria-label="业务对象 ID"
              placeholder="业务对象 ID"
              value={form.aggregateId}
              style={{ width: 240 }}
              onChange={(event) => updateForm('aggregateId', event.target.value)}
            />
            <Input
              aria-label="操作人 ID"
              placeholder="操作人 ID"
              value={form.actorId}
              style={{ width: 240 }}
              onChange={(event) => updateForm('actorId', event.target.value)}
            />
            <Input
              aria-label="动作"
              placeholder="动作，例如 attachment.revoked"
              value={form.action}
              style={{ width: 240 }}
              onChange={(event) => updateForm('action', event.target.value)}
            />
          </Space>
          <Space wrap>
            <label>
              <Typography.Text>开始时间</Typography.Text>
              <Input
                aria-label="开始时间"
                type="datetime-local"
                value={form.occurredFrom}
                style={{ width: 230, marginInlineStart: 8 }}
                onChange={(event) => updateForm('occurredFrom', event.target.value)}
              />
            </label>
            <label>
              <Typography.Text>结束时间</Typography.Text>
              <Input
                aria-label="结束时间"
                type="datetime-local"
                value={form.occurredTo}
                style={{ width: 230, marginInlineStart: 8 }}
                onChange={(event) => updateForm('occurredTo', event.target.value)}
              />
            </label>
            <Button type="primary" onClick={applyFilters}>
              查询
            </Button>
            <Button onClick={resetFilters}>重置</Button>
            <ActionButton
              action="audit:export"
              allowedActions={allowedActions}
              loading={exporting}
              onClick={() => void handleExport()}
            >
              导出 CSV
            </ActionButton>
          </Space>
        </Space>
      </Card>

      {visibleError ? (
        <div style={{ marginBottom: 16 }}>
          <ProblemAlert error={visibleError} />
        </div>
      ) : null}
      {exportError ? (
        <div style={{ marginBottom: 16 }}>
          <ProblemAlert error={exportError} />
        </div>
      ) : null}

      <Card>
        <Table<AuditEvent>
          rowKey="id"
          columns={columns}
          dataSource={visiblePage?.data ?? []}
          loading={query.isFetching}
          pagination={false}
          locale={{ emptyText: '没有符合条件的审计记录' }}
        />
        <Space style={{ marginTop: 16 }}>
          <Typography.Text>第 {cursorHistory.length + 1} 页</Typography.Text>
          <Button disabled={cursorHistory.length === 0} onClick={previousPage}>
            上一页
          </Button>
          <Button
            disabled={!query.data?.page.nextCursor}
            onClick={nextPage}
          >
            下一页
          </Button>
        </Space>
      </Card>

      <Drawer
        title="审计事件详情"
        size="large"
        open={detail !== null}
        onClose={() => setDetail(null)}
      >
        {detail ? (
          <Space orientation="vertical" size={16} style={{ width: '100%' }}>
            <Descriptions column={1} size="small">
              <Descriptions.Item label="追踪 ID">{detail.traceId}</Descriptions.Item>
              <Descriptions.Item label="动作">{detail.action}</Descriptions.Item>
              <Descriptions.Item label="业务对象">
                {detail.aggregateType} / {detail.aggregateId}
              </Descriptions.Item>
              <Descriptions.Item label="操作人">
                {detail.actorId ?? '系统'}
              </Descriptions.Item>
              <Descriptions.Item label="发生时间">{detail.occurredAt}</Descriptions.Item>
            </Descriptions>
            <div>
              <Typography.Title level={5}>变更前</Typography.Title>
              <pre>{detail.beforeJson ? JSON.stringify(detail.beforeJson, null, 2) : '—'}</pre>
            </div>
            <div>
              <Typography.Title level={5}>变更后</Typography.Title>
              <pre>{detail.afterJson ? JSON.stringify(detail.afterJson, null, 2) : '—'}</pre>
            </div>
            <Tag color="blue">前后值摘要 {jsonSummary(detail.afterJson)}</Tag>
          </Space>
        ) : null}
      </Drawer>
    </div>
  );
}
