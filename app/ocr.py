import os, tempfile
from PIL import Image
import pillow_heif
pillow_heif.register_heif_opener()

import easyocr

_reader = None

def get_reader():
    global _reader
    if _reader is None:
        _reader = easyocr.Reader(['en'], gpu=False, verbose=False)
    return _reader

def _to_temp_jpeg(path: str) -> str:
    img = Image.open(path).convert("RGB")   # HEIC/JPG/PNG → RGB
    fd, tmp = tempfile.mkstemp(prefix="_ocr_", suffix=".jpg"); os.close(fd)
    img.save(tmp, "JPEG", quality=95, subsampling=0)
    return tmp

def ocr_image_to_text(path: str) -> str:
    """
    Open any image (HEIC/JPG/PNG), normalize via Pillow, run EasyOCR, and
    return newline-joined text lines (deduped).
    """
    tmp = _to_temp_jpeg(path)
    try:
        reader = get_reader()
        result = reader.readtext(tmp, detail=1, paragraph=False)  # [(box, text, conf), ...]
    finally:
        try: os.remove(tmp)
        except: pass

    lines = []
    for item in result:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            txt = (item[1] or "").strip()
            if txt:
                lines.append(txt)

    out, seen = [], set()
    for ln in lines:
        if ln not in seen:
            seen.add(ln); out.append(ln)
    return "\n".join(out)
