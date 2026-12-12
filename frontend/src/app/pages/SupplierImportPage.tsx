import { Alert, Card, Descriptions, Input, Space, Table, Typography } from 'antd';
import type { ChangeEvent } from 'react';
import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import {
  importSuppliers,
  parseInvalidRows,
} from '../../shared/api/suppliers';
import type {
  SupplierImportRequestBody,
  SupplierImportResult,
  SupplierImportSupplierInput,
} from '../../shared/api/suppliers';
import type { ApiError } from '../../shared/api/types';
import { ActionButton } from '../../shared/ui/ActionButton';
import { ProblemAlert } from '../../shared/ui/ProblemAlert';
import { useSession } from '../auth/AuthProvider';

const MAX_FILE_BYTES = 10 * 1024 * 1024;

interface RowErrorEntry {
  key: string;
  rowNumber: number;
  externalId: string | null;
  field: string;
  message: string;
  code: string;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function toRowErrorEntries(error: ApiError | null): RowErrorEntry[] {
  if (!error || error.code !== 'VALIDATION_FAILED') {
    return [];
  }
  return parseInvalidRows(error.details).flatMap((row) => {
    if (row.errors.length === 0) {
      return [
        {
          key: `${row.index}-empty`,
          rowNumber: row.index + 1,
          externalId: row.externalId,
          field: '—',
          message: '该行存在校验错误',
          code: '—',
        },
      ];
    }
    return row.errors.map((rowError, errorIndex) => ({
      key: `${row.index}-${errorIndex}-${rowError.field}`,
      rowNumber: row.index + 1,
      externalId: row.externalId,
      field: rowError.field,
      message: rowError.message,
      code: rowError.code ?? '—',
    }));
  });
}

/** 供应商 JSON 名单导入页：整批校验失败时不显示部分成功。 */
export function SupplierImportPage() {
  const { allowedActions } = useSession();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [text, setText] = useState('');
  const [fileName, setFileName] = useState('');
  const [localError, setLocalError] = useState<string | null>(null);
  const [result, setResult] = useState<SupplierImportResult | null>(null);

  const importMutation = useMutation<
    SupplierImportResult,
    ApiError,
    SupplierImportRequestBody
  >({
    mutationFn: importSuppliers,
    onSuccess: (data) => {
      setResult(data);
      void queryClient.invalidateQueries({ queryKey: ['suppliers'] });
    },
  });

  async function handleFileChange(event: ChangeEvent<HTMLInputElement>): Promise<void> {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) {
      return;
    }
    if (!file.name.toLowerCase().endsWith('.json')) {
      setLocalError('仅支持 .json 文件。');
      return;
    }
    if (file.size > MAX_FILE_BYTES) {
      setLocalError('文件不能超过 10 MB。');
      return;
    }
    try {
      const content = await file.text();
      setText(content);
      setFileName(file.name);
      setLocalError(null);
      setResult(null);
      importMutation.reset();
    } catch {
      setLocalError('文件读取失败，请重试。');
    }
  }

  function handleSubmit(): void {
    setResult(null);
    let parsed: unknown;
    try {
      parsed = JSON.parse(text);
    } catch {
      setLocalError('JSON 无法解析，请检查文件或粘贴内容。');
      return;
    }
    if (!isRecord(parsed)) {
      setLocalError('JSON 顶层必须是对象，包含 syncedAt 与 suppliers。');
      return;
    }
    const syncedAt = typeof parsed.syncedAt === 'string' ? parsed.syncedAt.trim() : '';
    if (syncedAt === '') {
      setLocalError('缺少 syncedAt 快照时间。');
      return;
    }
    if (!Array.isArray(parsed.suppliers) || parsed.suppliers.length === 0) {
      setLocalError('suppliers 不能为空。');
      return;
    }
    setLocalError(null);
    importMutation.mutate({
      syncedAt,
      suppliers: parsed.suppliers as SupplierImportSupplierInput[],
    });
  }

  const submitError = importMutation.error;
  const rowErrors = toRowErrorEntries(submitError);
  const isStructuralError =
    submitError !== undefined && submitError !== null && submitError.status === 422;

  return (
    <div>
      <Typography.Title level={3}>导入供应商</Typography.Title>
      <Typography.Paragraph type="secondary">
        选择外部系统导出的 JSON 名单，或粘贴 JSON 内容。结构校验由服务端执行；
        任一行存在错误时整批不会写入。
      </Typography.Paragraph>

      <Card>
        <Space orientation="vertical" size={16} style={{ width: '100%' }}>
          <Space wrap>
            <input
              aria-label="选择 JSON 文件"
              type="file"
              accept=".json,application/json"
              onChange={(event) => void handleFileChange(event)}
            />
            {fileName ? (
              <Typography.Text type="secondary">已选择：{fileName}</Typography.Text>
            ) : null}
          </Space>

          <Input.TextArea
            aria-label="粘贴 JSON"
            placeholder="粘贴 JSON 名单内容"
            rows={10}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />

          {localError ? <Alert type="warning" showIcon title={localError} /> : null}

          <Space>
            <ActionButton
              action="supplier:import"
              allowedActions={allowedActions}
              type="primary"
              loading={importMutation.isPending}
              onClick={handleSubmit}
            >
              开始导入
            </ActionButton>
            <ActionButton
              action="supplier:read"
              allowedActions={allowedActions}
              onClick={() => navigate('/base/suppliers')}
            >
              返回供应商列表
            </ActionButton>
          </Space>

          {submitError ? <ProblemAlert error={submitError} /> : null}

          {isStructuralError ? (
            <>
              <Alert
                type="error"
                showIcon
                title="整批未写入，请修正后重新导入"
                description="服务端在写入事务之前完成结构校验，本次没有保存任何供应商或联系人。"
              />
              <Table<RowErrorEntry>
                rowKey="key"
                size="small"
                pagination={false}
                dataSource={rowErrors}
                locale={{ emptyText: '没有可展示的逐行错误' }}
                columns={[
                  { title: '行号', dataIndex: 'rowNumber', key: 'rowNumber' },
                  {
                    title: '外部 ID',
                    dataIndex: 'externalId',
                    key: 'externalId',
                    render: (value: string | null) => value ?? '—',
                  },
                  { title: '字段', dataIndex: 'field', key: 'field' },
                  { title: '原因', dataIndex: 'message', key: 'message' },
                  { title: '代码', dataIndex: 'code', key: 'code' },
                ]}
              />
            </>
          ) : null}

          {result ? (
            <Alert
              type="success"
              showIcon
              title="导入完成"
              description={
                <Descriptions size="small" column={1}>
                  <Descriptions.Item label="批次 ID">{result.batchId}</Descriptions.Item>
                  <Descriptions.Item label="新增">{result.imported}</Descriptions.Item>
                  <Descriptions.Item label="更新">{result.updated}</Descriptions.Item>
                  <Descriptions.Item label="跳过陈旧快照">
                    {result.skippedStale}
                  </Descriptions.Item>
                  <Descriptions.Item label="警告">
                    {result.warnings.length === 0 ? (
                      '无'
                    ) : (
                      <ul style={{ margin: 0, paddingInlineStart: 20 }}>
                        {result.warnings.map((warning) => (
                          <li key={warning}>{warning}</li>
                        ))}
                      </ul>
                    )}
                  </Descriptions.Item>
                </Descriptions>
              }
            />
          ) : null}
        </Space>
      </Card>
    </div>
  );
}
