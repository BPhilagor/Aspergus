import { useState, type KeyboardEvent, type PointerEvent } from 'react';
import { useTranslation } from 'react-i18next';
import type { ProgressStage, SkillEvolution } from '../../api/types';
import {
  CHART_BOX,
  GRID_VALUES,
  layoutSeries,
  nearestAttempt,
  stageLabelKey,
  xOf,
  yOf,
  type ChartSeries,
} from './masteryChart';
import { toPercent } from './mastery';

/** Radius of a point marker (8 px wide) and of the highlighted one. */
const MARKER_RADIUS = 4;
const ACTIVE_MARKER_RADIUS = 5;
/** Most stage labels written under the x axis. */
const MAX_X_LABELS = 8;
/** Offset of the axis labels from the plot, in SVG units. */
const Y_LABEL_GAP = 6;
const X_LABEL_GAP = 16;
/** Tooltip offset from the crosshair, in pixels. */
const TOOLTIP_OFFSET_PX = 12;
/** Past this share of the width, the tooltip opens to the left of the crosshair. */
const TOOLTIP_FLIP_RATIO = 0.6;

/**
 * Stage indices that get a label under the x axis: evenly spaced, last one included.
 *
 * @param count - Number of stages on the axis.
 * @returns Indices from 0.
 */
function xLabelIndices(count: number): number[] {
  const step = Math.ceil(count / MAX_X_LABELS);
  const indices = Array.from({ length: count }, (_, index) => index).filter(
    (index) => index % step === 0,
  );
  return indices.includes(count - 1) ? indices : [...indices, count - 1];
}

/**
 * Hook returning a function that labels a stage: "Session", "Round 2", "Review 1",
 * or a short form for the x axis.
 *
 * @returns `(stage, short?) => label`, empty for a missing stage.
 */
function useStageLabel(): (stage: ProgressStage | undefined, short?: boolean) => string {
  const { t } = useTranslation();
  return (stage, short = false) => {
    if (!stage) return '';
    const { key, number } = stageLabelKey(stage);
    return t(short ? key.replace('stats.stage.', 'stats.stageShort.') : key, { number });
  };
}

/** Recessive gridlines at the band thresholds, with their labels, and the stage labels. */
function ChartGrid({ stages, count }: { stages: ProgressStage[]; count: number }) {
  const label = useStageLabel();
  return (
    <g className="text-slate-500" fontSize={11}>
      {GRID_VALUES.map((value) => (
        <g key={value}>
          <line
            x1={CHART_BOX.left}
            x2={CHART_BOX.width - CHART_BOX.right}
            y1={yOf(value)}
            y2={yOf(value)}
            className="stroke-slate-200"
            strokeWidth={1}
          />
          <text
            x={CHART_BOX.left - Y_LABEL_GAP}
            y={yOf(value)}
            textAnchor="end"
            dominantBaseline="middle"
            fill="currentColor"
          >
            {toPercent(value)} %
          </text>
        </g>
      ))}
      {xLabelIndices(count).map((index) => (
        <text
          key={index}
          x={xOf(index, count)}
          y={CHART_BOX.height - CHART_BOX.bottom + X_LABEL_GAP}
          textAnchor="middle"
          fill="currentColor"
        >
          {label(stages[index], true)}
        </text>
      ))}
    </g>
  );
}

/** One skill: a 2 px line with ringed point markers. */
function SeriesMarks({ series, active }: { series: ChartSeries; active: number | null }) {
  return (
    <g>
      {series.points.length > 1 && (
        <polyline
          points={series.points.map((point) => `${point.x},${point.y}`).join(' ')}
          fill="none"
          stroke={series.color}
          strokeWidth={2}
          strokeLinejoin="round"
          strokeLinecap="round"
        />
      )}
      {series.points.map((point, index) => (
        <circle
          key={index}
          cx={point.x}
          cy={point.y}
          r={point.stage === active ? ACTIVE_MARKER_RADIUS : MARKER_RADIUS}
          fill={series.color}
          stroke="white"
          strokeWidth={2}
        />
      ))}
    </g>
  );
}

/** Legend: a color swatch and the skill tag, in text ink. */
function ChartLegend({ series }: { series: ChartSeries[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-700">
      {series.map((item) => (
        <li key={item.skill} className="flex min-w-0 items-center gap-1.5">
          <span
            aria-hidden="true"
            className="h-0.5 w-4 shrink-0 rounded-full"
            style={{ backgroundColor: item.color }}
          />
          <span className="font-mono wrap-anywhere">{item.skill}</span>
        </li>
      ))}
    </ul>
  );
}

interface TooltipProps {
  series: ChartSeries[];
  stages: ProgressStage[];
  active: number;
  count: number;
}

/** Values of every skill at the stage under the crosshair. */
function ChartTooltip({ series, stages, active, count }: TooltipProps) {
  const label = useStageLabel();
  const ratio = xOf(active, count) / CHART_BOX.width;
  const side =
    ratio > TOOLTIP_FLIP_RATIO
      ? { right: `calc(${(1 - ratio) * 100}% + ${TOOLTIP_OFFSET_PX}px)` }
      : { left: `calc(${ratio * 100}% + ${TOOLTIP_OFFSET_PX}px)` };
  const rows = series.flatMap((item) => {
    const point = item.points.find((candidate) => candidate.stage === active);
    return point ? [{ ...item, value: point.value }] : [];
  });
  return (
    <div
      className="pointer-events-none absolute top-0 z-10 rounded-lg bg-white px-3 py-2 text-xs text-slate-800 shadow-md ring-1 ring-slate-200"
      style={side}
    >
      <p className="mb-1 font-medium">{label(stages[active])}</p>
      <ul className="flex flex-col gap-0.5">
        {rows.map((item) => (
          <li key={item.skill} className="flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className="h-2 w-2 shrink-0 rounded-full"
              style={{ backgroundColor: item.color }}
            />
            <span className="font-mono">{item.skill}</span>
            <span className="ml-auto pl-2 tabular-nums">{toPercent(item.value)} %</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

interface EvolutionTableProps {
  stages: ProgressStage[];
  evolution: SkillEvolution[];
}

/** The same numbers as a table, for screen readers and colour-blind readers. */
function EvolutionTable({ stages, evolution }: EvolutionTableProps) {
  const { t } = useTranslation();
  const label = useStageLabel();
  const attempts = stages.map((_, index) => index);
  return (
    <details className="text-sm">
      <summary className="cursor-pointer text-accent underline">
        {t('stats.evolutionTable')}
      </summary>
      <div className="mt-2 overflow-x-auto">
        <table className="text-left tabular-nums">
          <thead>
            <tr>
              <th scope="col" className="pr-3 font-medium">
                {t('stats.skill')}
              </th>
              {attempts.map((index) => (
                <th key={index} scope="col" className="px-1 font-medium whitespace-nowrap">
                  {label(stages[index])}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {evolution.map((series) => (
              <tr key={series.skill}>
                <th scope="row" className="pr-3 font-mono font-normal">
                  {series.skill}
                </th>
                {attempts.map((index) => {
                  const value = series.mastery[index];
                  return (
                    <td key={index} className="px-1 text-slate-700">
                      {value === undefined || value === null ? '' : `${toPercent(value)} %`}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

interface MasteryChartProps {
  stages: ProgressStage[];
  evolution: SkillEvolution[];
}

/**
 * Line chart of the student's mastery of each skill at the end of each stage of a
 * session: the first pass, later rounds and reviews (STAT-04, D-59). One line per
 * skill, gridlines at the band thresholds, a crosshair tooltip on hover or with the
 * arrow keys, and a table view.
 *
 * @param props.stages - Stages in the order the student went through them.
 * @param props.evolution - Mastery series per skill, aligned with the stages.
 */
export function MasteryChart({ stages, evolution }: MasteryChartProps) {
  const { t } = useTranslation();
  const [active, setActive] = useState<number | null>(null);
  const count = Math.max(1, stages.length);
  const series = layoutSeries(evolution, count);

  function handlePointer(event: PointerEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const x = ((event.clientX - box.left) / box.width) * CHART_BOX.width;
    setActive(nearestAttempt(x, count));
  }

  function handleKey(event: KeyboardEvent<SVGSVGElement>) {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (step === undefined) return;
    event.preventDefault();
    setActive((current) => Math.min(count - 1, Math.max(0, (current ?? count - 1) + step)));
  }

  return (
    <figure className="flex min-w-0 flex-col gap-2">
      <ChartLegend series={series} />
      <div className="relative">
        <svg
          viewBox={`0 0 ${CHART_BOX.width} ${CHART_BOX.height}`}
          className="w-full touch-none focus-visible:outline-2 focus-visible:outline-accent"
          role="img"
          aria-label={t('stats.evolutionCaption')}
          tabIndex={0}
          onPointerMove={handlePointer}
          onPointerLeave={() => setActive(null)}
          onKeyDown={handleKey}
          onBlur={() => setActive(null)}
        >
          <ChartGrid stages={stages} count={count} />
          {active !== null && (
            <line
              x1={xOf(active, count)}
              x2={xOf(active, count)}
              y1={CHART_BOX.top}
              y2={CHART_BOX.height - CHART_BOX.bottom}
              className="stroke-slate-400"
              strokeWidth={1}
            />
          )}
          {series.map((item) => (
            <SeriesMarks key={item.skill} series={item} active={active} />
          ))}
        </svg>
        {active !== null && (
          <ChartTooltip series={series} stages={stages} active={active} count={count} />
        )}
      </div>
      <figcaption className="text-xs text-slate-500">{t('stats.evolutionCaption')}</figcaption>
      <EvolutionTable stages={stages} evolution={evolution} />
    </figure>
  );
}
