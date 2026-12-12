/** 服务端返回的动作编码，本层视为不透明字符串，不硬编码业务动作。 */
export type AllowedAction = string;

export interface ActionGate {
  allowedActions: readonly AllowedAction[];
  isAllowed: (action: AllowedAction) => boolean;
}

/** 仅根据服务端返回的 allowedActions 判断动作是否允许。 */
export function isActionAllowed(
  allowedActions: readonly AllowedAction[],
  action: AllowedAction,
): boolean {
  return allowedActions.includes(action);
}
