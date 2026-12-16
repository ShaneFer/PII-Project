export interface Entity { start: number; end: number; label: string; score: number }
export interface Redaction { redacted_text: string; entities: Entity[] }
export const MAX_CHARACTERS = 20_000;
export const API_BASE = (import.meta.env.VITE_API_BASE_URL?.trim() || '/api').replace(/\/+$/, '');
export const codePoints = (text: string) => Array.from(text);

// Python indexes Unicode code points, not JavaScript UTF-16 code units.
// Never trim or normalize the original text before interpreting offsets.
export function validateRedaction(value: unknown, text: string): Redaction {
  const fail = () => { throw new Error('The API returned an invalid result. Check the backend response format.'); };
  if (!value || typeof value !== 'object') return fail();
  const data = value as Partial<Redaction>;
  if (typeof data.redacted_text !== 'string' || !Array.isArray(data.entities)) return fail();
  const length = codePoints(text).length;
  const entities: Entity[] = [];
  for (const entity of data.entities) {
    if (!entity || !Number.isInteger(entity.start) || !Number.isInteger(entity.end) ||
        entity.start < 0 || entity.end <= entity.start || entity.end > length ||
        typeof entity.label !== 'string' || !/^[A-Z][A-Z0-9_]*$/.test(entity.label) ||
        typeof entity.score !== 'number' || !Number.isFinite(entity.score) || entity.score < 0 || entity.score > 1) return fail();
    entities.push({ start: entity.start, end: entity.end, label: entity.label, score: entity.score });
  }
  entities.sort((a, b) => a.start - b.start || a.end - b.end);
  if (entities.some((entity, i) => i > 0 && entity.start < entities[i - 1].end)) return fail();
  return { redacted_text: data.redacted_text, entities };
}

export async function redactText(text: string, signal: AbortSignal): Promise<Redaction> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/redact`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }), signal, cache: 'no-store', credentials: 'omit',
      referrerPolicy: 'no-referrer',
    });
  } catch {
    throw new Error('Cannot reach the API. Check that the redaction server is running and try again.');
  }
  // Do not display raw errors: an upstream server could echo submitted PII.
  if (!response.ok) throw new Error(response.status === 422
    ? 'The API rejected this input. Check the 20,000-character limit.'
    : `Redaction failed (HTTP ${response.status}). Check the API and try again.`);
  let data: unknown;
  try { data = await response.json(); }
  catch { throw new Error('The API returned unreadable JSON. Check the backend.'); }
  return validateRedaction(data, text);
}
