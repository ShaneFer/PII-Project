PII Redaction Tool | Windows x64

1. Extract the entire ZIP into a short folder such as C:\PII.
2. Double-click Start.cmd or run .\Start.cmd in PowerShell.
3. Wait for the server to report startup complete, then open
   http://127.0.0.1:5173/ in a browser. Leave the terminal open.
4. Press Ctrl+C in that terminal to stop the server.

If port 5173 is busy, run .\Start.cmd --port 5174 and use the new URL.
The first launch can take a minute. Keep the extracted files together.
This build contains Python, the CPU inference libraries, the web interface
and the verified DistilBERT v2 model. No sign-in or model download is needed.
If the launcher reports a missing Microsoft Visual C++ runtime, install
the x64 version from Microsoft and retry. https://aka.ms/vc14/vc_redist.x64.exe

Try this synthetic input
Contact Alex Morgan at alex@example.com.

Use synthetic examples for grading. Automated detection can miss sensitive
information. Review results before sharing. Image-only PDFs are unsupported.

Project and source code
https://github.com/ShaneFer/PII-Project

Runtime package versions are listed in runtime/packages.txt.
Python and dependency notices are included in runtime/ and licenses/.
