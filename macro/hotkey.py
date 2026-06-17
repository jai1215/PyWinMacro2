import threading
import time
from pynput import keyboard

# 전역 프로그램 종료 동기화용 이벤트
exit_event = threading.Event()

def register_hotkeys(runner, macro_func, interval: float = 0.1) -> keyboard.Listener:
    """
    runner 객체에 대해 시작/정지/일시정지 hotkey를 등록한다.
    F8  : 시작 / 재개 (Start / Resume)
    F9  : 일시정지 (Pause)
    F10 : 정지 (Stop)
    ESC : 프로그램 종료 시그널 송신 및 단축키 감지 리스너 종료
    """
    def on_press(key):
        try:
            if key == keyboard.Key.f8:
                if not runner.running:
                    runner.start(macro_func, interval)
                elif runner.paused:
                    runner.resume()
            elif key == keyboard.Key.f9:
                runner.pause()
            elif key == keyboard.Key.f10:
                runner.stop()
            elif key == keyboard.Key.esc:
                runner.stop()
                print("\n[Hotkey] ESC pressed. Shutting down...")
                exit_event.set()
                return False  # 리스너 스레드 종료
        except Exception as e:
            print(f"\n[Hotkey Error] {e}")

    listener = keyboard.Listener(on_press=on_press)
    listener.start()
    return listener

def wait_for_exit_key(key: str = "esc"):
    """
    특정 키가 눌릴 때까지 대기합니다.
    """
    print(f"\nProgram running. Press global '{key.upper()}' to exit.")
    
    # 만약 register_hotkeys가 호출되어 exit_event를 사용할 경우와
    # 그렇지 않은 독립적인 대기 상황 모두를 대처합니다.
    local_exit = threading.Event()

    def on_press(k):
        try:
            target_key = key.lower()
            if k == keyboard.Key.esc and target_key == "esc":
                local_exit.set()
                return False
            elif hasattr(k, 'name') and k.name == target_key:
                local_exit.set()
                return False
            elif hasattr(k, 'char') and k.char == target_key:
                local_exit.set()
                return False
        except Exception:
            pass

    # 독립 리스너 가동
    listener = keyboard.Listener(on_press=on_press)
    listener.start()

    # global exit_event 혹은 local_exit가 True가 될 때까지 대기
    try:
        while not exit_event.is_set() and not local_exit.is_set():
            time.sleep(0.05)
    except KeyboardInterrupt:
        print("\nProgram interrupted.")
    finally:
        listener.stop()
