"""Serve the built UI and the verified v2 API from one local process."""
import argparse
import os

from pii_redaction.checkpoint import CHECKPOINT, WEB, verify_checkpoint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=5173)
    args = parser.parse_args()
    if not (WEB / "index.html").is_file():
        parser.exit(1, "Missing frontend/bundle. Download the complete repository.\n")
    print("Verifying the model and loading DistilBERT v2...", flush=True)
    try:
        verify_checkpoint()
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Model verification failed: {exc}\nRestore checkpoint/v2 from the repository.\n")

    os.environ["PII_MODEL_DIR"] = str(CHECKPOINT)
    os.environ["HF_HUB_OFFLINE"] = "1"
    import uvicorn
    from pii_redaction.api import create_app

    print(f"Open http://127.0.0.1:{args.port}/ after startup completes. Press Ctrl+C to stop.", flush=True)
    uvicorn.run(create_app(web_dir=WEB), host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
