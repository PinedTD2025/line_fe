/**
 * Root-level LIFF bootstrapper.
 *
 * LIFF redirects `https://liff.line.me/<LIFF_ID>/foo?bar=baz` to
 * `<endpoint>/?liff.state=%2Ffoo%3Fbar%3Dbaz`. The LIFF SDK is supposed to
 * restore the original path during `liff.init()` via `history.replaceState`,
 * but React Router doesn't observe native history mutations — so we explicitly
 * `navigate()` to whatever the URL is once init completes (or to the
 * `liff.state` value directly if init failed and the param is still there).
 *
 * Without this, taps from a LINE Flex `uri` action land on the catch-all
 * route and never get to AckPage.
 */
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import liff from '@line/liff';

interface Props {
  children: React.ReactNode;
}

export default function LIFFBootstrap({ children }: Props) {
  const [ready, setReady] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    let cancelled = false;

    void (async () => {
      const liffId = (import.meta.env.VITE_LIFF_ID as string | undefined) ?? '';

      // Stash the state param BEFORE liff.init consumes it, so we can fall
      // back to manual navigation if init blows up.
      const initialState = new URLSearchParams(window.location.search).get('liff.state');

      if (liffId) {
        try {
          await liff.init({ liffId });
        } catch {
          // Pages will surface a friendly error in their own UI.
        }
      }

      // Re-read after init — if liff successfully restored, the param is gone
      // and window.location now points at the original path. Otherwise the
      // initial value is still on the URL.
      const stillThere = new URLSearchParams(window.location.search).get('liff.state');
      const target = stillThere ?? initialState;
      if (target && !cancelled) {
        navigate(target, { replace: true });
      } else if (!cancelled) {
        // No state — sync React Router to whatever URL is now (handles the
        // case where liff.init silently rewrote the URL).
        navigate(window.location.pathname + window.location.search, { replace: true });
      }

      if (!cancelled) setReady(true);
    })();

    return () => {
      cancelled = true;
    };
  }, [navigate]);

  if (!ready) return <p>Loading…</p>;
  return <>{children}</>;
}
