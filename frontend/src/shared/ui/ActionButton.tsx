import { Button, Tooltip } from 'antd';
import type { ButtonProps } from 'antd';
import type { ReactNode } from 'react';
import { isActionAllowed } from '../permissions/allowedActions';
import type { AllowedAction } from '../permissions/allowedActions';

export interface ActionButtonProps extends Omit<ButtonProps, 'children'> {
  action: AllowedAction;
  allowedActions: readonly AllowedAction[];
  /** hide（默认）：不在 allowedActions 时不渲染；disable：渲染禁用态并提示。 */
  mode?: 'hide' | 'disable';
  children: ReactNode;
  onClick?: ButtonProps['onClick'];
}

/**
 * 服务端 `allowedActions` 驱动的展示层按钮。
 * 仅为展示层防误操作，不构成安全边界。
 */
export function ActionButton({
  action,
  allowedActions,
  mode = 'hide',
  children,
  ...rest
}: ActionButtonProps) {
  if (isActionAllowed(allowedActions, action)) {
    return <Button {...rest}>{children}</Button>;
  }

  if (mode === 'hide') {
    return null;
  }

  return (
    <Tooltip title="当前操作不可用">
      <span>
        <Button {...rest} disabled>
          {children}
        </Button>
      </span>
    </Tooltip>
  );
}
