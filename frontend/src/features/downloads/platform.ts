export type Platform = "windows" | "android" | "ios";

declare global {
  interface Window {
    /** La define la app de Windows antes de cargar la pagina. */
    __ZUAPI_APP__?: boolean;
  }
  interface Navigator {
    /** Solo Safari en iOS: true si se abrio desde la pantalla de inicio. */
    standalone?: boolean;
  }
}

export function detectPlatform(): Platform | null {
  const ua = navigator.userAgent;
  if (/android/i.test(ua)) return "android";
  if (/iphone|ipad|ipod/i.test(ua)) return "ios";
  // iPadOS se presenta como un Mac, pero con pantalla tactil.
  if (/macintosh/i.test(ua) && navigator.maxTouchPoints > 1) return "ios";
  if (/windows nt/i.test(ua)) return "windows";
  return null;
}

/** True si la pagina corre dentro de la app instalada y no en una pestana. */
export function isInstalledApp(): boolean {
  return (
    window.__ZUAPI_APP__ === true ||
    /ZuapiApp\//.test(navigator.userAgent) ||
    navigator.standalone === true ||
    window.matchMedia?.("(display-mode: standalone)").matches === true
  );
}
