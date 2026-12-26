// One jigsaw piece with a word on it: a knob on the right that fits the socket on
// the left of the next piece. Pieces placed side by side with no gap lock together.

const HEIGHT = 44;
export const KNOB = 9; // how far the knob sticks out

/** Wide enough for the label, so the outline can be drawn without measuring text. */
export function pieceWidth(label: string): number {
  return Math.round(40 + label.length * 8.1);
}

function outline(w: number, first: boolean): string {
  const mid = HEIGHT / 2;
  const knob = `L${w} ${mid - 5} C${w + 3} ${mid - 13} ${w + KNOB} ${mid - 8} ${w + KNOB} ${mid} C${w + KNOB} ${mid + 8} ${w + 3} ${mid + 13} ${w} ${mid + 5}`;
  const socket = `L0 ${mid + 5} C3 ${mid + 13} ${KNOB} ${mid + 8} ${KNOB} ${mid} C${KNOB} ${mid - 8} 3 ${mid - 13} 0 ${mid - 5}`;
  return `M0 0 L${w} 0 ${knob} L${w} ${HEIGHT} L0 ${HEIGHT} ${first ? "" : socket} Z`;
}

const LOOK = {
  loose: { fill: "var(--color-paper)", stroke: "var(--color-ink)", dash: undefined, text: "text-ink" },
  placed: { fill: "var(--color-found)", stroke: "var(--color-ink)", dash: undefined, text: "text-ink" },
  missing: { fill: "transparent", stroke: "var(--ramp-3)", dash: "5 4", text: "text-[#e58c46]" },
};

export function PuzzlePiece({
  label,
  look,
  first = false,
}: {
  label: string;
  look: keyof typeof LOOK;
  first?: boolean; // the start of a row has a straight left edge
}) {
  const w = pieceWidth(label);
  const { fill, stroke, dash, text } = LOOK[look];
  return (
    <span className="relative block" style={{ width: w, height: HEIGHT }}>
      <svg
        aria-hidden
        width={w + KNOB + 1}
        height={HEIGHT}
        className="absolute inset-0 overflow-visible"
      >
        <path
          d={outline(w, first)}
          fill={fill}
          stroke={stroke}
          strokeWidth={look === "missing" ? 2 : 1.25}
          strokeDasharray={dash}
          strokeLinejoin="round"
        />
      </svg>
      <span
        className={`relative flex h-full items-center justify-center pl-2 text-[0.9rem] font-medium whitespace-nowrap ${text}`}
      >
        {label}
      </span>
    </span>
  );
}
