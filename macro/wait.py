import time
import cv2
import numpy as np
from .color import color_near
from .image import image_exists
from .screen import screenshot_region

def wait_until(condition_func, timeout: float = 5, interval: float = 0.1) -> bool:
    """
    condition_func가 True를 반환할 때까지 대기합니다.
    timeout을 넘으면 False를 반환합니다.
    """
    start_time = time.time()
    while time.time() - start_time < timeout:
        if condition_func():
            return True
        time.sleep(interval)
    return False

def wait_until_color(x: int, y: int, target: tuple, tolerance: float = 30, timeout: float = 5, interval: float = 0.1) -> bool:
    """
    특정 좌표가 목표 색상과 유사해질 때까지 대기합니다.
    """
    return wait_until(lambda: color_near(x, y, target, tolerance), timeout, interval)

def wait_until_image(template_path: str, region: tuple = None, threshold: float = 0.9, timeout: float = 5, interval: float = 0.1) -> bool:
    """
    특정 이미지가 화면에 나타날 때까지 대기합니다.
    """
    return wait_until(lambda: image_exists(template_path, region, threshold), timeout, interval)

def wait_until_region_changed(region: tuple, threshold: float = 10.0, timeout: float = 5, interval: float = 0.1) -> bool:
    """
    특정 영역의 화면이 변경될 때까지 대기합니다.
    region: (x, y, w, h)
    threshold: 변경 감지 감도 (Grayscale 평균 픽셀 차이 기준)
    """
    x, y, w, h = region
    try:
        init_img = screenshot_region(x, y, w, h)
        init_gray = cv2.cvtColor(init_img, cv2.COLOR_BGR2GRAY)
    except Exception:
        # 캡처 실패 시 바로 대기 루프로 진입하거나 False 반환
        return False

    def has_changed() -> bool:
        try:
            curr_img = screenshot_region(x, y, w, h)
            curr_gray = cv2.cvtColor(curr_img, cv2.COLOR_BGR2GRAY)
            # 두 프레임의 절대 오차 계산
            diff = cv2.absdiff(init_gray, curr_gray)
            mean_diff = np.mean(diff)
            return float(mean_diff) > threshold
        except Exception:
            return False

    return wait_until(has_changed, timeout, interval)
