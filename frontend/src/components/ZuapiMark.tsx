/**
 * Icono de Zuapi en una caja de 64x64: una Z con diagonal de rayo y la esquina
 * doblada de una hoja. Es el mismo trazo que ICON_POINTS en
 * backend/app/modules/pdf/watermark.py.
 */
export const ZUAPI_MARK_PATH =
  "M10 8H44L54 18V22L38 34H50L28 48H54V56H10V42L26 30H14L36 16H10Z";

export default function ZuapiMark({ size = 24 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" fill="currentColor" aria-hidden="true">
      <path d={ZUAPI_MARK_PATH} />
    </svg>
  );
}
