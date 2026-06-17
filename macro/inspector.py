import pyautogui
import time
import sys
from .screen import screenshot_region, save_region

def get_mouse_position() -> tuple:
    """
    현재 마우스 좌표를 반환합니다.
    return: (x, y)
    """
    x, y = pyautogui.position()
    return int(x), int(y)

def get_pixel_color(x: int, y: int) -> tuple:
    """
    특정 좌표의 RGB 색상을 반환합니다.
    return: (r, g, b)
    """
    img = screenshot_region(x, y, 1, 1)
    # img is BGR ndarray of shape (1, 1, 3)
    b, g, r = img[0, 0]
    return int(r), int(g), int(b)

def watch_mouse(interval: float = 0.05):
    """
    현재 마우스 좌표와 픽셀 색상을 실시간으로 출력합니다.
    Ctrl+C로 종료합니다.
    """
    print("Mouse watcher started. Press Ctrl+C to exit.")
    try:
        while True:
            x, y = get_mouse_position()
            try:
                r, g, b = get_pixel_color(x, y)
                color_str = f"({r:3d}, {g:3d}, {b:3d})"
            except Exception:
                color_str = "(Out of bounds)"
            
            sys.stdout.write(f"\rx={x:4d}, y={y:4d}, rgb={color_str}")
            sys.stdout.flush()
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nStopped watching mouse.")

def capture_region_around_mouse(w: int, h: int, save_path: str):
    """
    현재 마우스 위치를 중심으로 특정 크기의 영역을 캡처하여 저장합니다.
    """
    x, y = get_mouse_position()
    left = x - w // 2
    top = y - h // 2
    save_region(left, top, w, h, save_path)
    print(f"Region captured and saved: center=({x}, {y}), size={w}x{h}, path='{save_path}'")
