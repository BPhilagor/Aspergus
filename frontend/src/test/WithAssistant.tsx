import type { ReactNode } from 'react';
import { AssistantContext, type AssistantState } from '../features/assistant/assistantContext';
import { stubAssistant } from './stubAssistant';

/**
 * Provides a stub assistant to the components under test.
 *
 * @param props.children - Tree to render.
 * @param props.state - Assistant state, idle by default.
 */
export function WithAssistant({
  children,
  state = stubAssistant(),
}: {
  children: ReactNode;
  state?: AssistantState;
}) {
  return <AssistantContext value={state}>{children}</AssistantContext>;
}
