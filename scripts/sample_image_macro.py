import sys
import os

# macro 패키지를 임포트할 수 있도록 상위 디렉토리를 sys.path에 추가합니다.
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from macro import find_image, click, wait, run_loop

def loop():
    # 'templates/ok_button.png' 파일이 화면의 지정 영역 내에서 매칭(유사도 0.88 이상)되는지 찾습니다.
    # 만약 화면 전체에서 찾고 싶다면 region=None으로 설정하면 됩니다.
    template_path = os.path.join("templates", "ok_button.png")
    
    # 템플릿 이미지가 존재할 때만 이미지 매크로를 기동합니다.
    if not os.path.exists(template_path):
        print(f"Warning: Template '{template_path}' not found. Please create it first.")
        wait(2.0)
        return

    match = find_image(
        template_path=template_path,
        region=(800, 500, 400, 300),
        threshold=0.88
    )

    if match:
        print(f"Image found! Coordinates: ({match.x}, {match.y}), Score: {match.score:.2f}")
        print(f"Clicking center at: {match.center}")
        click(*match.center)
        wait(0.5)

if __name__ == "__main__":
    run_loop(loop, interval=0.1)
