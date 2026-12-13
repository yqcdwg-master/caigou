import {
  Alert,
  Card,
  Descriptions,
  Drawer,
  Input,
  Select,
  Space,
  Table,
  Tag,
  Typography,
} from 'antd';
import type { TableProps } from 'antd';
import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { getSupplier, listSuppliers } from '../../shared/api/suppliers';
import type {
  SupplierDetail,
  SupplierListResponse,
  SupplierStatus,
  SupplierSummary,
} from '../../shared/api/suppliers';
import type { ApiError } from '../../shared/api/types';
import {
  supplierStatusColor,
  supplierStatusText,
} from '../../shared/domain/supplierStatus';
import { ActionButton } from '../../shared/ui/ActionButton';
import { ProblemAlert } from '../../shared/ui/ProblemAlert';
import { useSession } from '../auth/AuthProvider';

const DEFAULT_SORT = 'name,asc';
const SORTABLE_FIELDS = new Set([
  'name',
  'code',
  'externalId',
  'status',
  'syncedAt',
  'updatedAt',
]);

function sortOrderFor(sort: string, field: string): 'ascend' | 'descend' | null {
  const [activeField, direction] = sort.split(',');
  if (activeField !== field) {
    return null;
  }
  return direction === 'desc' ? 'descend' : 'ascend';
}

const STATUS_OPTIONS = [
  { value: '', label: '全部状态' },
  { value: 'ACTIVE', label: '启用' },
  { value: 'INACTIVE', label: '停用' },
  { value: 'BLACKLISTED', label: '黑名单' },
];

/** 供应商名单快照查询页；状态风险以文字明确展示。 */
export function SupplierListPage() {
  const { allowedActions } = useSession();
  const navigate = useNavigate();

  const [page, setPage] = useState(0);
  const [size, setSize] = useState(20);
  const [status, setStatus] = useState<SupplierStatus | undefined>(undefined);
  const [keywordInput, setKeywordInput] = useState('');
  const [keyword, setKeyword] = useState('');
  const [sort, setSort] = useState(DEFAULT_SORT);
  const [detailId, setDetailId] = useState<string | null>(null);

  const suppliersQuery = useQuery<SupplierListResponse, ApiError>({
    queryKey: ['suppliers', page, size, status ?? 'ALL', keyword, sort],
    queryFn: () =>
      listSuppliers({
        page,
        size,
        status,
        keyword: keyword === '' ? undefined : keyword,
        sort,
      }),
  });

  const detailQuery = useQuery<SupplierDetail, ApiError>({
    queryKey: ['supplier', detailId],
    queryFn: () => getSupplier(detailId as string),
    enabled: detailId !== null,
  });

  const handleTableChange: TableProps<SupplierSummary>['onChange'] = (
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

  const columns: TableProps<SupplierSummary>['columns'] = [
    {
      title: '名称',
      dataIndex: 'name',
      key: 'name',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'name'),
    },
    {
      title: '编码',
      dataIndex: 'code',
      key: 'code',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'code'),
    },
    {
      title: '外部 ID',
      dataIndex: 'externalId',
      key: 'externalId',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'externalId'),
    },
    {
      title: '统一编码',
      dataIndex: 'unifiedCreditCode',
      key: 'unifiedCreditCode',
      render: (value: string | null) => value ?? '—',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'status'),
      render: (value: string, record) => (
        <Space orientation="vertical" size={0}>
          <Tag color={supplierStatusColor(value)}>{supplierStatusText(value)}</Tag>
          <Typography.Text type="secondary">
            快照同步于 {record.syncedAt}
          </Typography.Text>
        </Space>
      ),
    },
    {
      title: '最近同步时间',
      dataIndex: 'syncedAt',
      key: 'syncedAt',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'syncedAt'),
    },
    {
      title: '更新时间',
      dataIndex: 'updatedAt',
      key: 'updatedAt',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'updatedAt'),
    },
    {
      title: '操作',
      key: 'actions',
      render: (_value, record) => (
        <Typography.Link onClick={() => setDetailId(record.id)}>详情</Typography.Link>
      ),
    },
  ];

  const pageInfo = suppliersQuery.data?.page;
  const detail = detailQuery.data;

  return (
    <div>
      <Typography.Title level={3}>供应商</Typography.Title>
      <Typography.Paragraph type="secondary">
        供应商主数据由外部系统管理，本系统只保存名单快照；列表全局共享，不接受组织参数。
      </Typography.Paragraph>

      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        title="状态为导入快照"
        description="请结合“最近同步时间”判断时效；停用与黑名单仅作风险提示，历史记录不会被删除。"
      />

      <Card>
        <Space style={{ marginBottom: 16 }} wrap>
          <Input.Search
            allowClear
            placeholder="按名称、编码、外部 ID 或统一编码搜索"
            value={keywordInput}
            style={{ width: 320 }}
            onChange={(event) => setKeywordInput(event.target.value)}
            onSearch={(value) => {
              setKeyword(value.trim());
              setPage(0);
            }}
          />
          <Select<SupplierStatus | ''>
            value={status ?? ''}
            style={{ width: 160 }}
            onChange={(value) => {
              setStatus(value === '' ? undefined : value);
              setPage(0);
            }}
            options={STATUS_OPTIONS}
          />
          <ActionButton
            action="supplier:import"
            allowedActions={allowedActions}
            type="primary"
            onClick={() => navigate('/base/suppliers/import')}
          >
            导入供应商
          </ActionButton>
        </Space>

        {suppliersQuery.isError && suppliersQuery.error ? (
          <div style={{ marginBottom: 16 }}>
            <ProblemAlert error={suppliersQuery.error} />
          </div>
        ) : null}

        <Table<SupplierSummary>
          rowKey="id"
          columns={columns}
          dataSource={suppliersQuery.data?.data ?? []}
          loading={suppliersQuery.isPending}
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

      <Drawer
        title={detail ? detail.name : '供应商详情'}
        width={640}
        open={detailId !== null}
        onClose={() => setDetailId(null)}
      >
        {detailQuery.isError && detailQuery.error ? (
          <ProblemAlert error={detailQuery.error} />
        ) : null}
        {detailQuery.isPending ? <Typography.Text>加载中…</Typography.Text> : null}
        {detail ? (
          <Space orientation="vertical" size={16} style={{ width: '100%' }}>
            <Descriptions size="small" column={2}>
              <Descriptions.Item label="编码">{detail.code}</Descriptions.Item>
              <Descriptions.Item label="外部 ID">{detail.externalId}</Descriptions.Item>
              <Descriptions.Item label="统一编码">
                {detail.unifiedCreditCode ?? '—'}
              </Descriptions.Item>
              <Descriptions.Item label="最近同步时间">{detail.syncedAt}</Descriptions.Item>
              <Descriptions.Item label="状态">
                <Tag color={supplierStatusColor(detail.status)}>
                  {supplierStatusText(detail.status)}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="版本">{detail.version}</Descriptions.Item>
            </Descriptions>
            {detail.status !== 'ACTIVE' ? (
              <Alert
                type={detail.status === 'BLACKLISTED' ? 'error' : 'warning'}
                showIcon
                title={supplierStatusText(detail.status)}
                description={`状态来自导入快照，最近同步时间：${detail.syncedAt}`}
              />
            ) : null}
            <Table
              rowKey="id"
              size="small"
              pagination={false}
              dataSource={detail.contacts}
              locale={{ emptyText: '该供应商当前快照没有联系人' }}
              columns={[
                { title: '联系人', dataIndex: 'name', key: 'name' },
                {
                  title: '邮箱',
                  dataIndex: 'email',
                  key: 'email',
                  render: (value: string | null) => value ?? '—',
                },
                {
                  title: '电话',
                  dataIndex: 'phone',
                  key: 'phone',
                  render: (value: string | null) => value ?? '—',
                },
                {
                  title: '主联系人',
                  dataIndex: 'isPrimary',
                  key: 'isPrimary',
                  render: (value: boolean) => (value ? <Tag color="blue">主联系人</Tag> : '—'),
                },
              ]}
            />
          </Space>
        ) : null}
      </Drawer>
    </div>
  );
}
