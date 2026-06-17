import sys
import os

# macro 패키지를 임포트할 수 있도록 상위 디렉토리를 sys.path에 추가합니다.
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from macro import color_near, find_image, click, paste_text, press, wait, run_loop

def loop():
    # 1. 특정 좌표(1000, 500)의 색상이 빨간색(255, 0, 0)과 유사한지 확인 (허용오차 40)
    if color_near(1000, 500, (255, 0, 0), tolerance=40):
        print("Color condition met. Looking for confirm button...")
        
        # 2. 지정 영역에서 confirm.png 버튼을 찾습니다.
        template_path = os.path.join("templates", "confirm.png")
        if os.path.exists(template_path):
            button = find_image(template_path, region=(700, 400, 500, 300))
            
            if button:
                print(f"Confirm button found at {button.center}. Clicking, typing text and hitting Enter.")
                click(*button.center)
                paste_text("확인했습니다.")
                press("enter")
                wait(1.0)
        else:
            print(f"Confirm template file '{template_path}' does not exist.")
            wait(2.0)
            
    wait(0.1)

if __name__ == "__main__":
    run_loop(loop)
