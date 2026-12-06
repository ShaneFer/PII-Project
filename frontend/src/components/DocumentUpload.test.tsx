import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import DocumentUpload from './DocumentUpload';

const upload = (file: File) => fireEvent.change(screen.getByLabelText(/Choose a document/), { target: { files: [file] } });
const submit = () => screen.getByRole('button', { name: 'Redact document' });
it('previews TXT literally, preserving whitespace and Unicode, and clears both panels', async () => {
  const original = '😀  Example\n\t<script>literal text</script>';
  const redacted = '😀  [NAME]\n\t<script>literal text</script>';
  vi.mocked(fetch).mockResolvedValueOnce(new Response(redacted, { headers: { 'Content-Type': 'text/plain' } }));
  render(<DocumentUpload />); upload(new File([original], 'sample.txt')); fireEvent.click(submit());
  expect((await screen.findByLabelText('Original text preview')).textContent).toBe(original);
  expect(screen.getByLabelText('Redacted text preview').textContent).toBe(redacted);
  expect(document.querySelector('.txt-preview script')).toBeNull();
  expect(screen.queryByText(/Preview shortened/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Clear document' }));
  expect(screen.queryByLabelText('Original text preview')).not.toBeInTheDocument();
  expect(screen.queryByLabelText('Redacted text preview')).not.toBeInTheDocument();
});

it('limits Unicode previews but copies and downloads the complete redacted text', async () => {
  const fullText = '😀'.repeat(10_001) + '\nEnd';
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } });
  vi.mocked(fetch).mockResolvedValueOnce(new Response(fullText, { headers: { 'Content-Type': 'text/plain' } }));
  render(<DocumentUpload />); upload(new File([fullText], 'long.txt')); fireEvent.click(submit());
  expect((await screen.findByLabelText('Redacted text preview')).textContent).toBe('😀'.repeat(10_000));
  expect(screen.getAllByText(/Preview shortened/)).toHaveLength(2);
  const blob = vi.mocked(URL.createObjectURL).mock.calls[0][0] as Blob;
  expect(blob.size).toBe(new Blob([fullText]).size);
  fireEvent.click(screen.getByRole('button', { name: 'Copy redacted text' }));
  expect(await screen.findByText('Copied the full redacted text.')).toBeInTheDocument();
  expect(writeText).toHaveBeenCalledWith(fullText);
});

it('handles clipboard denial without removing the download or preview', async () => {
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: vi.fn().mockRejectedValue(new Error('denied')) } });
  render(<DocumentUpload />); upload(new File(['hello'], 'sample.txt')); fireEvent.click(submit());
  fireEvent.click(await screen.findByRole('button', { name: 'Copy redacted text' }));
  expect(await screen.findByText(/Copy unavailable/)).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Download redacted.txt' })).toBeInTheDocument();
  expect(screen.getByLabelText('Redacted text preview')).toBeInTheDocument();
});
it('accepts drops, shows metadata, rejects multiple files and supports removal', () => {
  render(<DocumentUpload />);
  const zone = screen.getByRole('button', { name: /Drop a document/ });
  fireEvent.drop(zone, { dataTransfer: { files: [new File(['hello'], 'sample.txt')] } });
  expect(screen.getByText('sample.txt')).toBeInTheDocument();
  expect(screen.getByText('TXT · 5 B')).toBeInTheDocument();
  expect(submit()).toBeEnabled();
  fireEvent.click(screen.getByRole('button', { name: 'Remove selected document' }));
  expect(submit()).toBeDisabled();
  fireEvent.drop(zone, { dataTransfer: { files: [new File(['a'], 'a.txt'), new File(['b'], 'b.txt')] } });
  expect(screen.getByRole('alert')).toHaveTextContent('one document');
  expect(submit()).toBeDisabled();
});

it('shows PDF comparison and counts, and releases both URLs on removal', async () => {
  vi.mocked(URL.createObjectURL).mockReturnValueOnce('blob:redacted').mockReturnValueOnce('blob:original');
  vi.mocked(fetch).mockResolvedValueOnce(new Response('%PDF synthetic', {
    headers: { 'Content-Type': 'application/pdf', 'X-PII-Entity-Count': '0', 'X-PII-Page-Count': '2' },
  }));
  render(<DocumentUpload />); upload(new File(['%PDF synthetic'], 'sample.pdf')); fireEvent.click(submit());
  expect(await screen.findByTitle('Original PDF preview')).toHaveAttribute('src', 'blob:original');
  expect(screen.getByTitle('Redacted PDF preview')).toHaveAttribute('src', 'blob:redacted');
  expect(screen.getByText('0')).toBeInTheDocument(); expect(screen.getByText('2')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Remove selected document' }));
  expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:redacted');
  expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:original');
  expect(screen.queryByTitle('Original PDF preview')).not.toBeInTheDocument();
});

it('handles missing counts without presenting them as zero, and omits PDF viewers for TXT', async () => {
  vi.mocked(fetch).mockResolvedValueOnce(new Response('safe text', { headers: { 'Content-Type': 'text/plain' } }));
  render(<DocumentUpload />); upload(new File(['hello'], 'test.txt')); fireEvent.click(submit());
  await screen.findByRole('link', { name: 'Download redacted.txt' });
  expect(screen.getAllByText('Unavailable')).toHaveLength(2);
  expect(screen.queryByTitle('Original PDF preview')).not.toBeInTheDocument();
});
const reply = () => new Response('Email [EMAIL]', { headers: { 'Content-Type': 'text/plain', 'X-PII-Entity-Count': '1', 'X-PII-Page-Count': '1' } });
beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(reply()));
  vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: vi.fn(() => 'blob:synthetic'), revokeObjectURL: vi.fn() }));
});
it('validates extension, size and empty documents', () => {
  render(<DocumentUpload />);
  expect(submit()).toBeDisabled();
  upload(new File(['x'], 'test.docx')); expect(submit()).toBeDisabled();
  upload(new File([], 'empty.txt')); expect(submit()).toBeDisabled();
  const large = new File(['x'], 'large.pdf');
  Object.defineProperty(large, 'size', { value: 10 * 1024 * 1024 + 1 });
  upload(large); expect(submit()).toBeDisabled();
  upload(new File(['synthetic'], 'test.TXT')); expect(submit()).toBeEnabled();
});
it('posts multipart data and cleans up the downloadable object URL', async () => {
  render(<DocumentUpload />);
  const file = new File(['synthetic'], 'sample.txt'); upload(file); fireEvent.click(submit());
  expect(await screen.findByRole('link', { name: 'Download redacted.txt' })).toHaveAttribute('download', 'redacted.txt');
  const [url, init] = vi.mocked(fetch).mock.calls[0];
  expect(url).toBe('/api/redact/file');
  expect((init?.body as FormData).get('file')).toBe(file);
  expect(init?.cache).toBe('no-store');
  fireEvent.click(screen.getByRole('button', { name: 'Clear document' }));
  expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:synthetic');
  expect(screen.queryByRole('link')).not.toBeInTheDocument();
});
it('allows retry after a safe error without reselecting the file', async () => {
  vi.mocked(fetch).mockResolvedValueOnce(new Response('private upstream contents', { status: 500 }));
  render(<DocumentUpload />); upload(new File(['synthetic'], 'test.txt')); fireEvent.click(submit());
  expect(await screen.findByRole('alert')).toHaveTextContent('HTTP 500');
  expect(screen.queryByText('private upstream contents')).not.toBeInTheDocument();
  expect(submit()).toBeEnabled(); fireEvent.click(submit());
  expect(await screen.findByRole('link')).toBeInTheDocument();
});
it('rejects an unexpected response MIME type', async () => {
  vi.mocked(fetch).mockResolvedValueOnce(new Response('<html>error</html>', { headers: { 'Content-Type': 'text/html' } }));
  render(<DocumentUpload />); upload(new File(['synthetic'], 'test.pdf')); fireEvent.click(submit());
  expect(await screen.findByRole('alert')).toHaveTextContent('Unexpected file type');
  expect(URL.createObjectURL).not.toHaveBeenCalled();
});
it('cancels a pending upload and ignores late results', async () => {
  let resolve!: (response: Response) => void;
  vi.mocked(fetch).mockImplementationOnce(() => new Promise(r => { resolve = r; }));
  render(<DocumentUpload />); upload(new File(['synthetic'], 'test.txt')); fireEvent.click(submit());
  fireEvent.click(screen.getByRole('button', { name: 'Clear document' }));
  expect(vi.mocked(fetch).mock.calls[0][1]?.signal?.aborted).toBe(true);
  resolve(reply());
  await waitFor(() => expect(submit()).toBeDisabled());
  expect(screen.queryByRole('link')).not.toBeInTheDocument();
  expect(URL.createObjectURL).not.toHaveBeenCalled();
});
