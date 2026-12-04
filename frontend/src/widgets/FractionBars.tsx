import { useTranslation } from 'react-i18next';
import { toFractions } from './geometry';
import { BAR_GAP, BAR_HEIGHT, BAR_LABEL_WIDTH, MAX_BAR_UNITS, WIDGET_WIDTH } from './constants';

/**
 * Fractions as bars split into equal parts, plus a bar following the
 * student's typed answer (FMT-06, SOLVE-06).
 *
 * @param props.numbers - Bound values: numerator/denominator pairs.
 * @param props.answer - Parsed answer, or `null`.
 */
export function FractionBars({ numbers, answer }: { numbers: number[]; answer: number | null }) {
  const { t } = useTranslation();
  const fractions = toFractions(numbers);
  const shown = answer !== null && answer >= 0 && answer <= MAX_BAR_UNITS ? answer : null;
  const units = Math.max(
    1,
    Math.ceil(Math.max(shown ?? 0, ...fractions.map((f) => f.numerator / f.denominator))),
  );
  const unitWidth = (WIDGET_WIDTH - BAR_LABEL_WIDTH) / units;
  const rows = fractions.length + (shown === null ? 0 : 1);
  const height = rows * (BAR_HEIGHT + BAR_GAP);
  const label = fractions.map((f) => `${f.numerator}/${f.denominator}`).join(', ');
  return (
    <svg
      viewBox={`0 0 ${WIDGET_WIDTH} ${height}`}
      role="img"
      aria-label={t('widgets.fractionBars', { list: label })}
      className="w-full max-w-md"
    >
      {fractions.map((fraction, row) => {
        const y = row * (BAR_HEIGHT + BAR_GAP);
        const parts = Math.max(fraction.numerator, fraction.denominator);
        const partWidth = unitWidth / fraction.denominator;
        return (
          <g key={row}>
            <text x={0} y={y + BAR_HEIGHT * 0.7} className="fill-slate-700 text-sm">
              {fraction.numerator}/{fraction.denominator}
            </text>
            {Array.from({ length: parts }, (_, part) => (
              <rect
                key={part}
                x={BAR_LABEL_WIDTH + part * partWidth}
                y={y}
                width={partWidth}
                height={BAR_HEIGHT}
                className={`stroke-white ${part < fraction.numerator ? 'fill-accent' : 'fill-slate-200'}`}
              />
            ))}
          </g>
        );
      })}
      {shown !== null && (
        <g>
          <text
            x={0}
            y={fractions.length * (BAR_HEIGHT + BAR_GAP) + BAR_HEIGHT * 0.7}
            className="fill-slate-700 text-xs"
          >
            {t('widgets.yourAnswer')}
          </text>
          <rect
            x={BAR_LABEL_WIDTH}
            y={fractions.length * (BAR_HEIGHT + BAR_GAP)}
            width={unitWidth * units}
            height={BAR_HEIGHT}
            className="fill-slate-100"
          />
          <rect
            x={BAR_LABEL_WIDTH}
            y={fractions.length * (BAR_HEIGHT + BAR_GAP)}
            width={unitWidth * shown}
            height={BAR_HEIGHT}
            className="fill-amber-400"
          />
        </g>
      )}
    </svg>
  );
}
