import { describe, expect, it } from 'vitest';
import {
  CHART_BOX,
  layoutSeries,
  MAX_CHART_SERIES,
  nearestAttempt,
  SERIES_COLORS,
  stageLabelKey,
  xOf,
  yOf,
} from './masteryChart';

const LEFT = CHART_BOX.left;
const RIGHT = CHART_BOX.width - CHART_BOX.right;

describe('mastery chart geometry', () => {
  it('spans the attempts across the plot and centres a single one', () => {
    expect(xOf(0, 3)).toBe(LEFT);
    expect(xOf(2, 3)).toBe(RIGHT);
    expect(xOf(0, 1)).toBe((LEFT + RIGHT) / 2);
  });

  it('puts full mastery at the top of the plot', () => {
    expect(yOf(1)).toBe(CHART_BOX.top);
    expect(yOf(0)).toBe(CHART_BOX.height - CHART_BOX.bottom);
  });

  it('gives each skill a fixed color in order and caps the series', () => {
    const evolution = Array.from({ length: MAX_CHART_SERIES + 1 }, (_, index) => ({
      skill: `s${index}`,
      mastery: [index / MAX_CHART_SERIES],
    }));
    const series = layoutSeries(evolution, 1);
    expect(series).toHaveLength(MAX_CHART_SERIES);
    expect(series.map((item) => item.color)).toEqual([...SERIES_COLORS]);
  });

  it('skips the stages before the first attempt on a skill', () => {
    const [series] = layoutSeries([{ skill: 'a', mastery: [null, 0.5, 1] }], 3);
    expect(series?.points.map((point) => [point.stage, point.x])).toEqual([
      [1, xOf(1, 3)],
      [2, xOf(2, 3)],
    ]);
  });

  it('names the first round "session", then numbers rounds and reviews', () => {
    expect(stageLabelKey({ kind: 'round', number: 1 }).key).toBe('stats.stage.first');
    expect(stageLabelKey({ kind: 'round', number: 2 })).toEqual({
      key: 'stats.stage.round',
      number: 2,
    });
    expect(stageLabelKey({ kind: 'review', number: 1 }).key).toBe('stats.stage.review');
  });

  it('snaps the pointer to the nearest attempt, within bounds', () => {
    expect(nearestAttempt(LEFT, 3)).toBe(0);
    expect(nearestAttempt(RIGHT + 50, 3)).toBe(2);
    expect(nearestAttempt(xOf(1, 3) + 1, 3)).toBe(1);
    expect(nearestAttempt(0, 1)).toBe(0);
  });
});
