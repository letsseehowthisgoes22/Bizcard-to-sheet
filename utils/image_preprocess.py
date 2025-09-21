import cv2, imutils
import numpy as np

def load_and_rectify(path):
    orig = cv2.imread(path)
    if orig is None:
        raise RuntimeError("Unable to read image")

    image = imutils.resize(orig, width=700)
    ratio = orig.shape[1] / float(image.shape[1])

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5,5), 0)
    edged = cv2.Canny(gray, 30, 150)
    cnts = cv2.findContours(edged.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cnts = imutils.grab_contours(cnts)
    cnts = sorted(cnts, key=cv2.contourArea, reverse=True)[:5]

    cardCnt = None
    for c in cnts:
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.02 * peri, True)
        if len(approx) == 4:
            cardCnt = approx
            break

    if cardCnt is not None:
        warped = imutils.perspective.four_point_transform(orig, cardCnt.reshape(4,2) * ratio)
    else:
        warped = orig.copy()

    # Preprocess for OCR
    gray = cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY)
    gray = cv2.bilateralFilter(gray, 9, 75, 75)
    sharp = cv2.addWeighted(gray, 1.5, cv2.GaussianBlur(gray,(0,0),1.0), -0.5, 0)
    thr = cv2.adaptiveThreshold(sharp,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY,31,10)
    return thr
