import { describe, expect, it } from 'vitest';
import { parseBlocks, parseInline } from './markdown';

describe('markdown subset', () => {
  it('parses bold, italic and code, nested and with both marker styles', () => {
    expect(parseInline('Un **dénominateur *commun* ici** et `1/2`')).toEqual([
      { kind: 'text', text: 'Un ' },
      {
        kind: 'strong',
        children: [
          { kind: 'text', text: 'dénominateur ' },
          { kind: 'em', children: [{ kind: 'text', text: 'commun' }] },
          { kind: 'text', text: ' ici' },
        ],
      },
      { kind: 'text', text: ' et ' },
      { kind: 'code', text: '1/2' },
    ]);
    expect(parseInline('__gras__ et _penché_')).toEqual([
      { kind: 'strong', children: [{ kind: 'text', text: 'gras' }] },
      { kind: 'text', text: ' et ' },
      { kind: 'em', children: [{ kind: 'text', text: 'penché' }] },
    ]);
  });

  it('keeps unclosed or loose markers and snake_case as typed', () => {
    for (const text of ['**pas fini', '2 * 3 * 4', 'fractions_addition_mix', '** espace**']) {
      expect(parseInline(text)).toEqual([{ kind: 'text', text }]);
    }
  });

  it('groups lines into paragraphs, lists and headings', () => {
    const blocks = parseBlocks('## Étapes\nVoici :\n- un\n- deux\n\n1. a\n2) b\nFin\nsuite');
    expect(blocks.map((block) => block.kind)).toEqual([
      'heading',
      'paragraph',
      'list',
      'list',
      'paragraph',
    ]);
    expect(blocks[2]).toMatchObject({
      ordered: false,
      items: [[{ text: 'un' }], [{ text: 'deux' }]],
    });
    expect(blocks[3]).toMatchObject({ ordered: true });
    expect(blocks[4]).toMatchObject({ lines: [[{ text: 'Fin' }], [{ text: 'suite' }]] });
  });
});
