import cv2
import numpy as np
import os
from .screen import screenshot, screenshot_region

class MatchResult:
    """
    이미지 매칭 결과를 저장하는 클래스.
    """
    def __init__(self, x: int, y: int, w: int, h: int, score: float):
        self.x = x
        self.y = y
        self.w = w
        self.h = h
        self.score = score

    @property
    def center(self) -> tuple:
        return self.x + self.w // 2, self.y + self.h // 2

def find_image(template_path: str, region: tuple = None, threshold: float = 0.9) -> MatchResult:
    """
    화면에서 template_path 이미지와 유사한 영역을 찾습니다.
    
    template_path: 찾을 이미지 파일 경로
    region: 탐색할 화면 영역 (x, y, w, h). None이면 전체 화면에서 탐색합니다.
    threshold: 유사도 기준값 (0.0 ~ 1.0)
    
    return: MatchResult 또는 발견되지 않은 경우 None
    """
    if not os.path.exists(template_path):
        raise FileNotFoundError(f"Template image not found at: {template_path}")
        
    # Load template in grayscale
    template = cv2.imread(template_path, cv2.IMREAD_GRAYSCALE)
    if template is None:
        raise ValueError(f"Failed to load image (corrupt file?): {template_path}")
        
    h_t, w_t = template.shape[:2]

    # Grab screen or region
    if region:
        rx, ry, rw, rh = region
        # If the region is smaller than the template, template matching is impossible
        if rw < w_t or rh < h_t:
            return None
        screen_img = screenshot_region(rx, ry, rw, rh)
        offset_x, offset_y = rx, ry
    else:
        screen_img = screenshot()
        offset_x, offset_y = 0, 0

    # Ensure screen is not smaller than template
    h_s, w_s = screen_img.shape[:2]
    if w_s < w_t or h_s < h_t:
        return None

    # Convert captured screen to grayscale
    screen_gray = cv2.cvtColor(screen_img, cv2.COLOR_BGR2GRAY)

    # Perform Template Matching
    res = cv2.matchTemplate(screen_gray, template, cv2.TM_CCOEFF_NORMED)
    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)

    if max_val >= threshold:
        # Calculate matching coordinates in global display space
        match_x = offset_x + max_loc[0]
        match_y = offset_y + max_loc[1]
        return MatchResult(match_x, match_y, w_t, h_t, max_val)

    return None

def image_exists(template_path: str, region: tuple = None, threshold: float = 0.9) -> bool:
    """
    특정 이미지가 화면에 존재하는지 여부를 반환합니다.
    """
    return find_image(template_path, region, threshold) is not None

def click_image(template_path: str, region: tuple = None, threshold: float = 0.9) -> bool:
    """
    특정 이미지를 검색하고, 발견되면 그 중심을 클릭합니다.
    """
    # Import click locally to avoid circular import if action.py imports anything from image.py
    from .action import click
    match = find_image(template_path, region, threshold)
    if match:
        click(*match.center)
        return True
    return False
