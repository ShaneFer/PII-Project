import { describe, it, expect, vi } from 'vitest';
import { codePoints, validateRedaction, redactText } from './api';

describe('Python offset contract', () => {
  it('counts emoji, combining marks and newlines without normalization', () => {
    const text = '😀 e\u0301\nAlex';
    expect(codePoints(text)).toHaveLength(9);
    const result = validateRedaction({ redacted_text: '😀 e\u0301\n[GIVENNAME]', entities: [
      { start: 5, end: 9, label: 'GIVENNAME', score: .95 },
    ] }, text);
    expect(codePoints(text).slice(result.entities[0].start, result.entities[0].end).join('')).toBe('Alex');
  });
  it.each([
    { start: -1, end: 2, label: 'NAME', score: .5 },
    { start: 0, end: 99, label: 'NAME', score: .5 },
    { start: 0, end: 0, label: 'NAME', score: .5 },
    { start: 0.5, end: 2, label: 'NAME', score: .5 },
    { start: 0, end: 2, label: 'NAME', score: NaN },
    { start: 0, end: 2, label: 'NAME', score: 1.5 },
  ])('rejects invalid entities', entity => {
    expect(() => validateRedaction({ redacted_text: '', entities: [entity] }, 'abc')).toThrow('invalid result');
  });
  it('rejects overlapping spans', () => {
    expect(() => validateRedaction({ redacted_text: '', entities: [
      { start: 0, end: 2, label: 'NAME', score: .5 }, { start: 1, end: 3, label: 'NAME', score: .5 },
    ] }, 'abc')).toThrow();
  });
  it('does not echo error response bodies', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('sensitive server body', { status: 500 })));
    await expect(redactText('synthetic', new AbortController().signal)).rejects.toThrow('Redaction failed (HTTP 500)');
  });
  it('rejects malformed JSON and missing fields', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('not JSON')));
    await expect(redactText('synthetic', new AbortController().signal)).rejects.toThrow('unreadable JSON');
    expect(() => validateRedaction({ entities: [] }, 'abc')).toThrow();
  });
});
