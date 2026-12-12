import { Button, Layout, Menu, Space, Typography, theme } from 'antd';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useState } from 'react';
import type { CSSProperties } from 'react';
import { useSession } from '../auth/AuthProvider';
import { getSelectedNavigationKey, navigationItems } from '../navigation';

const { Header, Sider, Content } = Layout;

const layoutStyle: CSSProperties = {
  minWidth: 1280,
  minHeight: '100vh',
};

const headerStyle: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'space-between',
  paddingInline: 24,
};

const menuItems = navigationItems.map(({ key, label }) => ({ key, label }));

export function AppLayout() {
  const location = useLocation();
  const navigate = useNavigate();
  const { token } = theme.useToken();
  const { principal, user, logout } = useSession();
  const [loggingOut, setLoggingOut] = useState(false);
  const selectedKey = getSelectedNavigationKey(location.pathname);

  // `/me` 为权威展示信息；未就绪时回退到 OIDC profile。
  const displayName = principal?.user.displayName || user?.name || user?.subject || '';
  const email = principal?.user.email || user?.email || '';

  async function handleLogout(): Promise<void> {
    setLoggingOut(true);
    try {
      // 清理本地 OIDC 会话；Dex 不提供 RP-initiated logout。
      await logout();
    } finally {
      navigate('/login', { replace: true });
    }
  }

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
          <Space size={16}>
            <Space orientation="vertical" size={0} style={{ textAlign: 'right' }}>
              <Typography.Text strong>{displayName}</Typography.Text>
              {email ? (
                <Typography.Text type="secondary">{email}</Typography.Text>
              ) : null}
            </Space>
            <Button loading={loggingOut} onClick={() => void handleLogout()}>
              退出登录
            </Button>
          </Space>
        </Header>
        <Content style={{ padding: 24 }}>
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
}
