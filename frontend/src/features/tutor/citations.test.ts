import { describe, expect, it } from 'vitest';
import { parseCitation, stripCitationMarkers } from './citations';

describe('parseCitation', () => {
  it('parses valid labels and rejects others', () => {
    expect(parseCitation('doc:3#2')).toEqual({ documentId: 3, index: 2 });
    expect(parseCitation('doc:x#2')).toBeNull();
    expect(parseCitation('[doc:3#2]')).toBeNull();
  });
});

describe('stripCitationMarkers', () => {
  it('removes markers and the spaces they leave', () => {
    expect(stripCitationMarkers('Look at the course [doc:3#2]. Then [doc:1#0] try.')).toBe(
      'Look at the course. Then try.',
    );
  });
});
