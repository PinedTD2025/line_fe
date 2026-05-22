import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import liff from '@line/liff';

type Phase = 'loading' | 'ready' | 'submitting' | 'success' | 'error';

interface MeResponse {
  line_user_id: string;
  store: { code: string; name: string };
  submission_date: string;
  shift: 'morning' | 'afternoon';
}

interface State {
  phase: Phase;
  me?: MeResponse;
  body: string;
  shiftOverride: '' | 'morning' | 'afternoon';
  lastCommentId?: number;
  errorMessage?: string;
  diagnostics?: Record<string, unknown>;
}

const ME_URL = '/api/v1/me';
const COMMENTS_URL = '/api/v1/comments';
const MAX_BODY = 2000;

export default function CommentPage() {
  const [searchParams] = useSearchParams();
  const [state, setState] = useState<State>({
    phase: 'loading',
    body: '',
    shiftOverride: '',
  });
  const loadedRef = useRef(false);

  useEffect(() => {
    if (loadedRef.current) return;
    loadedRef.current = true;
    void loadMe(setState, searchParams);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <main style={{ padding: 16, maxWidth: 640, margin: '0 auto' }}>
      <h1>Comment</h1>

      {state.phase === 'loading' && <p>Loading context…</p>}

      {state.phase === 'error' && (
        <ErrorView state={state} onRetry={() => loadMe(setState, searchParams)} />
      )}

      {(state.phase === 'ready' || state.phase === 'submitting') && state.me && (
        <CommentForm
          state={state}
          onChangeBody={(v) => setState((s) => ({ ...s, body: v }))}
          onChangeShiftOverride={(v) => setState((s) => ({ ...s, shiftOverride: v }))}
          onSubmit={() => void submitComment(state, setState, searchParams)}
        />
      )}

      {state.phase === 'success' && state.me && (
        <SuccessView
          state={state}
          onAnother={() =>
            setState((s) => ({
              ...s,
              phase: 'ready',
              body: '',
              shiftOverride: '',
              lastCommentId: undefined,
              errorMessage: undefined,
              diagnostics: undefined,
            }))
          }
        />
      )}
    </main>
  );
}

function ShiftBadge({
  shift,
  overridden,
}: {
  shift: 'morning' | 'afternoon';
  overridden?: boolean;
}) {
  const bg = shift === 'morning' ? '#fff4d6' : '#dde3ff';
  const fg = shift === 'morning' ? '#7a5a00' : '#27336e';
  return (
    <span
      style={{
        display: 'inline-block',
        background: bg,
        color: fg,
        borderRadius: 999,
        padding: '2px 10px',
        fontSize: 12,
        fontWeight: 600,
      }}
    >
      {shift}
      {overridden ? ' (override)' : ''}
    </span>
  );
}

interface FormProps {
  state: State;
  onChangeBody: (v: string) => void;
  onChangeShiftOverride: (v: '' | 'morning' | 'afternoon') => void;
  onSubmit: () => void;
}

function CommentForm({ state, onChangeBody, onChangeShiftOverride, onSubmit }: FormProps) {
  const remaining = MAX_BODY - state.body.length;
  const disabled =
    state.phase === 'submitting' || state.body.trim().length === 0 || remaining < 0;
  const effectiveShift = (state.shiftOverride || state.me!.shift) as
    | 'morning'
    | 'afternoon';

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit();
      }}
    >
      <p style={{ color: '#555', marginBottom: 12 }}>
        Store: <strong>{state.me!.store.name}</strong> ({state.me!.store.code}) ·{' '}
        Date: <strong>{state.me!.submission_date}</strong> ·{' '}
        <ShiftBadge shift={effectiveShift} overridden={Boolean(state.shiftOverride)} />
      </p>

      <label htmlFor="comment-body" style={{ display: 'block', fontWeight: 600 }}>
        Comment
      </label>
      <textarea
        id="comment-body"
        value={state.body}
        onChange={(e) => onChangeBody(e.target.value)}
        rows={6}
        maxLength={MAX_BODY + 50 /* allow overflow so the counter can warn */}
        placeholder="Type your comment here…"
        style={{
          width: '100%',
          fontFamily: 'inherit',
          fontSize: 15,
          padding: 10,
          boxSizing: 'border-box',
          borderRadius: 6,
          border: '1px solid #ccc',
        }}
      />
      <div
        style={{
          textAlign: 'right',
          color: remaining < 0 ? '#c00' : '#888',
          fontSize: 12,
          marginTop: 4,
        }}
      >
        {state.body.length} / {MAX_BODY}
      </div>

      <details style={{ marginTop: 12 }}>
        <summary>Override shift (optional)</summary>
        <div style={{ marginTop: 8 }}>
          <label>
            <input
              type="radio"
              name="shiftOverride"
              value=""
              checked={state.shiftOverride === ''}
              onChange={() => onChangeShiftOverride('')}
            />{' '}
            Auto ({state.me!.shift})
          </label>{' '}
          <label>
            <input
              type="radio"
              name="shiftOverride"
              value="morning"
              checked={state.shiftOverride === 'morning'}
              onChange={() => onChangeShiftOverride('morning')}
            />{' '}
            Morning
          </label>{' '}
          <label>
            <input
              type="radio"
              name="shiftOverride"
              value="afternoon"
              checked={state.shiftOverride === 'afternoon'}
              onChange={() => onChangeShiftOverride('afternoon')}
            />{' '}
            Afternoon
          </label>
        </div>
      </details>

      <button
        type="submit"
        disabled={disabled}
        style={{
          marginTop: 16,
          padding: '10px 18px',
          borderRadius: 6,
          border: 'none',
          background: disabled ? '#bbb' : '#06c755',
          color: 'white',
          fontWeight: 600,
          fontSize: 15,
          cursor: disabled ? 'not-allowed' : 'pointer',
        }}
      >
        {state.phase === 'submitting' ? 'Sending…' : 'Submit'}
      </button>
    </form>
  );
}

function SuccessView({ state, onAnother }: { state: State; onAnother: () => void }) {
  return (
    <>
      <h2 style={{ color: '#06c755' }}>Submitted</h2>
      <p>
        ขอบคุณ — comment #{state.lastCommentId} saved for{' '}
        <strong>{state.me!.store.name}</strong> ({state.me!.submission_date}).
      </p>
      <button
        onClick={onAnother}
        style={{
          marginTop: 8,
          padding: '8px 14px',
          borderRadius: 6,
          border: '1px solid #06c755',
          background: 'white',
          color: '#06c755',
          fontWeight: 600,
          cursor: 'pointer',
        }}
      >
        Submit another
      </button>
    </>
  );
}

function ErrorView({ state, onRetry }: { state: State; onRetry: () => void }) {
  return (
    <>
      <h2 style={{ color: '#c00' }}>Error</h2>
      <p role="alert">{state.errorMessage || 'Unknown error'}</p>
      {state.diagnostics && (
        <details open style={{ marginTop: 12 }}>
          <summary>Diagnostics</summary>
          <pre
            style={{
              whiteSpace: 'pre-wrap',
              wordBreak: 'break-word',
              fontSize: 12,
              background: '#f5f5f5',
              padding: 8,
              borderRadius: 6,
            }}
          >
            {JSON.stringify(state.diagnostics, null, 2)}
          </pre>
        </details>
      )}
      <button
        onClick={onRetry}
        style={{
          marginTop: 12,
          padding: '8px 14px',
          borderRadius: 6,
          border: '1px solid #888',
          background: 'white',
          cursor: 'pointer',
        }}
      >
        Retry
      </button>
    </>
  );
}

async function loadMe(
  setState: (s: State | ((prev: State) => State)) => void,
  searchParams: URLSearchParams,
): Promise<void> {
  setState((s) => ({
    ...s,
    phase: 'loading',
    errorMessage: undefined,
    diagnostics: undefined,
  }));
  try {
    const idToken = safeGetIDToken();
    const devUserId = searchParams.get('devUserId') ?? undefined;
    const storeId = searchParams.get('storeId') ?? undefined;

    const qs = new URLSearchParams();
    if (devUserId) qs.set('devUserId', devUserId);
    if (storeId) qs.set('storeId', storeId);
    const url = qs.toString() ? `${ME_URL}?${qs.toString()}` : ME_URL;

    const headers: Record<string, string> = {};
    if (idToken) headers['Authorization'] = `Bearer ${idToken}`;

    const r = await fetch(url, { headers });
    if (!r.ok) {
      const text = await r.text();
      throw new Error(`/me failed: ${r.status} ${text}`);
    }
    const me = (await r.json()) as MeResponse;
    setState((s) => ({ ...s, phase: 'ready', me }));
  } catch (err) {
    const message = (err instanceof Error ? err.message : String(err)) || '(no message)';
    // eslint-disable-next-line no-console
    console.error('CommentPage /me load failed', err);
    setState((s) => ({
      ...s,
      phase: 'error',
      errorMessage: message,
      diagnostics: {
        stage: '/me',
        errorName: err instanceof Error ? err.name : typeof err,
        errorMessage: message,
        hasIdToken: Boolean(safeGetIDToken()),
        hasDevUserId: Boolean(searchParams.get('devUserId')),
      },
    }));
  }
}

async function submitComment(
  state: State,
  setState: (s: State | ((prev: State) => State)) => void,
  searchParams: URLSearchParams,
): Promise<void> {
  setState((s) => ({
    ...s,
    phase: 'submitting',
    errorMessage: undefined,
    diagnostics: undefined,
  }));
  try {
    const idToken = safeGetIDToken();
    const devUserId = searchParams.get('devUserId') ?? undefined;
    const storeId = searchParams.get('storeId') ?? undefined;

    const qs = new URLSearchParams();
    if (devUserId) qs.set('devUserId', devUserId);
    if (storeId) qs.set('storeId', storeId);
    const url = qs.toString() ? `${COMMENTS_URL}?${qs.toString()}` : COMMENTS_URL;

    const body = {
      body: state.body,
      shift_override: state.shiftOverride || undefined,
    };

    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (idToken) headers['Authorization'] = `Bearer ${idToken}`;

    const r = await fetch(url, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
    });
    if (!r.ok) {
      const text = await r.text();
      throw new Error(`submit failed: ${r.status} ${text}`);
    }
    const { comment_id } = (await r.json()) as { comment_id: number };
    setState((s) => ({ ...s, phase: 'success', lastCommentId: comment_id }));
  } catch (err) {
    const message = (err instanceof Error ? err.message : String(err)) || '(no message)';
    // eslint-disable-next-line no-console
    console.error('CommentPage submit failed', err);
    setState((s) => ({
      ...s,
      phase: 'error',
      errorMessage: message,
      diagnostics: {
        stage: 'submit',
        errorName: err instanceof Error ? err.name : typeof err,
        errorMessage: message,
      },
    }));
  }
}

function safeGetIDToken(): string | undefined {
  try {
    const t = liff.getIDToken();
    return t ?? undefined;
  } catch {
    return undefined;
  }
}
