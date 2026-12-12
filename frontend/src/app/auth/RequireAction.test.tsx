import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { meFixture } from '../../test/fixtures/me';
import { resetMockSession, setMockSession } from '../../test/mocks/oidc';
import { RequireAction } from './RequireAction';

vi.mock('./AuthProvider', () => import('../../test/mocks/oidc'));

beforeEach(() => {
  resetMockSession();
});

function ExplodingChild(): never {
  throw new Error('无权时不应挂载子页面');
}

describe('RequireAction', () => {
  it('动作已授权时渲染子页面', () => {
    setMockSession({
      isAuthenticated: true,
      principal: meFixture,
      allowedActions: ['supplier:read'],
    });

    render(
      <RequireAction action="supplier:read">
        <div>供应商页面</div>
      </RequireAction>,
    );

    expect(screen.getByText('供应商页面')).toBeInTheDocument();
  });

  it('缺少动作时渲染禁用页且不挂载子页面', () => {
    setMockSession({
      isAuthenticated: true,
      principal: meFixture,
      allowedActions: [],
    });

    render(
      <RequireAction action="supplier:read">
        <ExplodingChild />
      </RequireAction>,
    );

    expect(screen.getByText('无权访问')).toBeInTheDocument();
    expect(screen.queryByText('供应商页面')).not.toBeInTheDocument();
  });
});
