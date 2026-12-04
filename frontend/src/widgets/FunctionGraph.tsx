import { useTranslation } from 'react-i18next';
import {
  GRAPH_HEIGHT,
  GRAPH_SAMPLES,
  GRAPH_X_RANGE,
  GRAPH_Y_LIMIT,
  MARKER_RADIUS,
  WIDGET_PADDING,
  WIDGET_WIDTH,
} from './constants';
import { describePolynomial, polynomial, scale, type Range } from './geometry';

/**
 * Graph of a polynomial, with the point of the student's answer on the curve
 * (for example, to check a root) (FMT-06, SOLVE-06).
 *
 * @param props.coefficients - Bound coefficients, highest degree first.
 * @param props.answer - Parsed answer (an x value), or `null`.
 */
export function FunctionGraph({
  coefficients,
  answer,
}: {
  coefficients: number[];
  answer: number | null;
}) {
  const { t } = useTranslation();
  const xRange: Range = { min: -GRAPH_X_RANGE, max: GRAPH_X_RANGE };
  const samples = Array.from({ length: GRAPH_SAMPLES + 1 }, (_, i) => {
    const x = scale(i, { min: 0, max: GRAPH_SAMPLES }, xRange);
    return { x, y: polynomial(coefficients, x) };
  });
  const clip = (y: number) => Math.max(-GRAPH_Y_LIMIT, Math.min(GRAPH_Y_LIMIT, y));
  const ys = samples.map((p) => clip(p.y));
  const yMax = Math.max(1, ...ys.map(Math.abs));
  const yRange: Range = { min: -yMax, max: yMax };
  const px: Range = { min: WIDGET_PADDING, max: WIDGET_WIDTH - WIDGET_PADDING };
  const py: Range = { min: GRAPH_HEIGHT - WIDGET_PADDING, max: WIDGET_PADDING };
  const points = samples
    .map((p) => `${scale(p.x, xRange, px)},${scale(clip(p.y), yRange, py)}`)
    .join(' ');
  const showAnswer = answer !== null && Math.abs(answer) <= GRAPH_X_RANGE;
  const answerY = showAnswer ? clip(polynomial(coefficients, answer)) : 0;
  return (
    <svg
      viewBox={`0 0 ${WIDGET_WIDTH} ${GRAPH_HEIGHT}`}
      role="img"
      aria-label={t('widgets.functionGraph', { expression: describePolynomial(coefficients) })}
      className="w-full max-w-md"
    >
      <line
        x1={px.min}
        x2={px.max}
        y1={scale(0, yRange, py)}
        y2={scale(0, yRange, py)}
        className="stroke-slate-300"
      />
      <line
        x1={scale(0, xRange, px)}
        x2={scale(0, xRange, px)}
        y1={py.min}
        y2={py.max}
        className="stroke-slate-300"
      />
      <polyline points={points} fill="none" className="stroke-accent" strokeWidth={2} />
      {showAnswer && (
        <circle
          cx={scale(answer, xRange, px)}
          cy={scale(answerY, yRange, py)}
          r={MARKER_RADIUS}
          className="fill-amber-400 stroke-slate-700"
        />
      )}
    </svg>
  );
}
