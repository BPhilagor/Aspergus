/** Tabs of the exercise sources panel, in display order. */
export const SOURCE_TABS = ['generate', 'add'] as const;

/** One way to put exercises in a session. */
export type SourceTab = (typeof SOURCE_TABS)[number];

/** Keys that move the focus between tabs, with their direction. */
export const TAB_KEY_STEPS: Readonly<Record<string, number>> = { ArrowRight: 1, ArrowLeft: -1 };

/**
 * Returns the tab reached from `current` by moving `step` positions, wrapping around.
 *
 * @param current - Selected tab.
 * @param step - Number of positions to move (negative moves left).
 * @returns The next tab.
 */
export function nextTab(current: SourceTab, step: number): SourceTab {
  const count = SOURCE_TABS.length;
  const index = (SOURCE_TABS.indexOf(current) + step + count) % count;
  return SOURCE_TABS[index] ?? current;
}
