import sys
import os
from macro import MacroRunner, register_hotkeys, wait_for_exit_key, get_mouse_position, get_pixel_color

def demo_macro_task():
    """
    F8 단축키로 시작되면 백그라운드 스레드에서 반복해서 실행되는 데모 매크로 루틴입니다.
    현재 마우스 아래의 좌표와 RGB 값을 출력합니다.
    """
    x, y = get_mouse_position()
    try:
        r, g, b = get_pixel_color(x, y)
        print(f"[매크로 실행 중] 마우스 위치: ({x:4d}, {y:4d}) | RGB: ({r:3d}, {g:3d}, {b:3d})")
    except Exception:
        print(f"[매크로 실행 중] 마우스 위치: ({x:4d}, {y:4d}) | (화면 경계 밖)")

def main():
    print("=" * 60)
    print("  Python3 Windows 화면 인식 매크로 프레임워크 (MVP)")
    print("=" * 60)
    print(" [단축키 사용 가이드]")
    print("  F8  : 매크로 시작 및 재개 (Start / Resume)")
    print("  F9  : 매크로 일시정지 (Pause)")
    print("  F10 : 매크로 정지 (Stop)")
    print("  ESC : 프로그램 종료 (Exit)")
    print("=" * 60)
    
    # 1. 매크로 상태 제어 러너 객체 생성
    runner = MacroRunner()
    
    # 2. 전역 핫키 리스너 등록 (데모 루틴을 0.5초 주기로 구동하도록 등록)
    listener = register_hotkeys(runner, demo_macro_task, interval=0.5)
    
    # 3. ESC 단축키가 감지되어 종료 이벤트가 올 때까지 메인 스레드 대기
    wait_for_exit_key("esc")
    
    print("매크로 프로그램이 완전히 안전하게 종료되었습니다.")

if __name__ == "__main__":
    main()
