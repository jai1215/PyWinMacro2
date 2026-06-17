from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtCore import Qt, QRect, Signal
from PySide6.QtGui import QPainter, QColor, QPen, QPixmap

class RegionSelectOverlay(QWidget):
    # 영역 선택 완료 시 (x, y, w, h) 좌표를 발송하는 시그널
    region_selected = Signal(int, int, int, int)
    
    def __init__(self, background_pixmap: QPixmap):
        super().__init__()
        self.bg_pixmap = background_pixmap
        
        # 테두리 없고, 항상 위에 위치하며, 작업 표시줄에 아이콘이 안 생기도록 툴 창 속성 세팅
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | 
            Qt.WindowType.WindowStaysOnTopHint | 
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        # 다중 모니터 환경에서도 전체 화면을 감싸도록 가상 데스크톱 지오메트리 획득
        screen_geometry = QApplication.primaryScreen().virtualGeometry()
        self.setGeometry(screen_geometry)
        
        # 마우스 커서를 정밀한 십자형으로 세팅
        self.setCursor(Qt.CursorShape.CrossCursor)
        
        self.start_pos = None
        self.end_pos = None
        self.is_dragging = False

    def paintEvent(self, event):
        painter = QPainter(self)
        
        # 1. 동결된 전체화면 스냅샷을 배경으로 그립니다.
        painter.drawPixmap(self.rect(), self.bg_pixmap)
        
        # 2. 그 위에 반투명한 검은색(#000000, 알파 120)을 덮어 화면을 어둡게 만듭니다.
        painter.fillRect(self.rect(), QColor(0, 0, 0, 120))
        
        if self.start_pos and self.end_pos:
            rect = QRect(self.start_pos, self.end_pos).normalized()
            
            # 3. 드래그 중인 사각형 영역에는 동결 이미지 원본(어두워지지 않은 부분)을 다시 그립니다.
            # drawPixmap(대상_영역, 원본_픽스맵, 원본_소스_영역)
            painter.drawPixmap(rect, self.bg_pixmap, rect)
            
            # 4. 선택된 영역 주변에 Modern Blue 테두리를 그립니다.
            pen = QPen(QColor(0, 122, 204), 2, Qt.PenStyle.SolidLine)
            painter.setPen(pen)
            painter.drawRect(rect)
            
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.start_pos = event.position().toPoint()
            self.end_pos = self.start_pos
            self.is_dragging = True
            self.update()
            
    def mouseMoveEvent(self, event):
        if self.is_dragging:
            self.end_pos = event.position().toPoint()
            self.update()
            
    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.is_dragging:
            self.is_dragging = False
            rect = QRect(self.start_pos, self.end_pos).normalized()
            self.close()
            # 선택 완료된 좌표 발송
            if rect.width() > 0 and rect.height() > 0:
                self.region_selected.emit(rect.x(), rect.y(), rect.width(), rect.height())

    def keyPressEvent(self, event):
        # ESC 키 입력 시 캡처를 중단하고 창을 닫습니다.
        if event.key() == Qt.Key.Key_Escape:
            self.close()
