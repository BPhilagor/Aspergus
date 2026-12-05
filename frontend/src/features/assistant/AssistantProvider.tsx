import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { useLocation, useNavigate } from 'react-router';
import type { AssistantAction } from '../../api/types';
import { useAuth } from '../auth/authContext';
import { AssistantContext, type AssistantState, type RegisteredForm } from './assistantContext';
import { describeForms } from './formCatalog';
import { FormRegistry, planActions } from './formRegistry';
import { useAssistantConversation } from './useAssistantConversation';

/**
 * Provides the global assistant to every page after login (AST-01): the
 * conversation, the current page and exercise, the shared forms, and the
 * actions the assistant runs (open a page, fill a form) (AST-04).
 *
 * @param props.children - The logged-in application.
 */
export function AssistantProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const conversation = useAssistantConversation();
  const { send: sendRequest, startNew: startConversation } = conversation;
  const registry = useRef(new FormRegistry());
  const [open, setOpen] = useState(false);
  const [attemptId, setAttempt] = useState<number | null>(null);

  useEffect(() => registry.current.flush(), [pathname]);

  const runActions = useCallback(
    (actions: AssistantAction[]) => {
      const plan = planActions(actions, pathname);
      for (const fill of plan.fills) registry.current.fill(fill, plan.navigateTo !== null);
      if (plan.navigateTo !== null) void navigate(plan.navigateTo);
    },
    [navigate, pathname],
  );

  const send = useCallback(
    (message: string) =>
      sendRequest(
        {
          message,
          page: { path: pathname, attempt_id: attemptId },
          forms: user ? describeForms(user.role, registry.current.describe()) : [],
        },
        runActions,
      ),
    [sendRequest, pathname, attemptId, user, runActions],
  );

  const startNew = useCallback(async () => {
    registry.current.clearWaiting();
    await startConversation();
  }, [startConversation]);

  const registerForm = useCallback((form: RegisteredForm) => registry.current.register(form), []);

  const value = useMemo<AssistantState>(
    () => ({ ...conversation, open, setOpen, send, startNew, setAttempt, registerForm }),
    [conversation, open, send, startNew, registerForm],
  );

  return <AssistantContext value={value}>{children}</AssistantContext>;
}
