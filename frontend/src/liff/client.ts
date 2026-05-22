/**
 * Typed LIFF client wrapper.
 *
 * Phase 0: uninitialized — the real `liff.init()` call lands in Phase 2 with
 * the comment form. This file exists so other code can import a stable shape
 * from day one.
 */

export interface LIFFProfile {
  userId: string;
  displayName?: string;
}

let initialized = false;

export async function initLIFF(_liffId: string): Promise<void> {
  // Phase 2 will call liff.init({ liffId }) and verify the token round-trip.
  initialized = true;
}

export function isInitialized(): boolean {
  return initialized;
}

export async function getProfile(): Promise<LIFFProfile> {
  throw new Error('LIFF profile fetch ships in Phase 2');
}

export async function getIDToken(): Promise<string> {
  throw new Error('LIFF ID token fetch ships in Phase 2');
}
