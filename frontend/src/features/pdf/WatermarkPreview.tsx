import { ZUAPI_MARK_PATH } from "../../components/ZuapiMark";

export type WatermarkLayout = "center" | "tile" | "corner";

interface WatermarkPreviewProps {
  text: string;
  icon: boolean;
  layout: WatermarkLayout;
}

/* Hoja A4 en puntos. Las proporciones siguen a backend/app/modules/pdf/watermark.py. */
const WIDTH = 595;
const HEIGHT = 842;
const LINES = [500, 470, 490, 300, 0, 495, 480, 500, 460, 210, 0, 490, 500, 475, 495, 350];

/** Ancho aproximado de un texto en Helvetica negrita. */
const textWidth = (text: string, size: number) => text.length * size * 0.57;

const fit = (text: string, wanted: number, max: number) =>
  Math.min(wanted, wanted * (max / Math.max(textWidth(text, wanted), 1)));

function Icon({ x, y, size }: { x: number; y: number; size: number }) {
  return <path d={ZUAPI_MARK_PATH} transform={`translate(${x} ${y}) scale(${size / 64})`} />;
}

function Row({ x, y, iconSize, size, text, icon }: {
  x: number;
  y: number;
  iconSize: number;
  size: number;
  text: string;
  icon: boolean;
}) {
  return (
    <>
      {icon && <Icon x={x} y={y} size={iconSize} />}
      {text && (
        <text x={x + (icon ? iconSize * 1.1 : 0)} y={y + iconSize / 2 + size * 0.36} fontSize={size}>
          {text}
        </text>
      )}
    </>
  );
}

function rowWidth(text: string, icon: boolean, iconSize: number, size: number) {
  return textWidth(text, size) + (icon ? iconSize * (text ? 1.1 : 1) : 0);
}

function CenterMark({ text, icon }: { text: string; icon: boolean }) {
  const iconSize = icon ? WIDTH * 0.5 : 0;
  const size = text ? fit(text, WIDTH * (icon ? 0.09 : 0.16), WIDTH * 0.84) : 0;
  const top = (HEIGHT - iconSize - size) / 2;
  return (
    <>
      {icon && <Icon x={(WIDTH - iconSize) / 2} y={top} size={iconSize} />}
      {text && (
        <text x={WIDTH / 2} y={top + iconSize + size * 0.85} fontSize={size} textAnchor="middle">
          {text}
        </text>
      )}
    </>
  );
}

function CornerMark({ text, icon }: { text: string; icon: boolean }) {
  const iconSize = WIDTH * 0.075;
  const margin = WIDTH * 0.04;
  const size = fit(text, iconSize * 0.5, WIDTH - 2 * margin - (icon ? iconSize * 1.1 : 0));
  const x = WIDTH - margin - rowWidth(text, icon, iconSize, size);
  return <Row {...{ x, y: HEIGHT - margin - iconSize, iconSize, size, text, icon }} />;
}

function TileMark({ text, icon }: { text: string; icon: boolean }) {
  const iconSize = WIDTH * 0.11;
  const size = iconSize * 0.42;
  const stepX = rowWidth(text, icon, iconSize, size) + iconSize * 1.2;
  const stepY = iconSize * 2.1;
  const radius = Math.hypot(WIDTH, HEIGHT) / 2;
  const rows = Math.ceil(radius / stepY);
  const columns = Math.ceil(radius / stepX) + 1;
  const cells = [];
  for (let row = -rows; row <= rows; row += 1) {
    for (let column = -columns; column <= columns; column += 1) {
      const x = (column + (row % 2 ? 0.5 : 0)) * stepX - (stepX - iconSize * 1.2) / 2;
      const y = row * stepY - iconSize / 2;
      cells.push(<Row key={`${row}:${column}`} {...{ x, y, iconSize, size, text, icon }} />);
    }
  }
  return <g transform={`translate(${WIDTH / 2} ${HEIGHT / 2}) rotate(-30)`}>{cells}</g>;
}

const MARKS = { center: CenterMark, tile: TileMark, corner: CornerMark };

/** Hoja de ejemplo con la marca de agua tal como quedara en cada pagina. */
export default function WatermarkPreview({ text, icon, layout }: WatermarkPreviewProps) {
  const Mark = MARKS[layout];
  return (
    <svg
      className="sheet-preview"
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      role="img"
      aria-label="Vista previa de la marca de agua"
    >
      <g className="sheet-preview__lines">
        <rect x="47" y="70" width="270" height="24" rx="4" />
        {LINES.map((width, index) => (
          <rect key={index} x="47" y={130 + index * 40} width={width} height="11" rx="3" />
        ))}
      </g>
      <g className={`sheet-preview__mark sheet-preview__mark--${layout}`}>
        <Mark text={text} icon={icon} />
      </g>
    </svg>
  );
}
