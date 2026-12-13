import type { ReactNode } from 'react';
import { isActionAllowed } from '../../shared/permissions/allowedActions';
import type { AllowedAction } from '../../shared/permissions/allowedActions';
import { ForbiddenPage } from '../pages/ForbiddenPage';
import { useSession } from './AuthProvider';

export interface RequireActionProps {
  action: AllowedAction;
  children: ReactNode;
}

/**
 * 动作路由守卫：缺少 `allowedActions` 中的动作时渲染禁用页。
 *
 * 子节点在无权限时不会挂载，因此不会发起页面数据请求；
 * 该守卫仅是展示层控制，服务端仍为最终安全边界。
 */
export function RequireAction({ action, children }: RequireActionProps) {
  const { allowedActions } = useSession();

  if (!isActionAllowed(allowedActions, action)) {
    return <ForbiddenPage />;
  }

  return <>{children}</>;
}
