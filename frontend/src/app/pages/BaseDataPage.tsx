import {
  Card,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Space,
  Switch,
  Table,
  Tag,
  Typography,
  message,
} from 'antd';
import type { TableProps } from 'antd';
import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  changeBaseDataStatus,
  createBaseData,
  getBaseData,
  listBaseData,
  updateBaseData,
} from '../../shared/api/baseData';
import type {
  BaseDataRecord,
  BaseDataType,
  BaseDataWriteInput,
  GoodsOrService,
} from '../../shared/api/baseData';
import type { ApiError } from '../../shared/api/types';
import { isApiError } from '../../shared/api/types';
import { ActionButton } from '../../shared/ui/ActionButton';
import { ProblemAlert } from '../../shared/ui/ProblemAlert';
import { useSession } from '../auth/AuthProvider';

const DEFAULT_SORT = 'code,asc';
const SORTABLE_FIELDS = new Set(['code', 'name', 'status', 'updatedAt']);

type FieldKey =
  | 'orgId'
  | 'code'
  | 'name'
  | 'goodsOrService'
  | 'precision'
  | 'minorUnit'
  | 'address';

interface FieldSpec {
  key: FieldKey;
  label: string;
  control: 'org' | 'text' | 'select' | 'integer' | 'textarea';
  required?: boolean;
  maxLength?: number;
  min?: number;
  max?: number;
  options?: { value: string; label: string }[];
  immutable?: boolean;
}

interface BaseDataFormValues {
  orgId?: string;
  code?: string;
  name?: string;
  goodsOrService?: GoodsOrService;
  precision?: number | null;
  minorUnit?: number | null;
  address?: string;
}

interface BaseDataPageConfig {
  type: BaseDataType;
  title: string;
  description: string;
  fields: FieldSpec[];
  scoped: boolean;
}

const GOODS_OR_SERVICE_OPTIONS = [
  { value: 'GOODS', label: '货物' },
  { value: 'SERVICE', label: '服务' },
];

const CONFIGS: Record<BaseDataType, BaseDataPageConfig> = {
  categories: {
    type: 'categories',
    title: '采购类别',
    description: '类别编码在组织内唯一且稳定，创建后不可修改；停用不删除历史引用。',
    scoped: true,
    fields: [
      { key: 'orgId', label: '所属组织', control: 'org', required: true, immutable: true },
      { key: 'code', label: '编码', control: 'text', required: true, maxLength: 64, immutable: true },
      { key: 'name', label: '名称', control: 'text', required: true, maxLength: 200 },
      {
        key: 'goodsOrService',
        label: '货物/服务',
        control: 'select',
        required: true,
        options: GOODS_OR_SERVICE_OPTIONS,
      },
    ],
  },
  uoms: {
    type: 'uoms',
    title: '计量单位',
    description: '单位编码全局唯一且稳定；数量精度用于后续明细校验。',
    scoped: false,
    fields: [
      { key: 'code', label: '编码', control: 'text', required: true, maxLength: 32, immutable: true },
      { key: 'name', label: '名称', control: 'text', required: true, maxLength: 100 },
      {
        key: 'precision',
        label: '数量精度',
        control: 'integer',
        required: true,
        min: 0,
        max: 6,
      },
    ],
  },
  currencies: {
    type: 'currencies',
    title: '币种',
    description: '币种使用 ISO 4217 三位大写代码；小数位用于金额展示与校验。',
    scoped: false,
    fields: [
      { key: 'code', label: '编码', control: 'text', required: true, maxLength: 3, immutable: true },
      { key: 'name', label: '名称', control: 'text', required: true, maxLength: 100 },
      { key: 'minorUnit', label: '小数位', control: 'integer', required: true, min: 0, max: 4 },
    ],
  },
  'delivery-locations': {
    type: 'delivery-locations',
    title: '交付地点',
    description: '地点编码在组织内唯一且稳定，创建后不可修改；停用不删除历史引用。',
    scoped: true,
    fields: [
      { key: 'orgId', label: '所属组织', control: 'org', required: true, immutable: true },
      { key: 'code', label: '编码', control: 'text', required: true, maxLength: 64, immutable: true },
      { key: 'name', label: '名称', control: 'text', required: true, maxLength: 200 },
      { key: 'address', label: '地址', control: 'textarea', required: true, maxLength: 500 },
    ],
  },
};

function sortOrderFor(sort: string, field: string): 'ascend' | 'descend' | null {
  const [activeField, direction] = sort.split(',');
  if (activeField !== field) {
    return null;
  }
  return direction === 'desc' ? 'descend' : 'ascend';
}

function toFormValues(record: BaseDataRecord | null): BaseDataFormValues {
  if (!record) {
    return {};
  }
  return {
    orgId: record.orgId,
    code: record.code,
    name: record.name,
    goodsOrService: record.goodsOrService,
    precision: record.precision,
    minorUnit: record.minorUnit,
    address: record.address,
  };
}

function toCreateBody(config: BaseDataPageConfig, values: BaseDataFormValues): BaseDataWriteInput {
  const body: BaseDataWriteInput = {
    code: values.code?.trim() ?? '',
    name: values.name?.trim() ?? '',
  };
  if (config.scoped) {
    body.orgId = values.orgId;
  }
  if (config.type === 'categories') {
    body.goodsOrService = values.goodsOrService;
  } else if (config.type === 'uoms') {
    body.precision = values.precision ?? undefined;
  } else if (config.type === 'currencies') {
    body.minorUnit = values.minorUnit ?? undefined;
  } else {
    body.address = values.address?.trim();
  }
  return body;
}

/** 编辑只提交可改字段；编码与组织创建后不可改。 */
function toUpdateBody(config: BaseDataPageConfig, values: BaseDataFormValues): BaseDataWriteInput {
  const body: BaseDataWriteInput = { name: values.name?.trim() ?? '' };
  if (config.type === 'categories') {
    body.goodsOrService = values.goodsOrService;
  } else if (config.type === 'uoms') {
    body.precision = values.precision ?? undefined;
  } else if (config.type === 'currencies') {
    body.minorUnit = values.minorUnit ?? undefined;
  } else {
    body.address = values.address?.trim();
  }
  return body;
}

function statusText(status: string): string {
  return status === 'ACTIVE' ? '启用' : '停用';
}

export interface BaseDataPageProps {
  type: BaseDataType;
}

/** 类别/单位/币种/交付地点通用查询维护页。 */
export function BaseDataPage({ type }: BaseDataPageProps) {
  const config = CONFIGS[type];
  const { allowedActions, principal } = useSession();
  const queryClient = useQueryClient();
  const [form] = Form.useForm<BaseDataFormValues>();

  const [page, setPage] = useState(0);
  const [size, setSize] = useState(20);
  const [status, setStatus] = useState<'ACTIVE' | 'ALL'>('ACTIVE');
  const [keywordInput, setKeywordInput] = useState('');
  const [keyword, setKeyword] = useState('');
  const [sort, setSort] = useState(DEFAULT_SORT);

  const [modalMode, setModalMode] = useState<'create' | 'edit' | null>(null);
  const [editingRecord, setEditingRecord] = useState<BaseDataRecord | null>(null);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<ApiError | null>(null);
  const [actionError, setActionError] = useState<ApiError | null>(null);

  const organizations = principal?.organizations ?? [];

  const listQuery = useQuery({
    queryKey: ['baseData', type, page, size, status, keyword, sort],
    queryFn: () =>
      listBaseData(type, {
        page,
        size,
        status,
        keyword: keyword === '' ? undefined : keyword,
        sort,
      }),
  });

  const invalidateList = (): void => {
    void queryClient.invalidateQueries({ queryKey: ['baseData', type] });
  };

  const handleTableChange: TableProps<BaseDataRecord>['onChange'] = (
    pagination,
    _filters,
    sorter,
  ) => {
    if (pagination.current !== undefined) {
      setPage(Math.max(0, pagination.current - 1));
    }
    if (pagination.pageSize !== undefined) {
      setSize(pagination.pageSize);
    }
    if (!Array.isArray(sorter)) {
      const field = typeof sorter.field === 'string' ? sorter.field : undefined;
      if (field && SORTABLE_FIELDS.has(field)) {
        const direction =
          sorter.order === 'ascend' ? 'asc' : sorter.order === 'descend' ? 'desc' : null;
        setSort(direction ? `${field},${direction}` : DEFAULT_SORT);
      }
    }
  };

  function openCreate(): void {
    setEditingRecord(null);
    setFormError(null);
    form.resetFields();
    form.setFieldsValue({
      orgId: config.scoped ? organizations[0]?.id : undefined,
    });
    setModalMode('create');
  }

  function openEdit(record: BaseDataRecord): void {
    setEditingRecord(record);
    setFormError(null);
    form.resetFields();
    form.setFieldsValue(toFormValues(record));
    setModalMode('edit');
  }

  function closeModal(): void {
    setModalMode(null);
    setEditingRecord(null);
    setFormError(null);
    form.resetFields();
  }

  function applyFieldErrors(error: ApiError): void {
    const fieldErrors = error.fieldErrors ?? [];
    const fields = fieldErrors
      .filter((fieldError) =>
        ['code', 'name', 'orgId', 'goodsOrService', 'precision', 'minorUnit', 'address'].includes(
          fieldError.field,
        ),
      )
      .map((fieldError) => ({
        name: fieldError.field as FieldKey,
        errors: [fieldError.message],
      }));
    if (fields.length > 0) {
      form.setFields(fields);
    }
  }

  async function refreshAfterConflict(record: BaseDataRecord): Promise<void> {
    try {
      const fresh = await getBaseData(type, record.id);
      setEditingRecord(fresh);
      form.setFieldsValue(toFormValues(fresh));
    } catch {
      // 刷新详情失败不覆盖当前表单；列表仍会重新拉取。
    }
    invalidateList();
  }

  async function handleSubmit(): Promise<void> {
    let values: BaseDataFormValues;
    try {
      values = await form.validateFields();
    } catch {
      return;
    }

    setSaving(true);
    setFormError(null);
    try {
      if (modalMode === 'edit' && editingRecord) {
        await updateBaseData(type, editingRecord.id, toUpdateBody(config, values), editingRecord.version);
        message.success('已保存修改');
      } else {
        await createBaseData(type, toCreateBody(config, values));
        message.success('已创建');
      }
      invalidateList();
      closeModal();
    } catch (error) {
      if (!isApiError(error)) {
        message.error('请求失败，请稍后重试');
        return;
      }
      if (error.code === 'VERSION_CONFLICT' && editingRecord) {
        message.warning('数据已被他人修改，请刷新后重试');
        await refreshAfterConflict(editingRecord);
      } else if (error.code === 'DUPLICATE_CODE') {
        form.setFields([{ name: 'code', errors: [error.detail ?? '编码已存在'] }]);
      } else if (error.code === 'VALIDATION_FAILED') {
        applyFieldErrors(error);
      }
      setFormError(error);
    } finally {
      setSaving(false);
    }
  }

  async function handleStatusChange(record: BaseDataRecord): Promise<void> {
    const action = record.status === 'ACTIVE' ? 'deactivate' : 'activate';
    setActionError(null);
    try {
      await changeBaseDataStatus(type, record.id, action, record.version);
      message.success(action === 'deactivate' ? '已停用' : '已启用');
      invalidateList();
    } catch (error) {
      if (isApiError(error)) {
        setActionError(error);
        if (error.code === 'VERSION_CONFLICT') {
          message.warning('数据已被他人修改，请刷新后重试');
          invalidateList();
        }
      } else {
        message.error('请求失败，请稍后重试');
      }
    }
  }

  function buildColumns(): TableProps<BaseDataRecord>['columns'] {
    const columns: NonNullable<TableProps<BaseDataRecord>['columns']> = [];
    if (config.scoped) {
      columns.push({
        title: '组织',
        key: 'org',
        render: (_value, record) =>
          record.orgName ? `${record.orgName}（${record.orgCode ?? '—'}）` : '—',
      });
    }
    columns.push({
      title: '编码',
      dataIndex: 'code',
      key: 'code',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'code'),
    });
    columns.push({
      title: '名称',
      dataIndex: 'name',
      key: 'name',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'name'),
    });
    if (type === 'categories') {
      columns.push({
        title: '货物/服务',
        dataIndex: 'goodsOrService',
        key: 'goodsOrService',
        render: (value: GoodsOrService | undefined) =>
          value === 'GOODS' ? '货物' : value === 'SERVICE' ? '服务' : '—',
      });
    }
    if (type === 'uoms') {
      columns.push({ title: '数量精度', dataIndex: 'precision', key: 'precision' });
    }
    if (type === 'currencies') {
      columns.push({ title: '小数位', dataIndex: 'minorUnit', key: 'minorUnit' });
    }
    if (type === 'delivery-locations') {
      columns.push({ title: '地址', dataIndex: 'address', key: 'address' });
    }
    columns.push({
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'status'),
      render: (value: string) => (
        <Tag color={value === 'ACTIVE' ? 'green' : 'red'}>{statusText(value)}</Tag>
      ),
    });
    columns.push({ title: '版本', dataIndex: 'version', key: 'version' });
    columns.push({
      title: '操作',
      key: 'actions',
      render: (_value, record) => (
        <Space size={8}>
          <ActionButton
            action="base_data:manage"
            allowedActions={allowedActions}
            size="small"
            type="link"
            onClick={() => openEdit(record)}
          >
            编辑
          </ActionButton>
          <ActionButton
            action="base_data:manage"
            allowedActions={allowedActions}
            size="small"
            type="link"
            onClick={() => void handleStatusChange(record)}
          >
            {record.status === 'ACTIVE' ? '停用' : '启用'}
          </ActionButton>
        </Space>
      ),
    });
    return columns;
  }

  const headers = listQuery.data?.data ?? [];
  const pageInfo = listQuery.data?.page;
  const listError: ApiError | null =
    listQuery.error && isApiError(listQuery.error) ? listQuery.error : null;

  return (
    <div>
      <Typography.Title level={3}>{config.title}</Typography.Title>
      <Typography.Paragraph type="secondary">{config.description}</Typography.Paragraph>

      <Card>
        <Space style={{ marginBottom: 16 }} wrap>
          <Input.Search
            allowClear
            placeholder="按编码或名称搜索"
            value={keywordInput}
            style={{ width: 260 }}
            onChange={(event) => setKeywordInput(event.target.value)}
            onSearch={(value) => {
              setKeyword(value.trim());
              setPage(0);
            }}
          />
          <Space size={8}>
            <Switch
              aria-label="显示停用项"
              checked={status === 'ALL'}
              onChange={(checked) => {
                setStatus(checked ? 'ALL' : 'ACTIVE');
                setPage(0);
              }}
            />
            <Typography.Text>显示停用项</Typography.Text>
          </Space>
          <ActionButton
            action="base_data:manage"
            allowedActions={allowedActions}
            type="primary"
            onClick={openCreate}
          >
            新增
          </ActionButton>
        </Space>

        {listError ? (
          <div style={{ marginBottom: 16 }}>
            <ProblemAlert error={listError} />
          </div>
        ) : null}
        {actionError ? (
          <div style={{ marginBottom: 16 }}>
            <ProblemAlert error={actionError} />
          </div>
        ) : null}

        <Table<BaseDataRecord>
          rowKey="id"
          columns={buildColumns()}
          dataSource={headers}
          loading={listQuery.isPending}
          onChange={handleTableChange}
          pagination={{
            current: page + 1,
            pageSize: size,
            total: pageInfo?.totalElements ?? 0,
            showSizeChanger: true,
            showTotal: (total) => `共 ${total} 条`,
          }}
        />
      </Card>

      <Modal
        title={
          modalMode === 'edit'
            ? `编辑${config.title}`
            : `新增${config.title}`
        }
        open={modalMode !== null}
        confirmLoading={saving}
        onOk={() => void handleSubmit()}
        onCancel={closeModal}
        okText="保存"
        cancelText="取消"
      >
        <Form<BaseDataFormValues> form={form} layout="vertical">
          {config.fields.map((field) => {
            const disabled =
              modalMode === 'edit' && field.immutable === true
                ? true
                : field.control === 'org' && organizations.length === 0;
            return (
              <Form.Item
                key={field.key}
                name={field.key}
                label={field.label}
                rules={[
                  ...(field.required
                    ? [{ required: true, message: `请填写${field.label}` }]
                    : []),
                  ...(field.maxLength
                    ? [
                        {
                          max: field.maxLength,
                          message: `${field.label}不能超过 ${field.maxLength} 个字符`,
                        },
                      ]
                    : []),
                  ...(field.control === 'integer'
                    ? [
                        {
                          validator: async (_rule: unknown, value: unknown) => {
                            if (value === undefined || value === null) {
                              return;
                            }
                            if (
                              typeof value !== 'number' ||
                              !Number.isInteger(value) ||
                              (field.min !== undefined && value < field.min) ||
                              (field.max !== undefined && value > field.max)
                            ) {
                              throw new Error(
                                `${field.label}必须是 ${field.min ?? 0}..${field.max ?? 0} 的整数`,
                              );
                            }
                          },
                        },
                      ]
                    : []),
                ]}
              >
                {field.control === 'org' ? (
                  <Select
                    aria-label={field.label}
                    disabled={disabled}
                    placeholder="选择授权组织"
                    options={organizations.map((org) => ({
                      value: org.id,
                      label: `${org.name}（${org.code}）`,
                    }))}
                  />
                ) : field.control === 'select' ? (
                  <Select aria-label={field.label} options={field.options} />
                ) : field.control === 'integer' ? (
                  <InputNumber
                    aria-label={field.label}
                    min={field.min}
                    max={field.max}
                    precision={0}
                    style={{ width: '100%' }}
                  />
                ) : field.control === 'textarea' ? (
                  <Input.TextArea aria-label={field.label} rows={3} maxLength={field.maxLength} />
                ) : (
                  <Input aria-label={field.label} maxLength={field.maxLength} disabled={disabled} />
                )}
              </Form.Item>
            );
          })}
        </Form>
        {formError ? (
          <div style={{ marginTop: 16 }}>
            <ProblemAlert error={formError} />
          </div>
        ) : null}
      </Modal>

      {headers.length === 0 && !listQuery.isPending ? (
        <Typography.Text type="secondary">
          暂无数据；如已停用请打开“显示停用项”。
        </Typography.Text>
      ) : null}
    </div>
  );
}
