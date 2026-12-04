import { describe, expect, it } from 'vitest';
import { parseTemplateFile, TemplateFileError } from './templateFile';

describe('parseTemplateFile', () => {
  it('accepts a single object, an array or a wrapped list', () => {
    expect(parseTemplateFile('{"type":"mcq"}')).toEqual([{ type: 'mcq' }]);
    expect(parseTemplateFile('[{"a":1},{"b":2}]')).toHaveLength(2);
    expect(parseTemplateFile('{"templates":[{"a":1}]}')).toEqual([{ a: 1 }]);
  });

  it('rejects invalid JSON', () => {
    expect(() => parseTemplateFile('{nope')).toThrow(TemplateFileError);
    expect(() => parseTemplateFile('{nope')).toThrow('invalid_json');
  });

  it('rejects empty lists and non-object entries', () => {
    expect(() => parseTemplateFile('[]')).toThrow('no_templates');
    expect(() => parseTemplateFile('[1, 2]')).toThrow('no_templates');
    expect(() => parseTemplateFile('{"templates": []}')).toThrow('no_templates');
  });
});
