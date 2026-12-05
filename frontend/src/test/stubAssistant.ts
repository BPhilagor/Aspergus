import { vi } from 'vitest';
import type { AssistantState } from '../features/assistant/assistantContext';

/**
 * Builds an idle assistant whose actions are spies, for component tests.
 *
 * @param overrides - Fields to replace.
 * @returns The assistant state.
 */
export function stubAssistant(overrides: Partial<AssistantState> = {}): AssistantState {
  return {
    open: false,
    setOpen: vi.fn(),
    messages: [],
    sources: {},
    lastSent: null,
    pending: false,
    status: null,
    draft: null,
    error: null,
    send: vi.fn(),
    startNew: vi.fn(),
    setAttempt: vi.fn(),
    registerForm: vi.fn(() => () => undefined),
    ...overrides,
  };
}
