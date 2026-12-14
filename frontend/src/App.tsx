import { useEffect, useRef, useState } from 'react';
import { API_BASE, codePoints, MAX_CHARACTERS, redactText, type Redaction } from './api';
import DocumentUpload from './components/DocumentUpload';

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
  const [mode, setMode] = useState<'text' | 'document'>('text');
  const [text, setText] = useState('');
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [copyStatus, setCopyStatus] = useState('');
  const [health, setHealth] = useState('Checking service');
  const [healthAttempt, setHealthAttempt] = useState(0);
  const active = useRef<AbortController | null>(null);
  const revision = useRef(0);
  const count = codePoints(text).length;

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => { controller.abort(); setHealth('Service unavailable'); }, 5000);
    setHealth('Checking service');
    void fetch(`${API_BASE}/health`, { signal: controller.signal, cache: 'no-store', credentials: 'omit' })
      .then(async response => {
        const data: unknown = await response.json();
        setHealth(response.ok && typeof data === 'object' && data !== null &&
          'status' in data && data.status === 'ready' ? 'Service connected' : 'Service unavailable');
      })
      .catch(() => { if (!controller.signal.aborted) setHealth('Service unavailable'); })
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
      if (revision.current === id) { setResult({ ...data, original: text }); setHealth('Service connected'); }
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
      if (id === revision.current) setCopyStatus('Copied redacted text.');
    } catch {
      if (id === revision.current) setCopyStatus('Copy unavailable. Select the output and copy it manually.');
    }
  }

  const categories = new Map<string, number>();
  result?.entities.forEach(entity => categories.set(entity.label, (categories.get(entity.label) ?? 0) + 1));
  const chars = result ? codePoints(result.original) : [];

  return <main>
    <header>
      <a className="brand" href="./">
        <img src={`${import.meta.env.BASE_URL}redaction.svg`} width="32" height="32" alt="" />
        PII Redaction
      </a>
      <div className="connection"><span className={health === 'Service connected' ? 'dot ready' : 'dot'} />
        <span role="status">{health}</span><button className="text-button" onClick={() => setHealthAttempt(v => v + 1)}>Recheck</button>
        <a className="repo-link" href="https://github.com/ShaneFer/PII-Project" target="_blank" rel="noopener noreferrer">GitHub</a></div>
    </header>
    <section className="intro">
      <h1>Personal Information Redaction Tool</h1>
      <p>Detect and redact sensitive information in text and documents using a fine-tuned DistilBERT model.</p>
    </section>
    <div className="mode-tabs" role="tablist" aria-label="Redaction mode">
      {(['text', 'document'] as const).map(value => <button key={value} id={`${value}-tab`}
        role="tab" aria-selected={mode === value} aria-controls={`${value}-panel`}
        tabIndex={mode === value ? 0 : -1} onClick={() => setMode(value)}
        onKeyDown={event => {
          if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
          event.preventDefault();
          const next = event.key === 'Home' ? 'text' : event.key === 'End' ? 'document' : mode === 'text' ? 'document' : 'text';
          setMode(next); document.getElementById(`${next}-tab`)?.focus();
        }}>{value === 'text' ? 'Text Redaction' : 'Document Redaction'}</button>)}
    </div>
    <div id="text-panel" role="tabpanel" aria-labelledby="text-tab" hidden={mode !== 'text'}>
    <div className="workspace">
      <section className="panel"><div className="panel-heading"><h2>Input Text</h2>
        <button onClick={() => changeText('')} disabled={!text && !result && !busy}>Clear</button></div>
        <label className="sr-only" htmlFor="input">Text to redact</label>
        <textarea id="input" value={text} onChange={event => changeText(event.target.value)}
          placeholder="Paste or type text to review…" spellCheck={false} autoComplete="off" autoCorrect="off"
          autoCapitalize="off" aria-describedby={count > MAX_CHARACTERS ? 'count input-hint' : 'count'} aria-invalid={count > MAX_CHARACTERS} />
        <div className="input-footer"><span id="count" className={count > MAX_CHARACTERS ? 'invalid' : ''}>
          {count.toLocaleString()} / 20,000 characters</span><button className="primary" onClick={() => void submit()}
            disabled={busy || !text.trim() || count > MAX_CHARACTERS}>{busy ? 'Redacting…' : 'Redact Text'}</button></div>
        {count > MAX_CHARACTERS && <p id="input-hint" className="hint invalid">Shorten the text before submitting.</p>}
      </section>
      <section className={`panel output${result ? ' has-result' : ''}`} aria-busy={busy}><div className="panel-heading"><h2>Redacted Output</h2>
        <button onClick={() => void copy()} disabled={!result}>Copy output</button></div>
        {result ? <pre className="redacted" aria-label="Redacted text">{result.redacted_text}</pre> :
          <div className="empty"><p>{busy ? 'Processing text…' : 'Redacted text will appear here.'}</p></div>}
        <p className={result || copyStatus ? 'hint' : 'sr-only'} role="status">{copyStatus || (result ? `${result.entities.length} entities detected. Review before sharing.` : busy ? 'Redaction in progress.' : '')}</p>
      </section>
    </div>
    {error && <div className="error" role="alert">{error}</div>}
    {result && <section className="panel findings"><div className="panel-heading"><h2>Detected Entities</h2>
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
    </div>
    <div id="document-panel" role="tabpanel" aria-labelledby="document-tab" hidden={mode !== 'document'}>
      <DocumentUpload />
    </div>
    <section className="supplementary" aria-label="Information and limitations">
      <aside className="privacy">Automated redaction may miss sensitive information. <strong>Review results before sharing.</strong></aside>
      <div className="info-panels">
        <details className="privacy-details">
          <summary>Privacy &amp; limitations</summary>
          <p>Submitted text and documents are processed by the application's FastAPI backend using DistilBERT. When running locally, processing takes place on your computer. No external AI APIs are required.</p>
          <p>This interface does not log or persist your content. Server logging and retention depend on your setup. Use synthetic content for demos.</p>
          <p>Uploads may use temporary server storage. Clearing a file does not guarantee secure memory or disk erasure. Copying puts the redacted text on your system clipboard. Downloads are saved by your browser.</p>
          <p>This is an experimental tool, not guaranteed anonymization. No detections does not mean a document is free of personal information. Review original and redacted versions before sharing.</p>
          <p>PDF redaction removes whole words when partly detected. Image-only pages are rejected, and images alongside text or vector shapes are not analyzed. DOCX and OCR are not supported. PDF output removes metadata and may invalidate digital signatures or change complex layouts.</p>
        </details>
        <details className="model-details">
          <summary>Model details</summary>
          <dl className="model-facts">
            <div><dt>Model</dt><dd>DistilBERT v2</dd></div>
            <div><dt>Task</dt><dd>BIO token classification</dd></div>
            <div><dt>PII categories</dt><dd>19</dd></div>
            <div><dt>Exact-span F1</dt><dd>91.12%</dd></div>
            <div><dt>Precision</dt><dd>89.81%</dd></div>
            <div><dt>Recall</dt><dd>92.46%</dd></div>
          </dl>
          <p>Trained on approximately 20,000 synthetic English examples and evaluated on 1,500 held-out test examples containing 12,335 annotated PII entities. Performance is measured using exact character-span and entity-label matching.</p>
          <p>These metrics reflect performance on the synthetic test set. Results on real-world documents may differ.</p>
        </details>
      </div>
    </section>
    <footer><span>PII Redaction</span><span>DistilBERT · FastAPI · React</span></footer>
  </main>;
}

