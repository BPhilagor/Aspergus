import { act, renderHook } from '@testing-library/react';
import type { ReactNode } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { stubAssistant } from '../../test/stubAssistant';
import { WithAssistant } from '../../test/WithAssistant';
import type { RegisteredForm } from './assistantContext';
import { SHARED_FORM_IDS } from './formCatalog';
import { useSharedForm } from './useSharedForm';

describe('useSharedForm', () => {
  it('registers, takes values from the assistant and unmarks fields the user edits', () => {
    const registered: RegisteredForm[] = [];
    const state = stubAssistant({
      registerForm: (form) => {
        registered.push(form);
        return () => undefined;
      },
    });
    const wrapper = ({ children }: { children: ReactNode }) => (
      <WithAssistant state={state}>{children}</WithAssistant>
    );
    const { result } = renderHook(
      () => useSharedForm(SHARED_FORM_IDS.createSession, { title: '', language: 'fr' }),
      { wrapper },
    );

    const [form] = registered;
    expect(form?.describe().map((field) => [field.name, field.value])).toEqual([
      ['title', ''],
      ['language', 'fr'],
    ]);
    act(() => form?.fill({ title: 'Fractions', language: 42, other: 'x' }, false));
    expect(result.current.values).toEqual({ title: 'Fractions', language: 'fr' });
    expect([...result.current.assisted]).toEqual(['title']);

    act(() => result.current.setValue('title', 'Fractions 2'));
    expect(result.current.assisted.size).toBe(0);
    expect(form?.describe()[0]?.value).toBe('Fractions 2');
  });

  it('submits with the filled values when the assistant asks to', () => {
    const registered: RegisteredForm[] = [];
    const onSubmit = vi.fn();
    const state = stubAssistant({
      registerForm: (form) => {
        registered.push(form);
        return () => undefined;
      },
    });
    const wrapper = ({ children }: { children: ReactNode }) => (
      <WithAssistant state={state}>{children}</WithAssistant>
    );
    renderHook(
      () => useSharedForm(SHARED_FORM_IDS.reviewGaps, { skills: [] as string[] }, { onSubmit }),
      { wrapper },
    );
    act(() => registered[0]?.fill({ skills: ['a.b'] }, false));
    expect(onSubmit).not.toHaveBeenCalled();
    act(() => registered[0]?.fill({ skills: ['c.d'] }, true));
    expect(onSubmit).toHaveBeenCalledWith({ skills: ['c.d'] });
  });
});
