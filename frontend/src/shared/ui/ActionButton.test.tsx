import '@testing-library/jest-dom/vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeAll, describe, expect, it, vi } from 'vitest';
import { ActionButton } from './ActionButton';

beforeAll(() => {
  if (typeof globalThis.ResizeObserver === 'undefined') {
    vi.stubGlobal(
      'ResizeObserver',
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      },
    );
  }
});

describe('ActionButton', () => {
  it('默认 hide 模式下动作未授权时不渲染', () => {
    render(
      <ActionButton action="demo:action" allowedActions={[]}>
        操作
      </ActionButton>,
    );

    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });

  it('动作授权时正常渲染', () => {
    render(
      <ActionButton action="demo:action" allowedActions={['demo:action']}>
        操作
      </ActionButton>,
    );

    expect(screen.getByRole('button', { name: /操\s*作/ })).toBeEnabled();
  });

  it('disable 模式下未授权时渲染禁用按钮并显示提示', async () => {
    const user = userEvent.setup();
    render(
      <ActionButton action="demo:action" allowedActions={[]} mode="disable">
        操作
      </ActionButton>,
    );

    const button = screen.getByRole('button', { name: /操\s*作/ });
    expect(button).toBeDisabled();

    await user.hover(button.parentElement as HTMLElement);
    expect(await screen.findByText('当前操作不可用')).toBeInTheDocument();
  });

  it('动作授权时点击触发回调', async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    render(
      <ActionButton action="demo:action" allowedActions={['demo:action']} onClick={onClick}>
        操作
      </ActionButton>,
    );

    await user.click(screen.getByRole('button', { name: /操\s*作/ }));

    expect(onClick).toHaveBeenCalledTimes(1);
  });
});
