import { Layout, Menu, Typography, theme } from 'antd';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import type { CSSProperties } from 'react';
import { getSelectedNavigationKey, navigationItems } from '../navigation';

const { Header, Sider, Content } = Layout;

const layoutStyle: CSSProperties = {
  minWidth: 1280,
  minHeight: '100vh',
};

const headerStyle: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  paddingInline: 24,
};

const menuItems = navigationItems.map(({ key, label }) => ({ key, label }));

export function AppLayout() {
  const location = useLocation();
  const navigate = useNavigate();
  const { token } = theme.useToken();
  const selectedKey = getSelectedNavigationKey(location.pathname);

  return (
    <Layout style={layoutStyle}>
      <Sider
        width={220}
        theme="light"
        style={{ borderInlineEnd: `1px solid ${token.colorBorderSecondary}` }}
      >
        <Menu
          mode="inline"
          selectedKeys={selectedKey ? [selectedKey] : []}
          items={menuItems}
          onClick={({ key }) => navigate(key)}
          style={{ borderInlineEnd: 'none' }}
        />
      </Sider>
      <Layout>
        <Header
          style={{
            ...headerStyle,
            background: token.colorBgContainer,
            borderBottom: `1px solid ${token.colorBorderSecondary}`,
          }}
        >
          <Typography.Title level={4} style={{ margin: 0 }}>
            采购系统
          </Typography.Title>
        </Header>
        <Content style={{ padding: 24 }}>
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
}
