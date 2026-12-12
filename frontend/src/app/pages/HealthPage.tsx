import { Button, Card, Descriptions, Spin, Tag, Typography } from 'antd';
import { useQuery } from '@tanstack/react-query';
import { getHealthLive, getHealthReady } from '../../shared/api/health';
import type {
  HealthLiveResponse,
  HealthReadyResponse,
  HealthResult,
} from '../../shared/api/health';
import type { ApiError } from '../../shared/api/types';
import { ProblemAlert } from '../../shared/ui/ProblemAlert';

export function HealthPage() {
  const liveQuery = useQuery<HealthResult<HealthLiveResponse>, ApiError>({
    queryKey: ['health', 'live'],
    queryFn: getHealthLive,
  });
  const readyQuery = useQuery<HealthResult<HealthReadyResponse>, ApiError>({
    queryKey: ['health', 'ready'],
    queryFn: getHealthReady,
  });

  return (
    <div>
      <Typography.Title level={3}>系统状态</Typography.Title>
      <Typography.Paragraph type="secondary">
        展示后端进程存活检查与服务就绪检查结果。
      </Typography.Paragraph>

      <Card title="存活检查" style={{ marginBottom: 16 }}>
        {liveQuery.isPending ? <Spin /> : null}
        {liveQuery.isError && liveQuery.error ? (
          <div>
            <ProblemAlert error={liveQuery.error} />
            <Button
              style={{ marginTop: 16 }}
              onClick={() => {
                void liveQuery.refetch();
              }}
            >
              重试
            </Button>
          </div>
        ) : null}
        {liveQuery.isSuccess ? (
          <Descriptions size="small" column={1}>
            <Descriptions.Item label="服务状态">
              <Tag color="green">{liveQuery.data.data.status}</Tag>
            </Descriptions.Item>
            <Descriptions.Item label="服务">{liveQuery.data.data.service}</Descriptions.Item>
            <Descriptions.Item label="版本">{liveQuery.data.data.version}</Descriptions.Item>
            <Descriptions.Item label="追踪 ID">
              <Typography.Text code copyable>
                {liveQuery.data.traceId}
              </Typography.Text>
            </Descriptions.Item>
          </Descriptions>
        ) : null}
      </Card>

      <Card title="服务就绪检查">
        {readyQuery.isPending ? <Spin /> : null}
        {readyQuery.isError && readyQuery.error ? (
          <div>
            <ProblemAlert error={readyQuery.error} />
            <Button
              style={{ marginTop: 16 }}
              onClick={() => {
                void readyQuery.refetch();
              }}
            >
              重试
            </Button>
          </div>
        ) : null}
        {readyQuery.isSuccess ? (
          <Descriptions size="small" column={1}>
            <Descriptions.Item label="服务状态">
              <Tag color="green">{readyQuery.data.data.status}</Tag>
            </Descriptions.Item>
            <Descriptions.Item label="迁移版本">{readyQuery.data.data.revision}</Descriptions.Item>
            <Descriptions.Item label="追踪 ID">
              <Typography.Text code copyable>
                {readyQuery.data.traceId}
              </Typography.Text>
            </Descriptions.Item>
          </Descriptions>
        ) : null}
      </Card>
    </div>
  );
}
