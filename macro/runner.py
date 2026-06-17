import time
import traceback
import threading

def run(macro_func):
    """
    macro_func를 한 번 실행합니다.
    """
    print("Running macro...")
    try:
        macro_func()
    except KeyboardInterrupt:
        print("\nMacro terminated by user (Ctrl+C).")
    except Exception as e:
        print(f"\nMacro Exception: {e}")
        traceback.print_exc()

def run_loop(macro_func, interval: float = 0.1):
    """
    macro_func를 반복 실행합니다.
    interval 간격으로 반복합니다.
    """
    print("Running macro loop. Press Ctrl+C to exit.")
    try:
        while True:
            macro_func()
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nMacro loop stopped by user (Ctrl+C).")
    except Exception as e:
        print(f"\nMacro loop Exception: {e}")
        traceback.print_exc()

class MacroRunner:
    """
    매크로 실행 상태를 백그라운드 스레드에서 관리하는 클래스입니다.
    """
    def __init__(self):
        self.running = False
        self.paused = False
        self._stop_event = threading.Event()
        self.thread = None

    def start(self, macro_func, interval: float = 0.1):
        """
        매크로 반복 실행을 시작합니다.
        """
        if self.running:
            print("Macro is already running.")
            return

        self.running = True
        self.paused = False
        self._stop_event.clear()

        def loop_wrapper():
            print("Macro runner thread started.")
            try:
                while not self._stop_event.is_set():
                    if self.paused:
                        time.sleep(0.05)
                        continue
                    
                    try:
                        macro_func()
                    except Exception as e:
                        print(f"\nException in macro loop: {e}")
                        traceback.print_exc()
                        break
                    
                    time.sleep(interval)
            finally:
                self.running = False
                self.paused = False
                print("Macro runner thread stopped.")

        self.thread = threading.Thread(target=loop_wrapper, daemon=True)
        self.thread.start()

    def stop(self):
        """
        매크로를 중지합니다.
        """
        if not self.running:
            return
        print("Stopping macro...")
        self._stop_event.set()
        if self.thread:
            self.thread.join(timeout=1.0)
        self.running = False
        self.paused = False

    def pause(self):
        """
        매크로를 일시정지합니다.
        """
        if self.running and not self.paused:
            self.paused = True
            print("Macro paused.")

    def resume(self):
        """
        매크로를 재개합니다.
        """
        if self.running and self.paused:
            self.paused = False
            print("Macro resumed.")
