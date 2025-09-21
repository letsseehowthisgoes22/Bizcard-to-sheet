import os
import pytesseract
from google.cloud import vision
import google.auth
import cv2
import numpy as np

try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False

def _vision_client():
    # Relies on GOOGLE_APPLICATION_CREDENTIALS env var or default creds
    try:
        client = vision.ImageAnnotatorClient()
        return client
    except Exception as e:
        return None

def _easyocr_reader():
    if not EASYOCR_AVAILABLE:
        return None
    try:
        return easyocr.Reader(['en'])
    except Exception:
        return None

def ocr_with_vision_then_tesseract(img):
    """
    img: OpenCV image (np.ndarray), preprocessed binary or grayscale
    Returns: (text, field_confidence_float_or_None)
    """
    text = ""
    conf = None

    # Try EasyOCR first if available
    if EASYOCR_AVAILABLE:
        try:
            reader = _easyocr_reader()
            if reader:
                results = reader.readtext(img)
                if results:
                    text_parts = []
                    confidences = []
                    for (bbox, detected_text, confidence) in results:
                        text_parts.append(detected_text)
                        confidences.append(confidence)
                    text = '\n'.join(text_parts)
                    conf = sum(confidences) / len(confidences) if confidences else None
        except Exception:
            pass

    # Try Vision API if EasyOCR didn't work or gave poor results
    if not text or (conf is not None and conf < 0.7):
        client = _vision_client()
        if client is not None:
            try:
                # encode image
                ok, buf = cv2.imencode(".png", img)
                content = buf.tobytes()
                image = vision.Image(content=content)
                response = client.document_text_detection(image=image)
                if response and response.full_text_annotation and response.full_text_annotation.text:
                    vision_text = response.full_text_annotation.text
                    # crude confidence estimation from symbols
                    total = 0.0; count = 0
                    for page in response.full_text_annotation.pages:
                        for block in page.blocks:
                            for par in block.paragraphs:
                                for word in par.words:
                                    for symbol in word.symbols:
                                        if symbol.confidence is not None:
                                            total += symbol.confidence; count += 1
                    vision_conf = total / count if count > 0 else None
                    
                    # Use Vision result if better or EasyOCR failed
                    if not text or (vision_conf and (not conf or vision_conf > conf)):
                        text = vision_text
                        conf = vision_conf
            except Exception as e:
                pass

    # Fallback or supplement with Tesseract
    if not text or (conf is not None and conf < 0.5):
        try:
            # If mac brew path differs, set: pytesseract.pytesseract.tesseract_cmd = "/opt/homebrew/bin/tesseract"
            t = pytesseract.image_to_string(img)
            if t and len(t) > len(text):
                text = t
                conf = None  # tess doesn't give a simple global conf here
        except Exception as e:
            pass

    return text, conf