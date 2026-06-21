import cv2
import numpy as np
import os
import mss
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

def find_image(template_path: str, region: tuple = None, threshold: float = 0.9, return_best_match: bool = False, save_similarity_map_path: str = None) -> MatchResult:
    """
    화면에서 template_path 이미지와 유사한 영역을 찾습니다.
    
    template_path: 찾을 이미지 파일 경로
    region: 탐색할 화면 영역 (x, y, w, h). None이면 전체 화면에서 탐색합니다.
    threshold: 유사도 기준값 (0.0 ~ 1.0)
    return_best_match: True 이면 유사도가 임계값(threshold)보다 낮아도 최고 유사도를 가진 결과를 반환합니다.
    save_similarity_map_path: 전체 화면에 대한 유사도 맵(히트맵)을 저장할 파일 경로
    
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
        # Query virtual desktop offset via mss
        try:
            with mss.mss() as sct:
                offset_x = sct.monitors[0]["left"]
                offset_y = sct.monitors[0]["top"]
        except Exception:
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

    # 유사도 맵(히트맵) 생성 및 저장 요청 시 수행
    if save_similarity_map_path:
        try:
            # 0.0 ~ 1.0 범위로 정규화 (음수 값은 제외)
            norm_res = np.clip(res, 0, 1.0)
            # 0~255 범위의 uint8로 변환
            heatmap_gray = (norm_res * 255).astype(np.uint8)
            # 화면 크기에 맞게 리사이즈
            heatmap_resized = cv2.resize(heatmap_gray, (screen_img.shape[1], screen_img.shape[0]))
            # JET 컬러맵 적용 (유사도가 높을수록 붉은색, 낮을수록 푸른색)
            heatmap_color = cv2.applyColorMap(heatmap_resized, cv2.COLORMAP_JET)
            # 원본 화면과 50% 투명도로 병합
            blended = cv2.addWeighted(screen_img, 0.5, heatmap_color, 0.5, 0)
            
            # 저장 경로 디렉토리 생성 및 파일 저장
            os.makedirs(os.path.dirname(os.path.abspath(save_similarity_map_path)), exist_ok=True)
            cv2.imwrite(save_similarity_map_path, blended)
        except Exception as e:
            print(f"[Image] Failed to generate similarity map: {e}")

    if return_best_match or max_val >= threshold:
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
