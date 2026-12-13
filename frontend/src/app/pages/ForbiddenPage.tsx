import { Result, Typography } from 'antd';

/** 缺少动作权限时的页面级拒绝；不发起任何数据请求。 */
export function ForbiddenPage() {
  return (
    <Result
      status="403"
      title="无权访问"
      subTitle="当前账号缺少访问该页面所需的服务端动作权限。"
      extra={
        <Typography.Paragraph type="secondary" style={{ marginBottom: 0 }}>
          页面隐藏不是安全边界，服务端仍会拒绝越权请求。
        </Typography.Paragraph>
      }
    />
  );
}
