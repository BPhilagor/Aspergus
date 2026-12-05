import { describe, expect, it } from 'vitest';
import { describeForms } from './formCatalog';
import { acceptedValues, fitsKind, matchOptions } from './formValues';
import { mergeFilled } from './useSharedForm';

describe('shared form values', () => {
  it('accepts only values that fit the field kind', () => {
    expect(fitsKind('number', 3)).toBe(true);
    expect(fitsKind('number', Number.NaN)).toBe(false);
    expect(fitsKind('multiselect', ['a'])).toBe(true);
    expect(fitsKind('number_map', { a: 2 })).toBe(true);
    expect(fitsKind('number_map', ['a'])).toBe(false);
    expect(fitsKind('boolean', 'yes')).toBe(false);
    expect(
      acceptedValues(
        [
          { name: 'title', kind: 'text' },
          { name: 'count', kind: 'number' },
        ],
        { title: 'T', count: 'x', z: 1 },
      ),
    ).toEqual({ title: 'T' });
    const skills = { name: 'skills', kind: 'multiselect' as const, options: ['frac.add', 'geo'] };
    expect(acceptedValues([skills], { skills: ['Frac'] })).toEqual({ skills: ['frac.add'] });
    expect(matchOptions(['geo', 'GEO', 'x'], ['frac.add', 'geo'])).toEqual(['geo']);
  });

  it('merges number maps key by key and replaces other values', () => {
    const merged = mergeFilled(
      { title: 'old', required: { a: 1, b: 2 } },
      { title: 'new', required: { b: 5 } },
      { title: 'text', required: 'number_map' },
    );
    expect(merged).toEqual({ title: 'new', required: { a: 1, b: 5 } });
  });

  it('describes the forms of a role, with values only for mounted ones', () => {
    const mounted = new Map([
      ['join_class', [{ name: 'join_code', kind: 'text' as const, value: 'AB' }]],
    ]);
    const forms = describeForms('student', mounted);
    expect(forms.map((item) => [item.id, item.mounted])).toEqual([
      ['join_class', true],
      ['review_gaps', false],
    ]);
    expect(forms[0]?.fields[0]?.value).toBe('AB');
    expect(forms.map((item) => item.submittable)).toEqual([false, true]);
    expect(describeForms('teacher', new Map()).map((item) => item.id)).not.toContain('join_class');
  });
});
