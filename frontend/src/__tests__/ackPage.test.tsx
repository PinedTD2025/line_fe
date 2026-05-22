/**
 * Phase 1.5 / Block 6.6 — AckPage happy-path test.
 *
 * Strategy: mock `@line/liff` so liff.init succeeds without a LIFF runtime
 * and getContext / getIDToken return known values; mock global fetch and
 * assert the POST body contains the expected fields.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { act, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';

vi.mock('@line/liff', () => ({
  default: {
    init: vi.fn().mockResolvedValue(undefined),
    getIDToken: vi.fn(() => 'mock-id-token'),
    getContext: vi.fn(() => ({ type: 'group', groupId: 'Cgroup_test_123' })),
    isInClient: vi.fn(() => false),
    closeWindow: vi.fn(),
  },
}));

import AckPage from '../pages/AckPage';

describe('AckPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders loading then success after a successful POST', async () => {
    const fetchSpy = vi
      .spyOn(global, 'fetch')
      .mockResolvedValue(
        new Response(JSON.stringify({ ack_id: 42 }), {
          status: 201,
          headers: { 'Content-Type': 'application/json' },
        }),
      );

    await act(async () => {
      render(
        <MemoryRouter initialEntries={['/ack?storeId=ST001&buttonId=promo_may']}>
          <AckPage />
        </MemoryRouter>,
      );
    });

    // After the effect resolves, success state is shown
    await waitFor(() =>
      expect(screen.getByRole('heading', { name: /acknowledged/i })).toBeInTheDocument(),
    );
    expect(screen.getByText(/#42/)).toBeInTheDocument();

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [calledUrl, calledInit] = fetchSpy.mock.calls[0];
    expect(calledUrl).toBe('/api/v1/acknowledgements/liff');
    expect((calledInit as RequestInit)?.method).toBe('POST');

    const headers = (calledInit as RequestInit)?.headers as Record<string, string>;
    expect(headers['Authorization']).toBe('Bearer mock-id-token');

    const body = JSON.parse((calledInit as RequestInit)?.body as string);
    expect(body.button_id).toBe('promo_may');
    expect(body.client_timestamp).toEqual(expect.any(String));
    expect(body.context).toMatchObject({
      store_id: 'ST001',
      chat_type: 'group',
      chat_id: 'Cgroup_test_123',
    });
  });

  it('renders an error state when POST fails', async () => {
    vi.spyOn(global, 'fetch').mockResolvedValue(
      new Response('{"error":{"code":"UNAUTHORIZED","message":"bad token"}}', {
        status: 401,
        headers: { 'Content-Type': 'application/json' },
      }),
    );

    await act(async () => {
      render(
        <MemoryRouter initialEntries={['/ack?storeId=ST002&buttonId=fail_test']}>
          <AckPage />
        </MemoryRouter>,
      );
    });

    await waitFor(() =>
      expect(screen.getByRole('heading', { name: /error/i })).toBeInTheDocument(),
    );
    expect(screen.getByRole('alert')).toHaveTextContent(/ack failed: 401/);
  });
});
