import { createContext, useContext } from 'react';
import type {
  AssistantMessage,
  AssistantStatus,
  Citation,
  FormFieldSpec,
  SentMessage,
} from '../../api/types';
import type { SharedFormId } from './formCatalog';
import type { FormValues } from './formValues';

/** A shared form on the current page, as the assistant sees and fills it. */
export interface RegisteredForm {
  id: SharedFormId;
  /** Current fields with their values and dynamic options. */
  describe: () => FormFieldSpec[];
  /** Puts values filled by the assistant in the form, and submits it when `submit` (D-64). */
  fill: (values: FormValues, submit: boolean) => void;
}

/** State and actions of the global assistant (AST-01). */
export interface AssistantState {
  open: boolean;
  setOpen: (open: boolean) => void;
  messages: AssistantMessage[];
  /** Sources resolved during this visit, by citation label. */
  sources: Record<string, Citation>;
  /** Exact sanitized messages sent with the last message (PRIV-03). */
  lastSent: SentMessage[] | null;
  pending: boolean;
  /** Tool the planner is using, while it works. */
  status: AssistantStatus | null;
  /** Reply being written while it streams, `null` otherwise. */
  draft: string | null;
  error: unknown;
  send: (message: string) => Promise<void>;
  startNew: () => Promise<void>;
  /** Sets the exercise shown by the player, so the tutor rules apply (`null` when none). */
  setAttempt: (attemptId: number | null) => void;
  /** Adds a form of the current page; returns the function removing it. */
  registerForm: (form: RegisteredForm) => () => void;
}

/** Context of the global assistant, provided by `AssistantProvider`. */
export const AssistantContext = createContext<AssistantState | null>(null);

/**
 * Returns the global assistant.
 *
 * @returns The assistant state and actions.
 * @throws {Error} When used outside `AssistantProvider`.
 */
export function useAssistant(): AssistantState {
  const state = useContext(AssistantContext);
  if (state === null) throw new Error('useAssistant must be used inside AssistantProvider');
  return state;
}
