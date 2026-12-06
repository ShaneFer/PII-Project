import { useEffect, useRef, useState } from 'react';
import './DocumentUpload.css';
import { API_BASE } from '../api';

const MAX_BYTES = 10 * 1024 * 1024;
const ALLOWED_EXTENSIONS = ['.pdf', '.txt'];
const PREVIEW_CHARACTERS = 10_000;

function readOriginalText(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error('Could not read the selected text file. Please select it again.'));
    reader.readAsText(file, 'utf-8');
  });
}

function TextPreview({ label, text }: { label: string; text: string }) {
  const characters = Array.from(text);
  const shortened = characters.length > PREVIEW_CHARACTERS;
  return <div><h4>{label}</h4>
    <pre className="txt-preview" tabIndex={0} aria-label={`${label} preview`}>
      {characters.slice(0, PREVIEW_CHARACTERS).join('')}
    </pre>
    {shortened && <p className="preview-notice">Showing the first 10,000 of {characters.length.toLocaleString()} characters. Preview shortened; copying and downloading include the full redacted text.</p>}
  </div>;
}

type Downloadable = {
  href: string;
  filename: string;
  entityCount: string;
  pageCount: string;
  text?: { original: string; redacted: string };
};

export default function DocumentUpload() {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [download, setDownload] = useState<Downloadable | null>(null);
  const [originalPreview, setOriginalPreview] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [copyStatus, setCopyStatus] = useState('');
  const active = useRef<AbortController | null>(null);
  const revision = useRef(0);
  const validFile = !!file && file.size > 0 && file.size <= MAX_BYTES &&
    ALLOWED_EXTENSIONS.some(extension => file.name.toLowerCase().endsWith(extension));

  useEffect(() => () => { revision.current++; active.current?.abort(); }, []);

  useEffect(() => {
    return () => { if (download) URL.revokeObjectURL(download.href); };
  }, [download]);

  // Preview only after a successful PDF response. Both URLs stay in this browser;
  // no third-party viewer service or persistent storage is involved.
  useEffect(() => {
    if (!file || download?.filename !== 'redacted.pdf') { setOriginalPreview(null); return; }
    const url = URL.createObjectURL(new Blob([file], { type: 'application/pdf' }));
    setOriginalPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file, download]);

  function selectFile(nextFile: File | null) {
    setCopyStatus('');
    setDragging(false);
    revision.current++;
    active.current?.abort();
    active.current = null;
    setIsRunning(false);
    setFile(nextFile);
    setDownload(null);
    setError(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
    if (!nextFile) return;
    const lowerName = nextFile.name.toLowerCase();
    if (!ALLOWED_EXTENSIONS.some((extension) => lowerName.endsWith(extension))) {
      setError('Choose a searchable .pdf or UTF-8 .txt document. DOCX and scanned PDFs are not supported yet.');
    } else if (!nextFile.size) {
      setError('Choose a nonempty document.');
    } else if (nextFile.size > MAX_BYTES) {
      setError('The maximum file size is 10 MiB.');
    }
  }

  function chooseFiles(files: FileList | null) {
    if (!files?.length) return;
    if (files.length !== 1) { selectFile(null); setError('Choose one document at a time.'); return; }
    selectFile(files[0]);
  }

  function countHeader(value: string | null) {
    return value !== null && /^\d+$/.test(value) && Number.isSafeInteger(Number(value))
      ? Number(value).toLocaleString() : 'Unavailable';
  }

  async function handleRedaction() {
    if (!file || !validFile || isRunning) return;
    const id = ++revision.current;
    const controller = new AbortController();
    active.current = controller;
    const timer = window.setTimeout(() => {
      if (revision.current !== id) return;
      revision.current++;
      controller.abort(); active.current = null; setIsRunning(false);
      setError('Processing timed out after 5 minutes. Try a smaller document or check the API.');
    }, 300_000);
    setIsRunning(true);
    setCopyStatus('');
    setError(null);
    setDownload(null);
    try {
      const body = new FormData();
      body.append('file', file);
      // In development, the Vite /api proxy rewrites this to /redact/file.
      const response = await fetch(`${API_BASE}/redact/file`, {
        method: 'POST', body, signal: controller.signal, cache: 'no-store',
        credentials: 'omit', referrerPolicy: 'no-referrer',
      });
      if (!response.ok) {
        // Never echo an upstream body: it may contain private file contents.
        throw new Error(response.status === 413 ? 'The maximum file size is 10 MiB.' :
          response.status === 422 ? 'Document rejected. Check UTF-8 encoding, PDF validity, scanned or encrypted pages, and document limits.' :
          `Document redaction failed (HTTP ${response.status}). Try again or check the API.`);
      }
      const isPdf = file.name.toLowerCase().endsWith('.pdf');
      if (!response.headers.get('Content-Type')?.toLowerCase().startsWith(isPdf ? 'application/pdf' : 'text/plain')) {
        throw new Error('Unexpected file type returned by the API. No download was created.');
      }
      const redactedText = isPdf ? undefined : await response.clone().text();
      const blob = await response.blob();
      if (revision.current !== id) return;
      const text = isPdf ? undefined : { original: await readOriginalText(file), redacted: redactedText! };
      if (revision.current !== id) return;
      setDownload({
        text,
        href: URL.createObjectURL(blob),
        filename: isPdf ? 'redacted.pdf' : 'redacted.txt',
        entityCount: countHeader(response.headers.get('X-PII-Entity-Count')),
        pageCount: countHeader(response.headers.get('X-PII-Page-Count')),
      });
    } catch (cause) {
      if (revision.current === id) setError(cause instanceof TypeError
        ? 'Cannot reach the API. Start FastAPI and try again.'
        : cause instanceof Error ? cause.message : 'Unable to process document.');
    } finally {
      window.clearTimeout(timer);
      if (revision.current === id) { setIsRunning(false); active.current = null; }
    }
  }

  async function copyRedactedText() {
    if (!download?.text) return;
    const id = revision.current;
    try {
      await navigator.clipboard.writeText(download.text.redacted);
      if (revision.current === id) setCopyStatus('Copied the full redacted text.');
    } catch {
      if (revision.current === id) setCopyStatus('Copy unavailable. Download redacted.txt to access the full text.');
    }
  }

  return (
    <section className="document-upload" aria-labelledby="document-upload-title">
      <h2 id="document-upload-title">Redact a document</h2>
      <p>Choose a searchable PDF or UTF-8 text file. Up to 100 PDF pages and 250,000 characters.</p>
      <label className="sr-only" htmlFor="pii-document-file">Choose a document (.pdf, .txt, 10 MiB maximum)</label>
      <input
        className="sr-only"
        tabIndex={-1}
        id="pii-document-file"
        ref={fileInputRef}
        type="file"
        accept=".pdf,.txt,application/pdf,text/plain"
        onChange={(event) => chooseFiles(event.currentTarget.files)}
      />
      <button type="button" className={`document-upload__dropzone ${dragging ? 'is-dragging' : ''}`}
        onClick={() => fileInputRef.current?.click()}
        onDragOver={event => { event.preventDefault(); event.dataTransfer.dropEffect = 'copy'; setDragging(true); }}
        onDragLeave={event => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false); }}
        onDrop={event => { event.preventDefault(); setDragging(false); chooseFiles(event.dataTransfer.files); }}>
        <span aria-hidden="true" className="upload-symbol">↑</span>
        <strong>Drop a document here, or click to browse</strong>
        <span>Searchable PDF or UTF-8 TXT · Up to 10 MiB · One file at a time</span>
      </button>
      {file && <div className="document-upload__file">
        <div><strong className="document-upload__name">{file.name}</strong>
          <span>{file.name.split('.').pop()?.toUpperCase() || 'Unknown'} · {file.size < 1024 ? `${file.size} B` : file.size < 1024 * 1024
            ? `${(file.size / 1024).toFixed(1)} KiB` : `${(file.size / (1024 * 1024)).toFixed(2)} MiB`}</span></div>
        <button type="button" className="document-upload__secondary" onClick={() => selectFile(null)} aria-label="Remove selected document">Remove</button>
      </div>}
      <div className="document-upload__actions">
        <button type="button" onClick={handleRedaction} disabled={!validFile || isRunning}>
          {isRunning ? 'Redacting…' : 'Redact document'}
        </button>
        <button type="button" className="document-upload__secondary" onClick={() => selectFile(null)} disabled={!file && !isRunning}>
          Clear document
        </button>
      </div>
      {error && <p role="alert" className="document-upload__error">{error}</p>}
      {isRunning && <p role="status">Processing document… Clear or choose another file to cancel waiting.</p>}
      {download && (
        <div role="status" className="document-upload__result">
          <div><h3>Processing complete</h3>
            <dl className="document-upload__stats">
              <div><dt>Pages processed</dt><dd>{download.pageCount}</dd></div>
              <div><dt>Entities detected</dt><dd>{download.entityCount}</dd></div>
              <div><dt>Output format</dt><dd>{download.filename.endsWith('.pdf') ? 'PDF' : 'TXT'}</dd></div>
            </dl>
          </div>
          <div className="document-result-actions">
            {download.text && <button type="button" onClick={() => void copyRedactedText()}>Copy redacted text</button>}
            <a href={download.href} download={download.filename}>Download {download.filename}</a>
          </div>
        </div>
      )}
      {download?.text && <section className="pdf-review" aria-labelledby="txt-review-title">
        <h3 id="txt-review-title">Compare text before sharing</h3>
        <p>The original contains unredacted information. Review the result for missed personal details.</p>
        <div className="pdf-comparison">
          <TextPreview label="Original text" text={download.text.original} />
          <TextPreview label="Redacted text" text={download.text.redacted} />
        </div>
        <p role="status">{copyStatus}</p>
      </section>}
      {download?.filename === 'redacted.pdf' && originalPreview && <section className="pdf-review" aria-labelledby="pdf-review-title">
        <h3 id="pdf-review-title">Compare before sharing</h3>
        <p>The original contains unredacted information. Inspect every page for missed PII. The viewers scroll independently; preview alone does not verify removal.</p>
        <div className="pdf-comparison">
          <div><h4>Original PDF <span>Contains original information</span></h4>
            <iframe title="Original PDF preview" src={originalPreview} />
            <a href={originalPreview} target="_blank" rel="noopener noreferrer">Open original PDF in a new tab</a>
          </div>
          <div><h4>Redacted PDF <span>Review for missed information</span></h4>
            <iframe title="Redacted PDF preview" src={download.href} />
            <a href={download.href} target="_blank" rel="noopener noreferrer">Open redacted PDF in a new tab</a>
          </div>
        </div>
        <p className="document-upload__warning">If your browser cannot display embedded PDFs, use the links above or download the result. Removing or replacing the file releases these preview links.</p>
      </section>}
    </section>
  );
}
