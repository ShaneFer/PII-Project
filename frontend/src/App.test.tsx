import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';

const payload = { redacted_text: '😀 [GIVENNAME]', entities: [{ start: 2, end: 6, label: 'GIVENNAME', score: .95 }] };
let post = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>();
beforeEach(() => {
  post = vi.fn().mockResolvedValue(new Response(JSON.stringify(payload)));
  vi.stubGlobal('fetch', vi.fn((url: string, init?: RequestInit) => url.endsWith('/health')
    ? Promise.resolve(new Response('{"status":"ready"}')) : post(url, init)));
});
const input = () => screen.getByRole('textbox', { name: 'Text to redact' });
const redact = () => screen.getByRole('button', { name: /Redact Text/ });

describe('redaction interface', () => {
  it('identifies the tool and keeps both text panels visible', async () => {
    render(<App />);
    expect(screen.getByRole('link', { name: 'PII Redaction' })).toBeVisible();
    expect(screen.getByRole('heading', { level: 1, name: 'Personal Information Redaction Tool' })).toBeVisible();
    expect(screen.getByText('Detect and redact sensitive information in text and documents using a fine-tuned DistilBERT model.')).toBeVisible();
    expect(screen.getByRole('heading', { name: 'Input Text' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Redacted Output' })).toBeInTheDocument();
    expect(screen.queryByText('Share the message.')).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'GitHub' })).toHaveAttribute('href', 'https://github.com/ShaneFer/PII-Project');
    await screen.findByText('Service connected');
  });
  it('explains where processing happens and distinguishes training from synthetic test results', async () => {
    const user = userEvent.setup();
    render(<App />);
    const processing = screen.getByText(/FastAPI backend using DistilBERT/);
    const model = screen.getByText('DistilBERT v2');
    expect(processing).not.toBeVisible();
    expect(model).not.toBeVisible();
    await user.click(screen.getByText('Privacy & limitations'));
    expect(processing).toBeVisible();
    expect(processing).toHaveTextContent('When running locally, processing takes place on your computer. No external AI APIs are required.');
    await user.click(screen.getByText('Model details'));
    expect(model).toBeVisible();
    expect(screen.getByText(/20,000 synthetic English examples/)).toHaveTextContent('1,500 held-out test examples containing 12,335 annotated PII entities');
    expect(screen.getByText(/synthetic test set/)).toHaveTextContent('Results on real-world documents may differ.');
  });
  it('switches mode tabs by keyboard and preserves the text draft', async () => {
    render(<App />);
    fireEvent.change(input(), { target: { value: 'draft' } });
    const textTab = screen.getByRole('tab', { name: 'Text Redaction' });
    const documentTab = screen.getByRole('tab', { name: 'Document Redaction' });
    fireEvent.keyDown(textTab, { key: 'ArrowRight' });
    expect(documentTab).toHaveAttribute('aria-selected', 'true');
    expect(documentTab).toHaveFocus();
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Drop a document/ })).toBeVisible();
    fireEvent.keyDown(documentTab, { key: 'Home' });
    expect(input()).toHaveValue('draft');
    expect(screen.queryByRole('button', { name: /Drop a document/ })).not.toBeInTheDocument();
    await screen.findByText('Service connected');
  });
  it('blocks empty, whitespace and over-limit input, counting emoji as one', async () => {
    render(<App />);
    expect(redact()).toBeDisabled();
    fireEvent.change(input(), { target: { value: '  \n' } });
    expect(redact()).toBeDisabled();
    fireEvent.change(input(), { target: { value: '😀'.repeat(20_000) } });
    expect(redact()).toBeEnabled();
    fireEvent.change(input(), { target: { value: 'a'.repeat(20_001) } });
    expect(redact()).toBeDisabled();
    await screen.findByText('Service connected');
  });
  it('sends exact input, shows Unicode-aligned entities and copies only backend output', async () => {
    const user = userEvent.setup();
    const clipboard = vi.spyOn(navigator.clipboard, 'writeText').mockResolvedValue();
    render(<App />);
    fireEvent.change(input(), { target: { value: '😀 Alex' } });
    await user.click(redact());
    expect(await screen.findByLabelText('Redacted text')).toHaveTextContent('😀 [GIVENNAME]');
    expect(post.mock.calls[0][0]).toBe('/api/redact');
    expect(post.mock.calls[0][1]).toMatchObject({ method: 'POST', body: '{"text":"😀 Alex"}', cache: 'no-store' });
    await user.click(screen.getByText(/Show original text/));
    expect(screen.getByRole('cell', { name: 'Alex' })).toBeInTheDocument();
    expect(document.querySelector('mark')?.firstChild?.textContent).toBe('Alex');
    await user.click(screen.getByRole('button', { name: 'Copy output' }));
    expect(clipboard).toHaveBeenCalledWith('😀 [GIVENNAME]');
    await user.click(screen.getByRole('button', { name: 'Clear' }));
    expect(input()).toHaveValue('');
    expect(screen.queryByLabelText('Redacted text')).not.toBeInTheDocument();
  });
  it('ignores late responses after editing and aborts the request', async () => {
    let resolve!: (response: Response) => void;
    post.mockImplementation(() => new Promise<Response>(r => { resolve = r; }));
    render(<App />);
    fireEvent.change(input(), { target: { value: '😀 Alex' } });
    fireEvent.click(redact());
    expect(screen.getByRole('button', { name: 'Redacting…' })).toBeDisabled();
    fireEvent.change(input(), { target: { value: 'new draft' } });
    expect(post.mock.calls[0][1]?.signal?.aborted).toBe(true);
    resolve(new Response(JSON.stringify(payload)));
    await waitFor(() => expect(redact()).toBeEnabled());
    expect(screen.queryByLabelText('Redacted text')).not.toBeInTheDocument();
  });
  it('shows safe network errors and allows retry', async () => {
    post.mockRejectedValueOnce(new Error('sensitive exception detail'));
    render(<App />);
    fireEvent.change(input(), { target: { value: '😀 Alex' } });
    fireEvent.click(redact());
    expect(await screen.findByRole('alert')).toHaveTextContent('Cannot reach the API');
    expect(screen.queryByText('sensitive exception detail')).not.toBeInTheDocument();
    fireEvent.click(redact());
    expect(await screen.findByLabelText('Redacted text')).toBeInTheDocument();
  });
  it('explains no detections without claiming safety', async () => {
    post.mockResolvedValue(new Response(JSON.stringify({ redacted_text: 'hello', entities: [] })));
    render(<App />);
    fireEvent.change(input(), { target: { value: 'hello' } }); fireEvent.click(redact());
    expect(await screen.findByText(/does not guarantee/)).toBeInTheDocument();
  });
  it('handles clipboard rejection', async () => {
    const user = userEvent.setup();
    vi.spyOn(navigator.clipboard, 'writeText').mockRejectedValue(new Error('denied'));
    render(<App />);
    fireEvent.change(input(), { target: { value: '😀 Alex' } }); await user.click(redact());
    await screen.findByLabelText('Redacted text');
    await user.click(screen.getByRole('button', { name: 'Copy output' }));
    expect(await screen.findByText(/Copy unavailable/)).toBeInTheDocument();
  });
});

