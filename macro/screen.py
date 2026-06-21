import mss
import numpy as np
import cv2

def screenshot() -> np.ndarray:
    """
    전체 가상 화면(연결된 모든 모니터)을 캡처하여 OpenCV BGR ndarray 형식으로 반환합니다.
    """
    with mss.mss() as sct:
        # sct.monitors[0] represents the virtual monitor (all monitors combined)
        monitor = sct.monitors[0]
        sct_img = sct.grab(monitor)
        
        # Convert to numpy array (BGRA)
        img = np.array(sct_img)
        # Convert BGRA to BGR for OpenCV
        img_bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        return img_bgr

def screenshot_region(x: int, y: int, w: int, h: int) -> np.ndarray:
    """
    특정 영역을 캡처하여 OpenCV BGR ndarray 형식으로 반환합니다.
    x, y: 좌상단 시작 좌표
    w, h: 너비와 높이
    """
    with mss.mss() as sct:
        monitor = {"top": y, "left": x, "width": w, "height": h}
        sct_img = sct.grab(monitor)
        
        # Convert to numpy array (BGRA)
        img = np.array(sct_img)
        # Convert BGRA to BGR for OpenCV
        img_bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        return img_bgr

def save_region(x: int, y: int, w: int, h: int, path: str):
    """
    특정 영역을 캡처하여 이미지 파일로 저장합니다. (기본 PNG 형식 추천)
    """
    img = screenshot_region(x, y, w, h)
    cv2.imwrite(path, img)
