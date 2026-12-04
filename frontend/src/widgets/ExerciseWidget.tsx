import type { Language, Widget } from '../api/types';
import { formatAnswer, parseAnswer } from '../lib/numbers';
import { FractionBars } from './FractionBars';
import { FunctionGraph } from './FunctionGraph';
import { boundValues } from './geometry';
import { NumberLine } from './NumberLine';

/** Props of `ExerciseWidget`. */
export interface ExerciseWidgetProps {
  widget: Widget;
  values: Record<string, number>;
  language: Language;
  /** Current answer text; widgets react to it. */
  answer: string;
  /** Called when a widget sets the answer; absent when the widget is read-only. */
  onAnswer?: (answer: string) => void;
}

/**
 * Renders the widget declared by an exercise from the closed catalog (FMT-06, SOLVE-06).
 * Nothing is rendered when bound values are missing.
 *
 * @param props - Widget, drawn values, language, answer text and answer setter.
 */
export function ExerciseWidget({
  widget,
  values,
  language,
  answer,
  onAnswer,
}: ExerciseWidgetProps) {
  const numbers = boundValues(widget.bind, values);
  if (!numbers) return null;
  const parsed = parseAnswer(answer);
  switch (widget.kind) {
    case 'fraction_bars':
      return <FractionBars numbers={numbers} answer={parsed} />;
    case 'number_line':
      return (
        <NumberLine
          numbers={numbers}
          answer={parsed}
          formatValue={(value) => formatAnswer(value, language)}
          onPick={onAnswer && ((value) => onAnswer(formatAnswer(value, language)))}
        />
      );
    case 'function_graph':
      return <FunctionGraph coefficients={numbers} answer={parsed} />;
  }
}
