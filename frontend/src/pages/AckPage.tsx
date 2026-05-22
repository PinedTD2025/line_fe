import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import liff from '@line/liff';

type Status = 'loading' | 'success' | 'error';

interface State {
  status: Status;
  ackId?: number;
  errorMessage?: string;
  diagnostics?: Record<string, unknown>;
}

interface ChatContext {
  chat_type?: string;
  chat_id?: string;
  store_id?: string;
}

interface AckParams {
  storeId?: string;
  buttonId?: string;
  devUserId?: string;
}

const ACK_URL = '/api/v1/acknowledgements/liff';

export default function AckPage() {
  const [state, setState] = useState<State>({ status: 'loading' });
  const [searchParams] = useSearchParams();
  // Guard against React StrictMode's double-invocation of effects in dev
  // (and Fast Refresh re-mounts during HMR) so we POST exactly once per
  // page mount — otherwise the two calls generate different
  // `client_timestamp`s and bypass the idempotency unique constraint,
  // landing two rows for the same user click.
  const firedRef = useRef(false);

  useEffect(() => {
    if (firedRef.current) return;
    firedRef.current = true;

    const params: AckParams = {
      storeId: searchParams.get('storeId') ?? undefined,
      buttonId: searchParams.get('buttonId') ?? undefined,
      devUserId: searchParams.get('devUserId') ?? undefined,
    };
    void runAck(setState, params);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <main>
      {state.status === 'loading' && <p>Acknowledging…</p>}
      {state.status === 'success' && (
        <>
          <h1>Acknowledged</h1>
          <p>
            ขอบคุณ — ระบบบันทึกการคลิกของคุณแล้ว (#{state.ackId}).
          </p>
        </>
      )}
      {state.status === 'error' && (
        <>
          <h1>Error</h1>
          <p role="alert">
            {state.errorMessage && state.errorMessage.length > 0
              ? state.errorMessage
              : 'Unknown error (see Diagnostics below or server logs).'}
          </p>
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
        </>
      )}
    </main>
  );
}

async function runAck(setState: (s: State) => void, params: AckParams): Promise<void> {
  try {
    const liffId = (import.meta.env.VITE_LIFF_ID as string | undefined) ?? '';

    // liff.init is safe to call in any browser; it just won't have a real
    // LIFF session outside of the LINE WebView. LIFFBootstrap typically
    // calls init at the app root, but we call it here too defensively (it's
    // idempotent) so this page works even if mounted without the wrapper.
    let liffInitError: string | undefined;
    if (liffId) {
      try {
        await liff.init({ liffId });
      } catch (err) {
        liffInitError = err instanceof Error ? err.message : String(err);
      }
    }

    const { storeId, buttonId, devUserId } = params;

    const idToken = safeGetIDToken();
    const chatCtx = safeGetChatContext();

    // If we're inside LINE but still got no token, almost always missing
    // openid scope on the LIFF app. Surface this before we 401.
    if (!idToken && !devUserId) {
      const inClient = safeIsInClient();
      const reason = liffInitError
        ? `liff.init() failed: ${liffInitError}`
        : inClient
          ? "No LIFF ID token returned by liff.getIDToken(). Most likely cause: the LIFF app is missing the 'openid' scope (LINE Developers console → LIFF app → Scopes → tick 'openid')."
          : 'Not running inside the LINE app. Open the LIFF link from within a LINE chat (or append ?devUserId=Uxxx for offline testing).';
      // eslint-disable-next-line no-console
      console.error('AckPage early-return', { reason, liffInitError, inClient, idToken, devUserId });
      setState({
        status: 'error',
        errorMessage: reason,
        diagnostics: {
          stage: 'pre-flight',
          liffInitError: liffInitError ?? null,
          inClient,
          hasIdToken: Boolean(idToken),
          hasDevUserId: Boolean(devUserId),
          chatContext: chatCtx,
        },
      });
      return;
    }

    const context: Record<string, string> = { ...chatCtx };
    if (storeId) context.store_id = storeId;

    const body = {
      button_id: buttonId,
      context: Object.keys(context).length > 0 ? context : undefined,
      client_timestamp: new Date().toISOString(),
    };

    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (idToken) headers['Authorization'] = `Bearer ${idToken}`;

    const url = devUserId
      ? `${ACK_URL}?devUserId=${encodeURIComponent(devUserId)}`
      : ACK_URL;

    const resp = await fetch(url, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
    });

    if (!resp.ok) {
      const text = await resp.text();
      throw new Error(`ack failed: ${resp.status} ${text}`);
    }

    const data = (await resp.json()) as { ack_id: number };
    setState({ status: 'success', ackId: data.ack_id });

    // If we're inside the LINE in-app browser, close the window after a beat
    // so the user lands back in the chat. Outside LIFF this is a no-op.
    setTimeout(() => {
      try {
        if (typeof liff.isInClient === 'function' && liff.isInClient()) {
          liff.closeWindow();
        }
      } catch {
        // ignore
      }
    }, 1500);
  } catch (err) {
    const message = (err instanceof Error ? err.message : String(err)) || '(no message)';
    // eslint-disable-next-line no-console
    console.error('AckPage caught', err);
    setState({
      status: 'error',
      errorMessage: message,
      diagnostics: {
        stage: 'thrown',
        errorName: err instanceof Error ? err.name : typeof err,
        errorMessage: message,
        errorStack: err instanceof Error ? err.stack : undefined,
      },
    });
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

function safeIsInClient(): boolean {
  try {
    return typeof liff.isInClient === 'function' && liff.isInClient();
  } catch {
    return false;
  }
}

function safeGetChatContext(): ChatContext {
  try {
    const ctx = liff.getContext();
    if (!ctx) return {};
    const out: ChatContext = { chat_type: ctx.type };
    // Different chat types expose different id fields; pick whichever is set.
    const anyCtx = ctx as unknown as Record<string, string | undefined>;
    out.chat_id = anyCtx.groupId ?? anyCtx.roomId ?? anyCtx.utouId;
    if (!out.chat_id) delete out.chat_id;
    return out;
  } catch {
    return {};
  }
}
