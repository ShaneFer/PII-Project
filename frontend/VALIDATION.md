# Validation — December 5, 2026

- Inspected the existing local `pii_redaction/api.py`, `inference.py` and `pyproject.toml` before implementation.
- Installed dependencies with Node 24.14.0 / npm 11.9.0. The lockfile captures the resolved versions. npm reported zero known vulnerabilities at install time.
- `npm.cmd test`: **16 tests passed** across two test files.
- `npm.cmd run build`: **passed**, including TypeScript checking and Vite production bundling.
- Started the existing FastAPI app with `PII_MODEL_DIR` pointing to the existing `models/pii-distilbert-v2` directory. Application startup completed successfully.
- Opened the Vite frontend in Brave. The health badge reported API ready through `/api/health`.
- Submitted synthetic text containing a leading emoji, a fictional name and an example.com email. The real model returned GIVENNAME, SURNAME and EMAIL detections; the UI displayed the backend redacted text and correctly aligned the original-text highlights/table.
- Inspected the desktop layout and a 390-pixel viewport with stacked panels. Reset the viewport afterward. This is a smoke check, not exhaustive device/accessibility certification.
- Clear removed the synthetic input and results in the browser.

Automated error, cancellation and clipboard tests use controlled fetch/clipboard substitutes; they do not measure model accuracy. The application itself always calls FastAPI. No model files or Python source were modified. No deployment was performed.
