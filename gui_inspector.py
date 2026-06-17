import sys
import os

# PySide6와 pyautogui가 동시에 DPI 조정을 설정하려 할 때 발생하는 무해한 경고 메시지 비활성화
os.environ["QT_LOGGING_RULES"] = "qt.qpa.window=false"

from PySide6.QtWidgets import QApplication
from macro.gui import InspectorWindow

def main():
    # PySide6 애플리케이션 초기화
    app = QApplication(sys.argv)
    
    # 메인 인스펙터 윈도우 인스턴스 생성 및 표시
    window = InspectorWindow()
    window.show()
    
    # Qt 이벤트 루프 실행
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
