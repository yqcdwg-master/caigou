import { Card, Input, Select, Space, Table, Tag, Typography, message } from 'antd';
import type { TableProps } from 'antd';
import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  listIamUsers,
} from '../../shared/api/iamUsers';
import type {
  IamUserListResponse,
  IamUserStatus,
  IamUserSummary,
} from '../../shared/api/iamUsers';
import type { ApiError } from '../../shared/api/types';
import { ActionButton } from '../../shared/ui/ActionButton';
import { ProblemAlert } from '../../shared/ui/ProblemAlert';
import { useSession } from '../auth/AuthProvider';

const DEFAULT_SORT = 'displayName,asc';
const SORTABLE_FIELDS = new Set(['displayName', 'email', 'status']);

function sortOrderFor(sort: string, field: string): 'ascend' | 'descend' | null {
  const [activeField, direction] = sort.split(',');
  if (activeField !== field) {
    return null;
  }
  return direction === 'desc' ? 'descend' : 'ascend';
}

/**
 * IAM 用户查询页。
 *
 * - 数据范围完全由服务端决定，页面不传 `orgId/deptId`；
 * - 403 通过 `ProblemAlert` 展示 code/detail/traceId，不清理会话；
 * - 写操作仅按 `allowedActions` 控制展示，本 Spec 无写接口，不伪造请求。
 */
export function IamUsersPage() {
  const { allowedActions } = useSession();

  const [page, setPage] = useState(0);
  const [size, setSize] = useState(20);
  const [status, setStatus] = useState<IamUserStatus | undefined>(undefined);
  const [qInput, setQInput] = useState('');
  const [q, setQ] = useState('');
  const [sort, setSort] = useState(DEFAULT_SORT);

  const usersQuery = useQuery<IamUserListResponse, ApiError>({
    queryKey: ['iamUsers', page, size, status ?? 'ALL', q, sort],
    queryFn: () =>
      listIamUsers({ page, size, status, q: q === '' ? undefined : q, sort }),
  });

  const handleTableChange: TableProps<IamUserSummary>['onChange'] = (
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

  const columns: TableProps<IamUserSummary>['columns'] = [
    {
      title: '显示名',
      dataIndex: 'displayName',
      key: 'displayName',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'displayName'),
    },
    {
      title: '邮箱',
      dataIndex: 'email',
      key: 'email',
      sorter: true,
      sortOrder: sortOrderFor(sort, 'email'),
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (value: string) => (
        <Tag color={value === 'ACTIVE' ? 'green' : 'red'}>{value}</Tag>
      ),
    },
    {
      title: '角色',
      dataIndex: 'roles',
      key: 'roles',
      render: (roles: string[]) => (
        <Space size={[4, 4]} wrap>
          {roles.map((role) => (
            <Tag key={role}>{role}</Tag>
          ))}
        </Space>
      ),
    },
  ];

  const pageInfo = usersQuery.data?.page;

  return (
    <div>
      <Typography.Title level={3}>IAM 用户</Typography.Title>
      <Typography.Paragraph type="secondary">
        列表按服务端数据范围过滤，无法通过 URL 参数扩大范围。
      </Typography.Paragraph>

      <Card>
        <Space style={{ marginBottom: 16 }} wrap>
          <Input.Search
            allowClear
            placeholder="按显示名或邮箱搜索"
            value={qInput}
            style={{ width: 280 }}
            onChange={(event) => setQInput(event.target.value)}
            onSearch={(value) => {
              setQ(value.trim());
              setPage(0);
            }}
          />
          <Select<IamUserStatus | ''>
            value={status ?? ''}
            style={{ width: 160 }}
            onChange={(value) => {
              setStatus(value === '' ? undefined : value);
              setPage(0);
            }}
            options={[
              { value: '', label: '全部状态' },
              { value: 'ACTIVE', label: 'ACTIVE' },
              { value: 'DISABLED', label: 'DISABLED' },
            ]}
          />
          <ActionButton
            action="iam_user:manage"
            allowedActions={allowedActions}
            onClick={() => {
              void message.info('IAM 用户管理写接口将在后续版本提供。');
            }}
          >
            新建用户
          </ActionButton>
        </Space>

        {usersQuery.isError && usersQuery.error ? (
          <div style={{ marginBottom: 16 }}>
            <ProblemAlert error={usersQuery.error} />
          </div>
        ) : null}

        <Table<IamUserSummary>
          rowKey="id"
          columns={columns}
          dataSource={usersQuery.data?.data ?? []}
          loading={usersQuery.isPending}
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
    </div>
  );
}
