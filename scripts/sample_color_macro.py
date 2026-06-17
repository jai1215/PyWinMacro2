import sys
import os

# macro 패키지를 임포트할 수 있도록 상위 디렉토리를 sys.path에 추가합니다.
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from macro import color_near, click, wait, run_loop

def loop():
    # 예시 좌표 (1200, 700)의 색상이 목표 빨간색 계열(230, 40, 40)과 오차 30 이내로 유사하면 클릭합니다.
    target_x, target_y = 1200, 700
    target_rgb = (230, 40, 40)
    
    if color_near(target_x, target_y, target=target_rgb, tolerance=30):
        print(f"Color matched at ({target_x}, {target_y})! Clicking...")
        click(target_x, target_y)
        wait(0.3)
    else:
        # 감시 로그 출력 (과도한 출력을 막기 위해 디버그용으로만 확인 가능)
        pass

if __name__ == "__main__":
    # 0.1초 간격으로 loop 함수를 무한 반복 실행합니다.
    run_loop(loop, interval=0.1)
