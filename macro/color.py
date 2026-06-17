import math
import numpy as np
from .inspector import get_pixel_color
from .screen import screenshot_region

def color_distance(c1: tuple, c2: tuple) -> float:
    """
    두 RGB 색상 사이의 거리를 계산합니다.
    c1, c2는 (r, g, b) 튜플입니다.
    """
    return math.sqrt((c1[0] - c2[0])**2 + (c1[1] - c2[1])**2 + (c1[2] - c2[2])**2)

def is_color_near(actual: tuple, target: tuple, tolerance: float = 30) -> bool:
    """
    actual 색상이 target 색상과 tolerance 이내로 가까운지 판단합니다.
    """
    return color_distance(actual, target) <= tolerance

def color_near(x: int, y: int, target: tuple, tolerance: float = 30) -> bool:
    """
    특정 좌표의 현재 색상이 target 색상과 유사한지 판단합니다.
    """
    try:
        actual = get_pixel_color(x, y)
        return is_color_near(actual, target, tolerance)
    except Exception:
        return False

def average_color(region: tuple) -> tuple:
    """
    특정 영역의 평균 RGB 색상을 계산합니다.
    region: (x, y, w, h)
    """
    x, y, w, h = region
    img = screenshot_region(x, y, w, h)
    # img는 BGR 형식입니다.
    # 축 0, 1(높이, 너비)을 가로질러 평균을 냅니다.
    avg_bgr = np.mean(img, axis=(0, 1))
    return int(avg_bgr[2]), int(avg_bgr[1]), int(avg_bgr[0])
