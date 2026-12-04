import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import i18n from '../i18n';
import { ExerciseWidget } from './ExerciseWidget';
import { describePolynomial, toFractions } from './geometry';

describe('ExerciseWidget', () => {
  beforeEach(async () => {
    await i18n.changeLanguage('en');
  });

  it('draws fraction bars and a bar for the typed answer', () => {
    render(
      <ExerciseWidget
        widget={{ kind: 'fraction_bars', bind: ['a', 'b'] }}
        values={{ a: 3, b: 4 }}
        language="fr"
        answer="0,75"
      />,
    );
    expect(screen.getByRole('img', { name: 'Fraction bars: 3/4' })).toBeInTheDocument();
    expect(screen.getByText('Your answer')).toBeInTheDocument();
  });

  it('lets the student pick an answer on the number line with the keyboard', () => {
    const onAnswer = vi.fn();
    render(
      <ExerciseWidget
        widget={{ kind: 'number_line', bind: ['lo', 'hi', 'step'] }}
        values={{ lo: 0, hi: 1, step: 0.25 }}
        language="fr"
        answer="0,25"
        onAnswer={onAnswer}
      />,
    );
    const slider = screen.getByRole('slider', { name: 'Number line from 0 to 1' });
    expect(slider).toHaveAttribute('aria-valuenow', '0.25');
    fireEvent.keyDown(slider, { key: 'ArrowRight' });
    expect(onAnswer).toHaveBeenCalledWith('0,5');
    fireEvent.keyDown(slider, { key: 'End' });
    expect(onAnswer).toHaveBeenLastCalledWith('1');
  });

  it('is read-only without an answer setter and hidden when values are missing', () => {
    const { container } = render(
      <ExerciseWidget
        widget={{ kind: 'number_line', bind: ['lo', 'hi'] }}
        values={{ lo: 0 }}
        language="en"
        answer=""
      />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it('describes the plotted polynomial', () => {
    render(
      <ExerciseWidget
        widget={{ kind: 'function_graph', bind: ['a', 'b', 'c'] }}
        values={{ a: 1, b: 0, c: -4 }}
        language="en"
        answer="2"
      />,
    );
    expect(screen.getByRole('img', { name: 'Graph of y = 1x^2 - 4' })).toBeInTheDocument();
  });
});

describe('widget helpers', () => {
  it('keeps valid numerator/denominator pairs', () => {
    expect(toFractions([1, 2, 3, 0, 2, 5])).toEqual([
      { numerator: 1, denominator: 2 },
      { numerator: 2, denominator: 5 },
    ]);
  });

  it('writes polynomials', () => {
    expect(describePolynomial([2, -3, 0])).toBe('2x^2 - 3x');
    expect(describePolynomial([0])).toBe('0');
  });
});
