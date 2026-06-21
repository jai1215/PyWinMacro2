import os
import json
from PySide6.QtWidgets import QPlainTextEdit, QWidget
from PySide6.QtCore import Qt, QRect, QSize, QRegularExpression
from PySide6.QtGui import QPainter, QColor, QFont, QSyntaxHighlighter, QTextCharFormat

class LineNumberArea(QWidget):
    """
    CodeEditor 좌측에 위치하여 줄번호와 실행 녹색 화살표(▶)를 그리는 영역 위젯입니다.
    """
    def __init__(self, editor):
        super().__init__(editor)
        self.codeEditor = editor

    def sizeHint(self):
        return QSize(self.codeEditor.lineNumberAreaWidth(), 0)

    def paintEvent(self, event):
        self.codeEditor.lineNumberAreaPaintEvent(event)


class MacroSyntaxHighlighter(QSyntaxHighlighter):
    """
    매크로 스크립트의 문법 강조를 담당하는 하이라이터입니다.
    - 주석: 초록색 (#6A9955)
    - 지정 함수/키워드: 파란색 (#569CD6)
    - 숫자: 연초록색 (#B5CEA8)
    - find() 내부 템플릿 변수: 존재 시 빨간색 (#F44336) / 미존재 시 황색 (#D19A66) (실시간 린터 기능)
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.highlighting_rules = []

        # 1. 주석 강조 규정 (# 또는 //)
        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor("#6A9955"))
        self.highlighting_rules.append((QRegularExpression(r"#.*"), comment_format))
        self.highlighting_rules.append((QRegularExpression(r"//.*"), comment_format))

        # 2. 키워드 및 지정 함수 강조 규정
        keyword_format = QTextCharFormat()
        keyword_format.setForeground(QColor("#569CD6"))
        keyword_format.setFontWeight(QFont.Weight.Bold)
        keywords = ["find", "click", "double_click", "right_click", "scroll", "sleep", "key", "for", "in", "while", "True", "break", "if", "exists"]
        for word in keywords:
            pattern = QRegularExpression(rf"\b{word}\b")
            self.highlighting_rules.append((pattern, keyword_format))

        # 3. 숫자 강조 규정 (정수/실수)
        number_format = QTextCharFormat()
        number_format.setForeground(QColor("#B5CEA8"))
        self.highlighting_rules.append((QRegularExpression(r"\b\d+(?:\.\d+)?\b"), number_format))

    def highlightBlock(self, text):
        # 일반 문법 강조 규칙 적용
        for pattern, format in self.highlighting_rules:
            expression = QRegularExpression(pattern)
            iterator = expression.globalMatch(text)
            while iterator.hasNext():
                match = iterator.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), format)

        # 4. (find|exists)(템플릿명, [영역명]) 내부의 변수 실시간 매칭 하이라이트 (추가 요건: 존재 여부에 따른 빨간색/파란색 분류)
        find_expr = QRegularExpression(r"(?:find|exists)\(\s*(\w+)\s*(?:,\s*(\w+)\s*)?\)")
        iterator = find_expr.globalMatch(text)
        
        # regions.json 파일이 있으면 읽어서 사용
        regions_dict = {}
        regions_path = os.path.join("templates", "regions.json")
        if os.path.exists(regions_path):
            try:
                with open(regions_path, "r", encoding="utf-8") as f:
                    regions_dict = json.load(f)
            except Exception:
                pass

        while iterator.hasNext():
            match = iterator.next()
            # 템플릿명 하이라이트
            start_t = match.capturedStart(1)
            length_t = match.capturedLength(1)
            temp_name = match.captured(1)

            temp_format = QTextCharFormat()
            template_path = os.path.join("templates", f"{temp_name}.png")
            if os.path.exists(template_path):
                temp_format.setForeground(QColor("#F44336"))  # Bold Red
                temp_format.setFontWeight(QFont.Weight.Bold)
            else:
                temp_format.setForeground(QColor("#D19A66"))  # Light Orange / Warn
                temp_format.setFontItalic(True)
            self.setFormat(start_t, length_t, temp_format)
            
            # 영역명 하이라이트
            if match.capturedLength(2) > 0:
                start_r = match.capturedStart(2)
                length_r = match.capturedLength(2)
                region_name = match.captured(2)
                
                region_format = QTextCharFormat()
                if region_name in regions_dict:
                    region_format.setForeground(QColor("#569CD6"))  # Bold Blue
                    region_format.setFontWeight(QFont.Weight.Bold)
                else:
                    region_format.setForeground(QColor("#D19A66"))  # Light Orange / Warn
                    region_format.setFontItalic(True)
                self.setFormat(start_r, length_r, region_format)


class CodeEditor(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.lineNumberArea = LineNumberArea(self)
        self.executing_line_num = -1  # 현재 실행 중인 코드 라인 번호 (0-indexed)

        # 줄 수의 변경 및 스크롤 이벤트 발생 시 마진 영역을 업데이트하도록 연결
        self.blockCountChanged.connect(self.updateLineNumberAreaWidth)
        self.updateRequest.connect(self.updateLineNumberArea)
        
        self.updateLineNumberAreaWidth(0)

        # 에디터 기본 폰트를 고정폭(Consolas)으로 설정
        font = QFont("Consolas", 12)
        self.setFont(font)

        # 문법 하이라이터 장착
        self.highlighter = MacroSyntaxHighlighter(self.document())

    def set_executing_line(self, line_num: int):
        """
        현재 백그라운드 스레드에서 실행 중인 라인 번호를 지정하고 갱신 드로잉합니다.
        line_num이 -1 이면 화살표를 표시하지 않습니다.
        """
        self.executing_line_num = line_num
        self.lineNumberArea.update()
        self.viewport().update()

    def lineNumberAreaWidth(self) -> int:
        """줄 수 자릿수에 따른 마진 폭 계산"""
        digits = 1
        max_val = max(1, self.blockCount())
        while max_val >= 10:
            max_val /= 10
            digits += 1
        
        # 줄번호와 화살표(▶) 그릴 공간 확보 (글자폭 기반)
        space = 28 + self.fontMetrics().horizontalAdvance('9') * digits
        return space

    def updateLineNumberAreaWidth(self, _):
        self.setViewportMargins(self.lineNumberAreaWidth(), 0, 0, 0)

    def updateLineNumberArea(self, rect, dy):
        if dy:
            self.lineNumberArea.scroll(0, dy)
        else:
            self.lineNumberArea.update(0, rect.y(), self.lineNumberArea.width(), rect.height())

        if rect.contains(self.viewport().rect()):
            self.updateLineNumberAreaWidth(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self.lineNumberArea.setGeometry(
            QRect(cr.left(), cr.top(), self.lineNumberAreaWidth(), cr.height())
        )

    def lineNumberAreaPaintEvent(self, event):
        painter = QPainter(self.lineNumberArea)
        # 줄번호 영역 배경을 약간 더 어두운 다크 그레이(#151515)로 채움
        painter.fillRect(event.rect(), QColor("#151515"))

        block = self.firstVisibleBlock()
        blockNumber = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                number_str = str(blockNumber + 1)
                
                # 현재 실행 중인 라인이면 줄번호를 밝은 녹색으로 하고 화살표(▶)를 표시
                if blockNumber == self.executing_line_num:
                    # 1. 녹색 화살표 그리기
                    painter.setPen(QColor("#98C379"))  # VS Code Green
                    painter.setFont(self.font())
                    painter.drawText(
                        4, top, 
                        self.lineNumberArea.width() - 4, 
                        self.fontMetrics().height(), 
                        Qt.AlignmentFlag.AlignLeft, "▶"
                    )
                    
                    # 2. 줄번호도 녹색으로 우측 정렬
                    painter.drawText(
                        14, top, 
                        self.lineNumberArea.width() - 18, 
                        self.fontMetrics().height(), 
                        Qt.AlignmentFlag.AlignRight, number_str
                    )
                else:
                    # 일반 줄번호는 비활성 회색(#6A737D)으로 우측 정렬
                    painter.setPen(QColor("#6A737D"))
                    painter.setFont(self.font())
                    painter.drawText(
                        14, top, 
                        self.lineNumberArea.width() - 18, 
                        self.fontMetrics().height(), 
                        Qt.AlignmentFlag.AlignRight, number_str
                    )

            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            blockNumber += 1
