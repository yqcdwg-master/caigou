import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { ConfigProvider, Typography } from 'antd';
import zhCN from 'antd/locale/zh_CN';

const rootElement = document.getElementById('root');

if (!rootElement) {
  throw new Error('找不到根节点 #root');
}

createRoot(rootElement).render(
  <StrictMode>
    <ConfigProvider locale={zhCN}>
      <main style={{ padding: 24 }}>
        <Typography.Title level={3}>采购系统前端工程</Typography.Title>
        <Typography.Paragraph type="secondary">
          脚手架占位页，应用壳将在后续任务实现。
        </Typography.Paragraph>
      </main>
    </ConfigProvider>
  </StrictMode>,
);
