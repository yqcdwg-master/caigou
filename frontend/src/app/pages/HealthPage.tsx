import { Alert, Typography } from 'antd';

export function HealthPage() {
  return (
    <div>
      <Typography.Title level={3}>系统状态</Typography.Title>
      <Alert
        type="info"
        showIcon
        message="健康检查尚未接入"
        description="后端存活与就绪检查将在 T01-05 实现。"
      />
    </div>
  );
}
