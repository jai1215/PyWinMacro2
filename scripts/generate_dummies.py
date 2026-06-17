import os
import cv2
import numpy as np

def main():
    templates_dir = "templates"
    os.makedirs(templates_dir, exist_ok=True)
    
    # 1. 'ok_button.png' 생성 (녹색 버튼 위에 흰색 'OK' 텍스트)
    ok_btn = np.zeros((40, 100, 3), dtype=np.uint8)
    ok_btn[:, :] = [50, 180, 50]  # 녹색 (BGR)
    cv2.putText(ok_btn, "OK", (35, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(os.path.join(templates_dir, "ok_button.png"), ok_btn)
    
    # 2. 'start_button.png' 생성 (파란색 버튼 위에 흰색 'START' 텍스트)
    start_btn = np.zeros((45, 120, 3), dtype=np.uint8)
    start_btn[:, :] = [200, 100, 20]  # 파란색 (BGR)
    cv2.putText(start_btn, "START", (25, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(os.path.join(templates_dir, "start_button.png"), start_btn)

    # 3. 'confirm.png' 생성 (빨간색 버튼 위에 흰색 'CONFIRM' 텍스트)
    confirm_btn = np.zeros((45, 120, 3), dtype=np.uint8)
    confirm_btn[:, :] = [30, 30, 200]  # 빨간색 (BGR)
    cv2.putText(confirm_btn, "CONFIRM", (15, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(os.path.join(templates_dir, "confirm.png"), confirm_btn)
    
    print("Generated dummy template images in templates/ directory successfully:")
    print("  - templates/ok_button.png")
    print("  - templates/start_button.png")
    print("  - templates/confirm.png")

if __name__ == "__main__":
    main()
