/** Width of every widget drawing, in SVG units (it scales with the container). */
export const WIDGET_WIDTH = 360;

/** Horizontal padding inside widget drawings. */
export const WIDGET_PADDING = 24;

/** Fraction bars: height of one bar and space between bars. */
export const BAR_HEIGHT = 26;
export const BAR_GAP = 12;

/** Fraction bars: width of the label column on the left. */
export const BAR_LABEL_WIDTH = 56;

/** Fraction bars: largest answer drawn, in units. */
export const MAX_BAR_UNITS = 3;

/** Number line: drawing height and default number of steps when none is bound. */
export const LINE_HEIGHT = 70;
export const DEFAULT_LINE_STEPS = 10;

/** Number line: above this many ticks, only every n-th tick gets a label. */
export const MAX_LABELLED_TICKS = 10;

/** Function graph: drawing height, plotted x range and number of samples. */
export const GRAPH_HEIGHT = 240;
export const GRAPH_X_RANGE = 10;
export const GRAPH_SAMPLES = 200;

/** Function graph: y values are clipped to this magnitude. */
export const GRAPH_Y_LIMIT = 50;

/** Marker radius shared by the widgets. */
export const MARKER_RADIUS = 6;
