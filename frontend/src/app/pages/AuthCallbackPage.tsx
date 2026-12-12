import { Alert, Spin, Typography } from 'antd';
import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSession } from '../auth/AuthProvider';

/**
 * OIDC 回调页：完成 Authorization Code + PKCE 换取令牌。
 *
 * 成功后按安全 returnTo 跳转（默认 `/`）；失败只展示通用提示，
 * 不渲染令牌、完整 OIDC 响应或原始异常内容。
 */
export function AuthCallbackPage() {
  const navigate = useNavigate();
  const { completeLogin } = useSession();
  const [error, setError] = useState<string | null>(null);
  const startedRef = useRef(false);
  const activeRef = useRef(true);

  useEffect(() => {
    // StrictMode 下 effect 会执行两次；保留活跃标记，但只消费一次回调。
    activeRef.current = true;
    if (startedRef.current) {
      return;
    }
    startedRef.current = true;

    void (async () => {
      try {
        const { returnTo } = await completeLogin();
        if (activeRef.current) {
          navigate(returnTo, { replace: true });
        }
      } catch {
        if (activeRef.current) {
          setError('登录回调处理失败，请重新登录。');
        }
      }
    })();

    return () => {
      activeRef.current = false;
    };
  }, [completeLogin, navigate]);

  if (error) {
    return (
      <div style={{ padding: 48, maxWidth: 560, margin: '0 auto' }}>
        <Alert type="error" showIcon title="登录失败" description={error} />
      </div>
    );
  }

  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 16,
      }}
    >
      <Spin size="large" />
      <Typography.Text type="secondary">正在完成登录…</Typography.Text>
    </div>
  );
}
