/**
 * Phase 2 / Block 6.1 — CommentPage tests.
 * Mocks `@line/liff` and `fetch` to drive the page through its happy path
 * and one error path.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { act, render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';

vi.mock('@line/liff', () => ({
  default: {
    init: vi.fn().mockResolvedValue(undefined),
    getIDToken: vi.fn(() => 'mock-id-token'),
    getContext: vi.fn(() => null),
    isInClient: vi.fn(() => false),
    closeWindow: vi.fn(),
  },
}));

import CommentPage from '../pages/CommentPage';

const ME_RESPONSE = {
  line_user_id: 'Utest',
  store: { code: 'ST001', name: 'Pilot Store 1' },
  submission_date: '2026-05-22',
  shift: 'morning' as const,
};

describe('CommentPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('loads /me, renders the form, submits successfully', async () => {
    const fetchSpy = vi.spyOn(global, 'fetch').mockImplementation(((
      input: RequestInfo | URL,
      _init?: RequestInit,
    ) => {
      const url = String(input);
      if (url.startsWith('/api/v1/me')) {
        return Promise.resolve(
          new Response(JSON.stringify(ME_RESPONSE), { status: 200 }),
        );
      }
      if (url.startsWith('/api/v1/comments')) {
        return Promise.resolve(
          new Response(JSON.stringify({ comment_id: 99 }), { status: 201 }),
        );
      }
      return Promise.resolve(new Response('not found', { status: 404 }));
    }) as typeof fetch);

    await act(async () => {
      render(
        <MemoryRouter initialEntries={['/comment']}>
          <CommentPage />
        </MemoryRouter>,
      );
    });

    await waitFor(() =>
      expect(screen.getByText(/Pilot Store 1/)).toBeInTheDocument(),
    );
    expect(screen.getByText(/ST001/)).toBeInTheDocument();
    expect(screen.getByText('morning')).toBeInTheDocument();

    const textarea = screen.getByLabelText(/Comment/i) as HTMLTextAreaElement;
    await act(async () => {
      fireEvent.change(textarea, { target: { value: 'all good in the store' } });
    });

    const submitBtn = screen.getByRole('button', { name: /submit/i });
    expect(submitBtn).not.toBeDisabled();

    await act(async () => {
      fireEvent.click(submitBtn);
    });

    await waitFor(() =>
      expect(screen.getByRole('heading', { name: /submitted/i })).toBeInTheDocument(),
    );
    expect(screen.getByText(/#99/)).toBeInTheDocument();

    // Sanity: comments POST body had the typed comment
    const commentsCall = fetchSpy.mock.calls.find(([u]) =>
      String(u).startsWith('/api/v1/comments'),
    );
    expect(commentsCall).toBeDefined();
    const init = commentsCall![1] as RequestInit;
    const body = JSON.parse(init.body as string);
    expect(body.body).toBe('all good in the store');
    expect(body.shift_override).toBeUndefined();
  });

  it('disables submit when the textarea is empty', async () => {
    vi.spyOn(global, 'fetch').mockResolvedValue(
      new Response(JSON.stringify(ME_RESPONSE), { status: 200 }),
    );

    await act(async () => {
      render(
        <MemoryRouter initialEntries={['/comment']}>
          <CommentPage />
        </MemoryRouter>,
      );
    });

    await waitFor(() =>
      expect(screen.getByText(/Pilot Store 1/)).toBeInTheDocument(),
    );
    const submitBtn = screen.getByRole('button', { name: /submit/i });
    expect(submitBtn).toBeDisabled();
  });

  it('shows an error + diagnostics when /me returns non-2xx', async () => {
    vi.spyOn(global, 'fetch').mockResolvedValue(
      new Response('{"error":{"code":"CONFLICT","message":"STORE_NOT_RESOLVED"}}', {
        status: 409,
      }),
    );

    await act(async () => {
      render(
        <MemoryRouter initialEntries={['/comment']}>
          <CommentPage />
        </MemoryRouter>,
      );
    });

    await waitFor(() =>
      expect(screen.getByRole('heading', { name: /error/i })).toBeInTheDocument(),
    );
    expect(screen.getByRole('alert')).toHaveTextContent(/\/me failed: 409/);
    expect(screen.getByText(/Diagnostics/)).toBeInTheDocument();
  });
});
