import { Alert, Button, Card, Typography } from 'antd';
import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useSession } from '../auth/AuthProvider';
import { sanitizeReturnTo } from '../auth/session';

interface LoginState {
  from?: unknown;
}

function resolveReturnTo(search: string, state: unknown): string {
  const params = new URLSearchParams(search);
  const fromQuery = params.get('returnTo');
  const fromState =
    state && typeof state === 'object' ? (state as LoginState).from : undefined;
  return sanitizeReturnTo(fromQuery ?? fromState ?? '/');
}

/** 开发/统一登录入口：未登录展示登录按钮，已登录回跳安全 returnTo。 */
export function LoginPage() {
  const { isAuthenticated, isLoading, login } = useSession();
  const navigate = useNavigate();
  const location = useLocation();
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const returnTo = resolveReturnTo(location.search, location.state);

  useEffect(() => {
    if (isAuthenticated) {
      navigate(returnTo, { replace: true });
    }
  }, [isAuthenticated, navigate, returnTo]);

  async function handleLogin() {
    setError(null);
    setSubmitting(true);
    try {
      await login(returnTo);
    } catch {
      setError('无法发起登录，请稍后重试。');
      setSubmitting(false);
    }
  }

  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: '#f5f5f5',
        padding: 24,
      }}
    >
      <Card style={{ width: 420 }}>
        <Typography.Title level={3} style={{ marginTop: 0 }}>
          采购系统
        </Typography.Title>
        <Typography.Paragraph type="secondary">
          使用统一身份登录后继续操作。开发环境使用 Dex 预置账号。
        </Typography.Paragraph>

        {error ? (
          <Alert
            type="error"
            showIcon
            title="登录未发起"
            description={error}
            style={{ marginBottom: 16 }}
          />
        ) : null}

        <Button
          type="primary"
          block
          loading={submitting}
          disabled={isLoading}
          onClick={handleLogin}
        >
          登录
        </Button>
      </Card>
    </div>
  );
}
