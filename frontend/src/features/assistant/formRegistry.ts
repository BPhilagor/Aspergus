import type { AssistantAction, FillFormAction, FormFieldSpec } from '../../api/types';
import type { RegisteredForm } from './assistantContext';
import type { FormValues } from './formValues';

/** What to do with a list of actions: one navigation at most, then the fills. */
export interface ActionPlan {
  /** Page to open, or `null` when the user stays on the current page. */
  navigateTo: string | null;
  fills: FillFormAction[];
}

/**
 * Orders the actions of a reply: a navigation to the current page is ignored.
 *
 * @param actions - Checked actions from the server.
 * @param currentPath - Path of the current page.
 * @returns The page to open and the forms to fill.
 */
export function planActions(actions: AssistantAction[], currentPath: string): ActionPlan {
  const navigation = actions.find((action) => action.type === 'navigate');
  const target = navigation?.path ?? null;
  return {
    navigateTo: target !== null && target !== currentPath ? target : null,
    fills: actions.filter((action) => action.type === 'fill_form'),
  };
}

/**
 * Shared forms of the current page, and fills waiting for their form to appear
 * (after a navigation, or for a form on another page).
 */
export class FormRegistry {
  private readonly forms = new Map<string, RegisteredForm>();
  private readonly waiting = new Map<string, FormValues>();

  /**
   * Adds a mounted form and gives it the fill waiting for it, if any.
   *
   * @param form - Form of the current page.
   * @returns The function removing this form.
   */
  register(form: RegisteredForm): () => void {
    this.forms.set(form.id, form);
    this.flush();
    return () => {
      if (this.forms.get(form.id) === form) this.forms.delete(form.id);
    };
  }

  /**
   * Describes the mounted forms with their current values.
   *
   * @returns Fields of each mounted form, by form id.
   */
  describe(): Map<string, FormFieldSpec[]> {
    return new Map([...this.forms].map(([id, form]) => [id, form.describe()]));
  }

  /**
   * Fills a form now if it is mounted and `later` is false, or when it appears.
   *
   * @param fill - Fill action.
   * @param later - Wait for the next page, because a navigation is under way.
   */
  fill(fill: FillFormAction, later: boolean): void {
    const form = this.forms.get(fill.form);
    if (form && !later) form.fill(fill.values);
    else this.waiting.set(fill.form, fill.values);
  }

  /** Gives the waiting fills to the forms that are now mounted. */
  flush(): void {
    for (const [id, values] of this.waiting) {
      const form = this.forms.get(id);
      if (form) {
        this.waiting.delete(id);
        form.fill(values);
      }
    }
  }

  /** Drops the waiting fills, for a new conversation. */
  clearWaiting(): void {
    this.waiting.clear();
  }
}
