# PII Redaction web interface

React, TypeScript and Vite provide text review and document comparison. The [installation guide](../INSTALL.md) covers both services and the v2 checkpoint.

## Development

From this directory with Node.js 22.12+ and FastAPI running on port 8000, run `npm ci` and `npm run dev`. [Vite](vite.config.ts) forwards `/api/health`, `/api/redact` and `/api/redact/file` to FastAPI and strips the `/api` prefix. Select **Recheck** after restarting the backend.

- **Text** sends the unchanged input. The app validates the response, copies the server's redacted text and reconstructs highlights using zero-based Python Unicode code points with exclusive end offsets. Original values are behind a disclosure.
- **Documents** send a single multipart file. PDF previews use browser object URLs. TXT previews show up to 10,000 characters per pane. Copy and download use the full output. [Example comparison](../docs/screenshots/document.png).
- **Cancellation** invalidates stale responses. The client times out after 60 seconds for text or five minutes for files. The server can continue processing a cancelled request.
- **Privacy** depends on the backend location and logging configuration. The interface keeps content in page memory. Downloads and the system clipboard can persist. Review [limitations](../docs/evaluation.md#limits-and-responsible-use) before sharing results.

## Build and routing

The repository launcher serves [bundle](bundle/) alongside FastAPI at `127.0.0.1:5173`. After editing the interface, run `npm run build:bundle` with the default `/api` base URL and include the updated bundle in the same commit. CI compares it against a clean build. [React license notices](licenses/) accompany the compiled files.

Run `npm test` for Vitest and `npm run build` to type-check and bundle into `dist/`. The development proxy does not ship in the bundle. Serve the static files and forward `/api/*` to FastAPI with the prefix stripped.

Alternatively, set `VITE_API_BASE_URL` at build time and rebuild. Cross-origin deployment requires a suitable CORS configuration, including exposure of the two count headers for document summaries. The backend defaults to same-origin access. Keep model paths, weights and credentials out of public assets and `VITE_` variables.

If the API appears unavailable, check [health](http://127.0.0.1:8000/health) directly, then verify the proxy. For HTTP 422 check the input format and [limits](../INSTALL.md#api-and-limits). If the browser blocks clipboard access, select the text manually or use the document download.
