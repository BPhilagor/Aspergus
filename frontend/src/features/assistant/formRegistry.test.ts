import { describe, expect, it, vi, type Mock } from 'vitest';
import type { FillFormAction } from '../../api/types';
import type { RegisteredForm } from './assistantContext';
import type { FormValues } from './formValues';
import { FormRegistry, planActions } from './formRegistry';

const FILL: FillFormAction = { type: 'fill_form', form: 'create_class', values: { name: '6P' } };

function form(): RegisteredForm & { fill: Mock<(values: FormValues, submit: boolean) => void> } {
  return {
    id: 'create_class',
    describe: () => [{ name: 'name', kind: 'text', value: 'x' }],
    fill: vi.fn<(values: FormValues, submit: boolean) => void>(),
  };
}

describe('planActions', () => {
  it('keeps one navigation, ignoring the current page, and the fills', () => {
    const navigate = { type: 'navigate', path: '/classes/2' } as const;
    expect(planActions([navigate, FILL], '/classes')).toEqual({
      navigateTo: '/classes/2',
      fills: [FILL],
    });
    expect(planActions([navigate], '/classes/2').navigateTo).toBeNull();
  });
});

describe('FormRegistry', () => {
  it('fills a mounted form now and describes it with its values', () => {
    const registry = new FormRegistry();
    const mounted = form();
    registry.register(mounted);
    registry.fill(FILL, false);
    expect(mounted.fill).toHaveBeenCalledWith({ name: '6P' }, false);
    expect(registry.describe().get('create_class')).toEqual([
      { name: 'name', kind: 'text', value: 'x' },
    ]);
  });

  it('keeps a fill until its form appears or the page changes', () => {
    const registry = new FormRegistry();
    registry.fill(FILL, false);
    const later = form();
    registry.register(later);
    expect(later.fill).toHaveBeenCalledWith({ name: '6P' }, false);

    registry.fill(FILL, true);
    expect(later.fill).toHaveBeenCalledTimes(1);
    registry.flush();
    expect(later.fill).toHaveBeenCalledTimes(2);

    registry.fill({ ...FILL, submit: true }, true);
    registry.flush();
    expect(later.fill).toHaveBeenLastCalledWith({ name: '6P' }, true);
  });

  it('forgets unmounted forms and dropped fills', () => {
    const registry = new FormRegistry();
    const mounted = form();
    const unregister = registry.register(mounted);
    unregister();
    expect(registry.describe().size).toBe(0);
    registry.fill(FILL, false);
    registry.clearWaiting();
    registry.register(mounted);
    expect(mounted.fill).not.toHaveBeenCalled();
  });
});
