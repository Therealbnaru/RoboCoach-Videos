"""Fetch the pretrained English data once and verify its digest."""
import hashlib
import urllib.request
from pathlib import Path

target = Path(__file__).resolve().parent / "tessdata" / "eng.traineddata"
digest = "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2"
if not target.exists():
    with urllib.request.urlopen("https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/eng.traineddata", timeout=90) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise SystemExit("Unexpected English data digest. Check upstream before updating.")
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(data)
if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
    raise SystemExit("Bad eng.traineddata file")
print("English OCR data ready")
