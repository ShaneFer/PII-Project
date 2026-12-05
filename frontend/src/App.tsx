import { useEffect, useRef, useState } from 'react';
import { API_BASE, codePoints, MAX_CHARACTERS, redactText, type Redaction } from './api';

type Result = Redaction & { original: string };

function Highlights({ result }: { result: Result }) {
  const chars = codePoints(result.original);
  let cursor = 0;
  const parts = result.entities.map((entity, i) => {
    const before = chars.slice(cursor, entity.start).join('');
    cursor = entity.end;
    return <span key={i}>{before}<mark title={`${entity.label} · ${(entity.score * 100).toFixed(1)}%`}>
      {chars.slice(entity.start, entity.end).join('')}<small>{entity.label}</small>
    </mark></span>;
  });
  return <div className="original">{parts}{chars.slice(cursor).join('')}</div>;
}

export default function App() {
  const [text, setText] = useState('');
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [copyStatus, setCopyStatus] = useState('');
  const [health, setHealth] = useState('Checking API');
  const [healthAttempt, setHealthAttempt] = useState(0);
  const active = useRef<AbortController | null>(null);
  const revision = useRef(0);
  const count = codePoints(text).length;

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => { controller.abort(); setHealth('API unavailable'); }, 5000);
    setHealth('Checking API');
    void fetch(`${API_BASE}/health`, { signal: controller.signal, cache: 'no-store', credentials: 'omit' })
      .then(async response => {
        const data: unknown = await response.json();
        setHealth(response.ok && typeof data === 'object' && data !== null &&
          'status' in data && data.status === 'ready' ? 'API ready' : 'API unavailable');
      })
      .catch(() => { if (!controller.signal.aborted) setHealth('API unavailable'); })
      .finally(() => window.clearTimeout(timer));
    return () => { controller.abort(); window.clearTimeout(timer); };
  }, [healthAttempt]);

  useEffect(() => () => { active.current?.abort(); revision.current++; }, []);

  function changeText(value: string) {
    active.current?.abort();
    active.current = null;
    revision.current++;
    setBusy(false); setResult(null); setError(''); setCopyStatus(''); setText(value);
  }

  async function submit() {
    if (busy || !text.trim() || count > MAX_CHARACTERS) return;
    const controller = new AbortController();
    active.current = controller;
    const id = ++revision.current;
    setBusy(true); setError(''); setResult(null); setCopyStatus('');
    const timer = window.setTimeout(() => {
      if (revision.current !== id) return;
      revision.current++;
      controller.abort(); active.current = null; setBusy(false);
      setError('The request timed out after 60 seconds. Check the API and try again.');
    }, 60_000);
    try {
      const data = await redactText(text, controller.signal);
      if (revision.current === id) { setResult({ ...data, original: text }); setHealth('API ready'); }
    } catch (err) {
      if (revision.current === id) setError(err instanceof Error ? err.message : 'Redaction failed. Try again.');
    } finally {
      window.clearTimeout(timer);
      if (revision.current === id) { setBusy(false); active.current = null; }
    }
  }

  async function copy() {
    if (!result) return;
    const id = revision.current;
    try {
      await navigator.clipboard.writeText(result.redacted_text);
      if (id === revision.current) setCopyStatus('Copied redacted output.');
    } catch {
      if (id === revision.current) setCopyStatus('Copy unavailable. Select the output and copy it manually.');
    }
  }

  const categories = new Map<string, number>();
  result?.entities.forEach(entity => categories.set(entity.label, (categories.get(entity.label) ?? 0) + 1));
  const chars = result ? codePoints(result.original) : [];

  return <main>
    <header><a className="brand" href="./"><span className="brand-icon" aria-hidden="true">▦</span> PII / REDACTION</a>
      <div className="connection"><span className={health === 'API ready' ? 'dot ready' : 'dot'} />
        <span role="status">{health}</span><button className="text-button" onClick={() => setHealthAttempt(v => v + 1)}>Recheck</button></div>
    </header>
    <section className="intro"><p className="eyebrow">CSC413 · PERSONAL INFORMATION DETECTION</p>
      <h1>Share the message.<br /><span>Keep the personal, private.</span></h1>
      <p>Find sensitive information, review the detections, and copy a redacted version.</p>
    </section>
    <aside className="privacy"><strong>Review before sharing.</strong> This experimental model can miss personal information.
      Text is sent to the configured API. This interface does not log or save it; server handling depends on your setup.
      Use synthetic text for demos. Copying places output on your system clipboard.</aside>
    <div className="workspace">
      <section className="panel"><div className="panel-heading"><h2><span>01</span> Original text</h2>
        <button onClick={() => changeText('')} disabled={!text && !result && !busy}>Clear</button></div>
        <label className="sr-only" htmlFor="input">Text to redact</label>
        <textarea id="input" value={text} onChange={event => changeText(event.target.value)}
          placeholder="Paste or type text to review…" spellCheck={false} autoComplete="off" autoCorrect="off"
          autoCapitalize="off" aria-describedby="count input-hint" aria-invalid={count > MAX_CHARACTERS} />
        <div className="input-footer"><span id="count" className={count > MAX_CHARACTERS ? 'invalid' : ''}>
          {count.toLocaleString()} / 20,000 characters</span><button className="primary" onClick={() => void submit()}
            disabled={busy || !text.trim() || count > MAX_CHARACTERS}>{busy ? 'Redacting…' : 'Redact text →'}</button></div>
        <p id="input-hint" className="hint">{count > MAX_CHARACTERS ? 'Shorten the text before submitting.' : 'Text stays editable. Editing cancels the pending result.'}</p>
      </section>
      <section className="panel output" aria-busy={busy}><div className="panel-heading"><h2><span>02</span> Redacted output</h2>
        <button onClick={() => void copy()} disabled={!result}>Copy output</button></div>
        {result ? <pre className="redacted" aria-label="Redacted text">{result.redacted_text}</pre> :
          <div className="empty"><span className={busy ? 'empty-symbol pulse' : 'empty-symbol'} aria-hidden="true">▤</span>
            <h3>{busy ? 'Reviewing your text' : 'A little less personal.'}</h3>
            <p>{busy ? 'Waiting for your FastAPI model. You can clear or edit to cancel.' : 'Your redacted text will appear here.'}</p></div>}
        <p className="hint" role="status">{copyStatus || (result ? `${result.entities.length} entities detected. Review the output before sharing.` : busy ? 'Redaction in progress.' : 'Ready when you are.')}</p>
      </section>
    </div>
    {error && <div className="error" role="alert">{error}</div>}
    {result && <section className="panel findings"><div className="panel-heading"><h2><span>03</span> Detection review</h2>
      <span className="hint">{result.entities.length} entities · {categories.size} categories</span></div>
      {result.entities.length === 0 ? <p>No entities detected. This does not guarantee the text is free of personal information.</p> : <>
        <div className="categories" aria-label="Category summary">{Array.from(categories).map(([label, total]) =>
          <span className="chip" key={label}>{label} <b>{total}</b></span>)}</div>
        <details><summary>Show original text and detected entities (contains personal information)</summary>
          <Highlights result={result} />
          <div className="table-wrap"><table><caption>Offsets are zero-based Python Unicode character positions; end is exclusive. Confidence is a model score, not a guarantee.</caption>
            <thead><tr><th scope="col">Detected text</th><th scope="col">Category</th><th scope="col">Start → end</th><th scope="col">Confidence</th></tr></thead>
            <tbody>{result.entities.map((entity, i) => <tr key={i}><td>{chars.slice(entity.start, entity.end).join('')}</td>
              <td>{entity.label}</td><td>{entity.start} → {entity.end}</td><td>{(entity.score * 100).toFixed(1)}%</td></tr>)}</tbody>
          </table></div>
        </details></>}
    </section>}
    <footer><span>CSC413 / PII REDACTION</span><span>FastAPI + DistilBERT · Experimental research prototype</span></footer>
  </main>;
}
