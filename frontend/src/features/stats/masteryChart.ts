import type { ProgressStage, SkillEvolution } from '../../api/types';

/** Categorical colors of the chart series, in fixed order (validated palette, light mode). */
export const SERIES_COLORS = [
  '#257de0',
  '#f47230',
  '#00b894',
  '#f2a600',
  '#ee7fac',
  '#008a17',
  '#6a4ce2',
  '#ec4647',
] as const;

/** Most skills drawn as lines; the table view lists every skill. */
export const MAX_CHART_SERIES = SERIES_COLORS.length;

/** Size of the drawing area, in SVG units, and the margins around the plot. */
export const CHART_BOX = {
  width: 480,
  height: 220,
  top: 12,
  right: 16,
  bottom: 32,
  left: 44,
} as const;

/** Mastery values (0–1) with a gridline: the band thresholds and the ends (D-41). */
export const GRID_VALUES = [0, 0.5, 0.8, 1] as const;

/** A point of a series in SVG coordinates, with the value it shows. */
export interface ChartPoint {
  x: number;
  y: number;
  value: number;
}

/** One skill drawn on the chart. */
export interface ChartSeries {
  skill: string;
  color: string;
  points: StagePoint[];
}

/**
 * Translation key and values of a stage label: the first round is the first pass
 * over the session, later rounds and reviews are numbered (D-59).
 *
 * @param stage - Stage of the student's progress.
 * @returns The key under `stats.stage.*` and its interpolation values.
 */
export function stageLabelKey(stage: ProgressStage): { key: string; number: number } {
  if (stage.kind === 'review') return { key: 'stats.stage.review', number: stage.number };
  return {
    key: stage.number === 1 ? 'stats.stage.first' : 'stats.stage.round',
    number: stage.number,
  };
}

/**
 * Horizontal position of a stage; a single stage sits in the middle.
 *
 * @param index - Stage index, from 0.
 * @param count - Number of stages on the axis.
 * @returns The x coordinate.
 */
export function xOf(index: number, count: number): number {
  const plot = CHART_BOX.width - CHART_BOX.left - CHART_BOX.right;
  if (count <= 1) return CHART_BOX.left + plot / 2;
  return CHART_BOX.left + (plot * index) / (count - 1);
}

/**
 * Vertical position of a mastery value.
 *
 * @param value - Mastery between 0 and 1.
 * @returns The y coordinate (0 at the bottom of the plot).
 */
export function yOf(value: number): number {
  const plot = CHART_BOX.height - CHART_BOX.top - CHART_BOX.bottom;
  return CHART_BOX.top + plot * (1 - value);
}

/** A point of a series, with the stage it belongs to. */
export interface StagePoint extends ChartPoint {
  stage: number;
}

/**
 * Lays out the series of the chart: one color per skill, in the order given;
 * stages before the first attempt on a skill have no point.
 *
 * @param evolution - Mastery series per skill, sorted by skill tag.
 * @param count - Number of stages on the axis.
 * @returns The first `MAX_CHART_SERIES` series with their points.
 */
export function layoutSeries(evolution: SkillEvolution[], count: number): ChartSeries[] {
  return evolution.slice(0, MAX_CHART_SERIES).map((series, index) => ({
    skill: series.skill,
    color: SERIES_COLORS[index % SERIES_COLORS.length] ?? SERIES_COLORS[0],
    points: series.mastery.flatMap((value, stage) =>
      value === null ? [] : [{ x: xOf(stage, count), y: yOf(value), value, stage }],
    ),
  }));
}

/**
 * Stage index closest to a horizontal position, for the hover crosshair.
 *
 * @param x - Pointer position in SVG units.
 * @param count - Number of stages on the axis.
 * @returns An index between 0 and `count - 1`.
 */
export function nearestAttempt(x: number, count: number): number {
  if (count <= 1) return 0;
  const plot = CHART_BOX.width - CHART_BOX.left - CHART_BOX.right;
  const index = Math.round(((x - CHART_BOX.left) / plot) * (count - 1));
  return Math.min(count - 1, Math.max(0, index));
}
