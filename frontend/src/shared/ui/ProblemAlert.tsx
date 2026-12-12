import { Alert, Descriptions, Typography } from 'antd';
import type { ApiError } from '../api/types';

export interface ProblemAlertProps {
  error: ApiError;
}

/** 统一展示 problem 错误，traceId 保持可见以便按追踪 ID 查日志。 */
export function ProblemAlert({ error }: ProblemAlertProps) {
  const hasFieldErrors = error.fieldErrors !== undefined && error.fieldErrors.length > 0;

  return (
    <Alert
      type="error"
      showIcon
      title={error.title}
      description={
        <Descriptions size="small" column={1}>
          <Descriptions.Item label="HTTP 状态">
            {error.status === 0 ? '—' : error.status}
          </Descriptions.Item>
          <Descriptions.Item label="错误代码">{error.code}</Descriptions.Item>
          {error.detail ? (
            <Descriptions.Item label="详情">{error.detail}</Descriptions.Item>
          ) : null}
          {error.instance ? (
            <Descriptions.Item label="实例">{error.instance}</Descriptions.Item>
          ) : null}
          <Descriptions.Item label="追踪 ID">
            <Typography.Text code copyable>
              {error.traceId}
            </Typography.Text>
          </Descriptions.Item>
          {hasFieldErrors ? (
            <Descriptions.Item label="字段错误">
              {error.fieldErrors?.map((fieldError, index) => (
                <div key={`${fieldError.field}-${index}`}>
                  {fieldError.field}: {fieldError.message}
                  {fieldError.code ? `（${fieldError.code}）` : ''}
                </div>
              ))}
            </Descriptions.Item>
          ) : null}
        </Descriptions>
      }
    />
  );
}
