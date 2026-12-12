import '@testing-library/jest-dom/vitest';
import { render, screen } from '@testing-library/react';
import { beforeAll, describe, expect, it } from 'vitest';
import type { ApiError } from '../api/types';
import { ProblemAlert } from './ProblemAlert';

beforeAll(() => {
  if (typeof window.matchMedia !== 'function') {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: (query: string) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: () => {},
        removeListener: () => {},
        addEventListener: () => {},
        removeEventListener: () => {},
        dispatchEvent: () => false,
      }),
    });
  }
});

const problemError: ApiError = {
  kind: 'problem',
  status: 503,
  code: 'NOT_READY',
  title: 'Service Unavailable',
  detail: '数据库未就绪',
  instance: '/api/v1/health/ready',
  traceId: 'trace-123',
  fieldErrors: [{ field: 'revision', message: '缺失', code: 'MISSING' }],
};

describe('ProblemAlert', () => {
  it('展示 title、status、code、detail、instance、traceId 和字段错误', () => {
    render(<ProblemAlert error={problemError} />);

    expect(screen.getByText('Service Unavailable')).toBeInTheDocument();
    expect(screen.getByText('503')).toBeInTheDocument();
    expect(screen.getByText('NOT_READY')).toBeInTheDocument();
    expect(screen.getByText('数据库未就绪')).toBeInTheDocument();
    expect(screen.getByText('/api/v1/health/ready')).toBeInTheDocument();
    expect(screen.getByText('trace-123')).toBeInTheDocument();
    expect(screen.getByText(/revision: 缺失（MISSING）/)).toBeInTheDocument();
  });

  it('可选字段缺失时不渲染且状态 0 显示占位符', () => {
    const networkError: ApiError = {
      kind: 'network',
      status: 0,
      code: 'NETWORK_ERROR',
      title: '网络请求失败',
      traceId: 'trace-456',
    };

    render(<ProblemAlert error={networkError} />);

    expect(screen.getByText('网络请求失败')).toBeInTheDocument();
    expect(screen.getByText('NETWORK_ERROR')).toBeInTheDocument();
    expect(screen.getByText('—')).toBeInTheDocument();
    expect(screen.getByText('trace-456')).toBeInTheDocument();
    expect(screen.queryByText('字段错误')).not.toBeInTheDocument();
  });
});
