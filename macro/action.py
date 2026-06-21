import pyautogui
import pyperclip
import time

# PyAutoGUI 안전장치 활성화: 마우스를 화면 네 모서리(0,0 등)로 가져가면
# pyautogui.FailSafeException 예외가 발생하며 매크로가 강제 종료됩니다.
pyautogui.FAILSAFE = True

def move_to(x: int, y: int, duration: float = 0):
    """
    마우스를 특정 좌표로 이동합니다.
    """
    pyautogui.moveTo(x, y, duration=duration)

def click(x: int = None, y: int = None, button: str = "left"):
    """
    특정 좌표를 클릭합니다.
    x, y가 None이면 현재 마우스 위치를 클릭합니다.
    """
    pyautogui.click(x=x, y=y, button=button)

def double_click(x: int = None, y: int = None):
    """
    특정 좌표를 더블클릭합니다.
    """
    pyautogui.doubleClick(x=x, y=y)

def right_click(x: int = None, y: int = None):
    """
    특정 좌표를 우클릭합니다.
    """
    pyautogui.rightClick(x=x, y=y)

def drag_to(x: int, y: int, duration: float = 0.2):
    """
    현재 위치에서 특정 좌표까지 드래그합니다.
    """
    pyautogui.dragTo(x, y, duration=duration)

def press(key: str):
    """
    키 하나를 입력합니다.
    예: press("enter"), press("tab"), press("esc")
    """
    pyautogui.press(key)

def hotkey(*keys):
    """
    조합키를 입력합니다.
    예: hotkey("ctrl", "c")
    """
    pyautogui.hotkey(*keys)

def type_text(text: str, interval: float = 0.02):
    """
    영문 중심의 텍스트를 입력합니다.
    """
    pyautogui.write(text, interval=interval)

def paste_text(text: str):
    """
    클립보드를 사용하여 텍스트를 붙여넣습니다.
    한글 등 유니코드 입력에 기본 사용됩니다.
    """
    pyperclip.copy(text)
    pyautogui.hotkey("ctrl", "v")
    # OS 클립보드 버퍼와 대상 입력 포커스 간의 타이밍 보정을 위해 미세 대기
    time.sleep(0.05)

def wait(sec: float):
    """
    sec초 동안 대기합니다.
    """
    time.sleep(sec)

def scroll(clicks: int):
    """
    마우스 휠을 스크롤합니다. clicks가 양수이면 위로, 음수이면 아래로 스크롤합니다.
    """
    pyautogui.scroll(clicks)
