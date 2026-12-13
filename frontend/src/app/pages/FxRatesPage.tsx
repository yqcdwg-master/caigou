import {
  Alert,
  Card,
  DatePicker,
  Form,
  Input,
  Modal,
  Select,
  Space,
  Table,
  Typography,
  message,
} from 'antd';
import type { TableProps } from 'antd';
import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { listBaseData } from '../../shared/api/baseData';
import { isValidRateString, listFxRates, registerFxRate } from '../../shared/api/fxRates';
import type { FxRate, FxRateCreateInput } from '../../shared/api/fxRates';
import type { ApiError } from '../../shared/api/types';
import { isApiError } from '../../shared/api/types';
import { ActionButton } from '../../shared/ui/ActionButton';
import { ProblemAlert } from '../../shared/ui/ProblemAlert';
import { useSession } from '../auth/AuthProvider';

const DEFAULT_SORT = 'rateDate,desc';
const SORTABLE_FIELDS = new Set(['rateDate', 'baseCurrency', 'quoteCurrency', 'createdAt']);

interface FxRateFormValues {
  baseCurrency?: string;
  quoteCurrency?: string;
  rate?: string;
  rateDate?: { format: (template: string) => string };
  source?: string;
}

function sortOrderFor(sort: string, field: string): 'ascend' | 'descend' | null {
  const [activeField, direction] = sort.split(',');
  if (activeField !== field) {
    return null;
  }
  return direction === 'desc' ? 'descend' : 'ascend';
}

/** 手工汇率依据查询与登记；汇率全程使用字符串，不展示附件入口。 */
export function FxRatesPage() {
  const { allowedActions } = useSession();
  const queryClient = useQueryClient();
  const [form] = Form.useForm<FxRateFormValues>();

  const [page, setPage] = useState(0);
  const [size, setSize] = useState(20);
  const [baseCurrency, setBaseCurrency] = useState<string | undefined>(undefined);
  const [quoteCurrency, setQuoteCurrency] = useState<string | undefined>(undefined);
  const [sort, setSort] = useState(DEFAULT_SORT);

  const [modalOpen, setModalOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [submitError, setSubmitError] = useState<ApiError | null>(null);

  const currenciesQuery = useQuery({
    queryKey: ['baseData', 'currencies', 'ACTIVE', 'options'],
    queryFn: () => listBaseData('currencies', { status: 'ACTIVE', size: 100 }),
  });

  const ratesQuery = useQuery({
    queryKey: ['fxRates', page, size, baseCurrency ?? '', quoteCurrency ?? '', sort],
    queryFn: () =>
      listFxRates({ page, size, baseCurrency, quoteCurrency, sort }),
  });

  const currencyOptions = (currenciesQuery.data?.data ?? []).map((currency) => ({
    value: currency.code,
    label: `${currency.code} ${currency.name}`,
  }));

  const handleTableChange: TableProps<FxRate>['onChange'] = (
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

  function openRegister(): void {
    setSubmitError(null);
    form.resetFields();
    setModalOpen(true);
  }

  function closeModal(): void {
    setModalOpen(false);
    setSubmitError(null);
    form.resetFields();
  }

  function applyFieldErrors(error: ApiError): void {
    const fields = (error.fieldErrors ?? [])
      .filter((fieldError) =>
        ['baseCurrency', 'quoteCurrency', 'rate', 'rateDate', 'source'].includes(
          fieldError.field,
        ),
      )
      .map((fieldError) => ({
        name: fieldError.field as keyof FxRateFormValues,
        errors: [fieldError.message],
      }));
    if (fields.length > 0) {
      form.setFields(fields);
    }
  }

  async function handleSubmit(): Promise<void> {
    let values: FxRateFormValues;
    try {
      values = await form.validateFields();
    } catch {
      return;
    }

    const rateDate = values.rateDate?.format('YYYY-MM-DD') ?? '';
    const body: FxRateCreateInput = {
      baseCurrency: values.baseCurrency ?? '',
      quoteCurrency: values.quoteCurrency ?? '',
      rate: values.rate?.trim() ?? '',
      rateDate,
      source: values.source?.trim() ?? '',
    };

    setSaving(true);
    setSubmitError(null);
    try {
      await registerFxRate(body);
      message.success('汇率依据已登记');
      void queryClient.invalidateQueries({ queryKey: ['fxRates'] });
      closeModal();
    } catch (error) {
      if (!isApiError(error)) {
        message.error('请求失败，请稍后重试');
        return;
      }
      if (error.code === 'VALIDATION_FAILED') {
        applyFieldErrors(error);
      }
      setSubmitError(error);
    } finally {
      setSaving(false);
    }
  }

  const columns: TableProps<FxRate>['columns'] = [
    {
      title: '基准币种',
      dataIndex: 'baseCurrency',
      key: 'baseCurrency',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'baseCurrency'),
    },
    {
      title: '报价币种',
      dataIndex: 'quoteCurrency',
      key: 'quoteCurrency',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'quoteCurrency'),
    },
    {
      title: '汇率',
      dataIndex: 'rate',
      key: 'rate',
      render: (value: string) => <Typography.Text code>{value}</Typography.Text>,
    },
    {
      title: '汇率日期',
      dataIndex: 'rateDate',
      key: 'rateDate',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'rateDate'),
    },
    { title: '来源', dataIndex: 'source', key: 'source' },
    {
      title: '登记时间',
      dataIndex: 'createdAt',
      key: 'createdAt',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'createdAt'),
    },
  ];

  const rates = ratesQuery.data?.data ?? [];
  const pageInfo = ratesQuery.data?.page;
  const listError: ApiError | null =
    ratesQuery.error && isApiError(ratesQuery.error) ? ratesQuery.error : null;
  const conflictId =
    submitError?.code === 'DUPLICATE_RATE_REFERENCE' &&
    typeof submitError.details?.existingId === 'string'
      ? submitError.details.existingId
      : null;

  return (
    <div>
      <Typography.Title level={3}>手工汇率依据</Typography.Title>
      <Typography.Paragraph type="secondary">
        汇率以十进制字符串保存与返回，登记后不提供修改；更正请使用新的来源或汇率日期。
        本期不提供附件上传。
      </Typography.Paragraph>

      <Card>
        <Space style={{ marginBottom: 16 }} wrap>
          <Select
            allowClear
            placeholder="基准币种"
            aria-label="基准币种筛选"
            style={{ width: 180 }}
            value={baseCurrency}
            options={currencyOptions}
            onChange={(value) => {
              setBaseCurrency(value);
              setPage(0);
            }}
          />
          <Select
            allowClear
            placeholder="报价币种"
            aria-label="报价币种筛选"
            style={{ width: 180 }}
            value={quoteCurrency}
            options={currencyOptions}
            onChange={(value) => {
              setQuoteCurrency(value);
              setPage(0);
            }}
          />
          <ActionButton
            action="fx_rate:register"
            allowedActions={allowedActions}
            type="primary"
            onClick={openRegister}
          >
            登记汇率
          </ActionButton>
        </Space>

        {listError ? (
          <div style={{ marginBottom: 16 }}>
            <ProblemAlert error={listError} />
          </div>
        ) : null}

        <Table<FxRate>
          rowKey="id"
          columns={columns}
          dataSource={rates}
          loading={ratesQuery.isPending}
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
        title="登记汇率依据"
        open={modalOpen}
        confirmLoading={saving}
        onOk={() => void handleSubmit()}
        onCancel={closeModal}
        okText="登记"
        cancelText="取消"
      >
        <Form<FxRateFormValues> form={form} layout="vertical">
          <Form.Item
            name="baseCurrency"
            label="基准币种"
            rules={[{ required: true, message: '请选择基准币种' }]}
          >
            <Select aria-label="基准币种" options={currencyOptions} placeholder="选择基准币种" />
          </Form.Item>
          <Form.Item
            name="quoteCurrency"
            label="报价币种"
            dependencies={['baseCurrency']}
            rules={[
              { required: true, message: '请选择报价币种' },
              ({ getFieldValue }) => ({
                validator: async (_rule: unknown, value: string | undefined) => {
                  if (value && value === getFieldValue('baseCurrency')) {
                    throw new Error('基准币种与报价币种不能相同');
                  }
                },
              }),
            ]}
          >
            <Select aria-label="报价币种" options={currencyOptions} placeholder="选择报价币种" />
          </Form.Item>
          <Form.Item
            name="rate"
            label="汇率"
            rules={[
              { required: true, message: '请输入汇率' },
              {
                validator: async (_rule: unknown, value: string | undefined) => {
                  if (!value) {
                    return;
                  }
                  if (!isValidRateString(value)) {
                    throw new Error(
                      '汇率必须为最多 10 位整数、10 位小数的正数，且不能使用指数记法',
                    );
                  }
                },
              },
            ]}
          >
            <Input aria-label="汇率" placeholder="例如 7.1234" inputMode="decimal" />
          </Form.Item>
          <Form.Item
            name="rateDate"
            label="汇率日期"
            rules={[{ required: true, message: '请选择汇率日期' }]}
          >
            <DatePicker aria-label="汇率日期" style={{ width: '100%' }} format="YYYY-MM-DD" />
          </Form.Item>
          <Form.Item
            name="source"
            label="来源"
            rules={[
              { required: true, message: '请填写来源' },
              { max: 500, message: '来源不能超过 500 个字符' },
            ]}
          >
            <Input.TextArea aria-label="来源" rows={3} maxLength={500} />
          </Form.Item>
        </Form>

        {conflictId ? (
          <Alert
            type="warning"
            showIcon
            style={{ marginBottom: 16 }}
            title="该汇率依据已存在"
            description={`已存在记录：${conflictId}`}
          />
        ) : null}
        {submitError ? <ProblemAlert error={submitError} /> : null}
      </Modal>
    </div>
  );
}
