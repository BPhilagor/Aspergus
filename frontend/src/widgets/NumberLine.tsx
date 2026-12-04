import type { KeyboardEvent, MouseEvent } from 'react';
import { useTranslation } from 'react-i18next';
import {
  DEFAULT_LINE_STEPS,
  LINE_HEIGHT,
  MARKER_RADIUS,
  MAX_LABELLED_TICKS,
  WIDGET_PADDING,
  WIDGET_WIDTH,
} from './constants';
import { scale, snap, type Range } from './geometry';

const AXIS_Y = LINE_HEIGHT / 2;
const TICK_SIZE = 8;
const LABEL_OFFSET = 26;

/** Props of `NumberLine`. */
export interface NumberLineProps {
  numbers: number[];
  answer: number | null;
  onPick?: (value: number) => void;
  formatValue: (value: number) => string;
}

/**
 * A number line from `min` to `max`. The student clicks it or uses the arrow
 * keys to choose the answer, which fills the answer field (FMT-06, SOLVE-06).
 *
 * @param props - Bound `[min, max, step?]`, the parsed answer, the pick handler
 *   (absent when read-only) and the number formatter.
 */
export function NumberLine({ numbers, answer, onPick, formatValue }: NumberLineProps) {
  const { t } = useTranslation();
  const [min = 0, max = 1, boundStep] = numbers;
  if (!(max > min)) return null;
  const range: Range = { min, max };
  const step = boundStep && boundStep > 0 ? boundStep : (max - min) / DEFAULT_LINE_STEPS;
  const pixels: Range = { min: WIDGET_PADDING, max: WIDGET_WIDTH - WIDGET_PADDING };
  const ticks = Array.from(
    { length: Math.round((max - min) / step) + 1 },
    (_, i) => min + i * step,
  );
  const labelEvery = Math.ceil(ticks.length / MAX_LABELLED_TICKS);
  const current = answer !== null && answer >= min && answer <= max ? answer : null;

  function pick(value: number) {
    onPick?.(snap(value, range, step));
  }

  function handleClick(event: MouseEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const x = ((event.clientX - box.left) / box.width) * WIDGET_WIDTH;
    pick(scale(x, pixels, range));
  }

  function handleKey(event: KeyboardEvent<SVGSVGElement>) {
    const base = current ?? min;
    const moves: Record<string, number> = {
      ArrowRight: base + step,
      ArrowUp: base + step,
      ArrowLeft: base - step,
      ArrowDown: base - step,
      Home: min,
      End: max,
    };
    const next = moves[event.key];
    if (next === undefined) return;
    event.preventDefault();
    pick(next);
  }

  const interactive = onPick !== undefined;
  return (
    <div className="flex flex-col gap-1">
      <svg
        viewBox={`0 0 ${WIDGET_WIDTH} ${LINE_HEIGHT}`}
        className={`w-full max-w-md ${interactive ? 'cursor-pointer' : ''}`}
        role={interactive ? 'slider' : 'img'}
        tabIndex={interactive ? 0 : undefined}
        aria-label={t('widgets.numberLine', { min: formatValue(min), max: formatValue(max) })}
        aria-valuemin={interactive ? min : undefined}
        aria-valuemax={interactive ? max : undefined}
        aria-valuenow={interactive ? (current ?? undefined) : undefined}
        onClick={interactive ? handleClick : undefined}
        onKeyDown={interactive ? handleKey : undefined}
      >
        <line
          x1={pixels.min}
          x2={pixels.max}
          y1={AXIS_Y}
          y2={AXIS_Y}
          className="stroke-slate-500"
          strokeWidth={2}
        />
        {ticks.map((tick, index) => {
          const x = scale(tick, range, pixels);
          return (
            <g key={index}>
              <line
                x1={x}
                x2={x}
                y1={AXIS_Y - TICK_SIZE / 2}
                y2={AXIS_Y + TICK_SIZE / 2}
                className="stroke-slate-500"
              />
              {index % labelEvery === 0 && (
                <text x={x} y={AXIS_Y + LABEL_OFFSET} textAnchor="middle" className="text-xs">
                  {formatValue(tick)}
                </text>
              )}
            </g>
          );
        })}
        {current !== null && (
          <circle
            cx={scale(current, range, pixels)}
            cy={AXIS_Y}
            r={MARKER_RADIUS}
            className="fill-accent"
          />
        )}
      </svg>
      {interactive && <p className="text-xs text-slate-500">{t('widgets.pickHint')}</p>}
    </div>
  );
}
