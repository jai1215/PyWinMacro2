import os
import shutil
import time
import re
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QGroupBox, QLabel, QPushButton, QFileDialog, QDoubleSpinBox, QMessageBox,
    QListWidget, QListWidgetItem, QInputDialog, QPlainTextEdit, QTabWidget, QTextEdit
)
from PySide6.QtCore import Qt, QTimer, QRect, QPoint, QSize, QThread, Signal
from PySide6.QtGui import QPainter, QColor, QPen, QCursor, QGuiApplication, QPixmap, QIcon, QTextCursor, QTextFormat

from .overlay import RegionSelectOverlay
from .code_editor import CodeEditor
from ..image import find_image

class MatchHighlightWidget(QWidget):
    """
    화면 상에서 매치된 영역에 실시간으로 초록색 테두리를 그려서
    매칭이 정확히 되었는지 시각적으로 알려주는 Borderless 투명 창입니다.
    """
    def __init__(self, x: int, y: int, w: int, h: int):
        super().__init__()
        # 테두리 없고 최상위 유지, 마우스 포커스를 빼앗지 않는 속성 부여
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | 
            Qt.WindowType.WindowStaysOnTopHint | 
            Qt.WindowType.Tool | 
            Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        # 초록색 테두리 두께 감안하여 약간 넓게 위치 설정
        self.setGeometry(x - 4, y - 4, w + 8, h + 8)

    def paintEvent(self, event):
        painter = QPainter(self)
        # 두께 4px짜리 쨍한 초록색 테두리 그리기
        pen = QPen(QColor(0, 255, 0), 4, Qt.PenStyle.SolidLine)
        painter.setPen(pen)
        painter.drawRect(2, 2, self.width() - 4, self.height() - 4)


class MacroScriptWorker(QThread):
    """
    들여쓰기(Indentation) 기반 블록과 루프 제어 스택을 지원하며, 
    QThread 상에서 매크로 명령어 해석기를 구동하는 백그라운드 워커 스레드입니다.
    """
    sig_log = Signal(str)
    sig_line = Signal(int)
    sig_highlight = Signal(int, int, int, int)
    sig_finished = Signal(str)

    def __init__(self, script_text: str):
        super().__init__()
        self.script_text = script_text
        self.stop_requested = False
        self.variables = {}

    def run(self):
        raw_lines = self.script_text.splitlines()
        instructions = []

        # 1. 원본 소스 라인 분석 및 들여쓰기 깊이 계산
        for idx, line in enumerate(raw_lines):
            stripped_line = line.strip()
            
            # 주석 제거 후 유효 텍스트 추출
            clean_text = stripped_line.split('#')[0].split('//')[0].strip()
            
            # 들여쓰기 공백 개수 세기 (탭은 공백 4개로 계산)
            indent = 0
            for char in line:
                if char == ' ':
                    indent += 1
                elif char == '\t':
                    indent += 4
                else:
                    break
            
            instructions.append({
                'original_line_num': idx,
                'raw_text': stripped_line,
                'clean_text': clean_text,
                'indent_level': indent,
                'block_end': idx  # 기본적으로 자기 자신
            })

        # 2. 콜론(:) 헤더 라인에 대응되는 루프 블록 끝 범위(block_end) 계산
        for i in range(len(instructions)):
            inst = instructions[i]
            if inst['clean_text'].endswith(':'):
                block_end = i
                for j in range(i + 1, len(instructions)):
                    # 유효 코드가 없는 라인은 무시
                    if not instructions[j]['clean_text']:
                        # 단, 블록 내부에 있는 임시 줄이면 블록 끝 범위에 포함
                        if j < len(instructions) - 1 and instructions[j+1]['indent_level'] > inst['indent_level']:
                            block_end = j
                        continue
                    # 헤더보다 들여쓰기가 깊은 줄들을 블록으로 통합
                    if instructions[j]['indent_level'] > inst['indent_level']:
                        block_end = j
                    else:
                        break
                inst['block_end'] = block_end

        # 3. 가상 인스트럭션 포인터(IP) 및 루프 스택 루프 구동
        ip = 0
        loop_stack = []
        self.variables = {}
        self.stop_requested = False
        
        self.sig_log.emit("=" * 45 + "\n⚡ 매크로 스크립트 실행 시작...\n" + "=" * 45)

        while (ip < len(instructions) or loop_stack) and not self.stop_requested:
            # 현재 IP가 실행 완료하여 루프 범위(block_end)를 벗어났는지 지속 검사하여 루프 백 수행
            while loop_stack and ip > loop_stack[-1]['block_end']:
                loop = loop_stack[-1]
                if loop['type'] == 'while':
                    # while True 이므로 다시 블록 시작 지점으로 이동
                    ip = loop['block_start']
                    break
                elif loop['type'] == 'for':
                    loop['current'] += 1
                    if loop['current'] < loop['count']:
                        # 루프 변수 갱신
                        if loop['var']:
                            self.variables[loop['var']] = loop['current']
                        ip = loop['block_start']
                        break
                    else:
                        # 지정 횟수 반복 종료 시 스택 팝
                        loop_stack.pop()

            if ip >= len(instructions):
                break

            inst = instructions[ip]
            line_text = inst['clean_text']

            # 실행할 명령어가 없는 라인은 통과
            if not line_text:
                ip += 1
                continue

            # GUI에 실행 화살표 렌더링 신호 발송 및 로그 출력
            self.sig_line.emit(inst['original_line_num'])
            self.sig_log.emit(f"📍 라인 {inst['original_line_num']+1}: {line_text}")

            try:
                # [제어문 해석부]
                # A. for 변수 in 횟수: (예: for i in 10:)
                for_match = re.match(r"^for\s+(\w+)\s+in\s+(\d+)\s*:$", line_text)
                if for_match:
                    var_name = for_match.group(1)
                    count = int(for_match.group(2))
                    block_start = ip + 1
                    block_end = inst['block_end']

                    if block_end < block_start:
                        # 내부 실행문이 없으면 바로 건너뜀
                        ip = block_end + 1
                        continue

                    self.variables[var_name] = 0
                    loop_stack.append({
                        'type': 'for',
                        'header_ip': ip,
                        'block_start': block_start,
                        'block_end': block_end,
                        'var': var_name,
                        'count': count,
                        'current': 0
                    })
                    ip = block_start
                    continue

                # B. while True:
                while_match = re.match(r"^while\s+True\s*:$", line_text)
                if while_match:
                    block_start = ip + 1
                    block_end = inst['block_end']

                    if block_end < block_start:
                        ip = block_end + 1
                        continue

                    loop_stack.append({
                        'type': 'while',
                        'header_ip': ip,
                        'block_start': block_start,
                        'block_end': block_end
                    })
                    ip = block_start
                    continue

                # C. break
                if line_text == "break":
                    if not loop_stack:
                        raise SyntaxError("break문은 반복문(for/while) 외부에서 사용할 수 없습니다.")
                    # 가장 최신 루프를 스택에서 파괴하고 루프 종료 바깥 줄로 점프
                    loop = loop_stack.pop()
                    ip = loop['block_end'] + 1
                    continue

                # [일반 액션 명령어 해석부]
                self.execute_line(line_text)
                ip += 1

            except Exception as e:
                self.sig_log.emit(f"❌ 에러 발생 (라인 {inst['original_line_num']+1}): {e}")
                self.sig_finished.emit("error")
                return

        self.sig_log.emit("\n✅ 모든 매크로 스크립트가 성공적으로 완료되었습니다.")
        self.sig_finished.emit("done")

    def execute_line(self, line: str):
        # 1. 변수 대입형 find 구문: pos = find(템플릿명)
        find_match = re.match(r"^(\w+)\s*=\s*find\((\w+)\)$", line)
        if find_match:
            var_name = find_match.group(1)
            temp_name = find_match.group(2)
            template_path = os.path.join("templates", f"{temp_name}.png")

            if not os.path.exists(template_path):
                raise FileNotFoundError(f"템플릿 '{temp_name}' 이미지 파일이 존재하지 않습니다.")

            self.sig_log.emit(f"  -> '{temp_name}' 템플릿 화면 검색 중...")
            
            while not self.stop_requested:
                match = find_image(template_path, region=None, threshold=0.85)
                if match:
                    self.variables[var_name] = match
                    self.sig_log.emit(f"  -> [발견] 위치: X={match.x}, Y={match.y} | 유사도: {match.score:.3f}")
                    self.sig_highlight.emit(match.x, match.y, match.w, match.h)
                    break
                
                # 중단 요청 반응을 위한 100ms 분할 대기
                for _ in range(2):
                    if self.stop_requested:
                        return
                    self.msleep(100)
            return

        # 2. 클릭 구문: click(pos)
        click_var_match = re.match(r"^click\((\w+)\)$", line)
        if click_var_match:
            var_name = click_var_match.group(1)
            if var_name not in self.variables:
                raise NameError(f"변수 '{var_name}'가 정의되지 않았거나 템플릿 탐색(find)이 수행되지 않았습니다.")
            
            match = self.variables[var_name]
            self.sig_log.emit(f"  -> 클릭 수행: {match.center} (템플릿 중심점)")
            
            from ..action import click
            click(*match.center)
            return

        # 3. 고정 좌표 클릭 구문: click(X, Y)
        click_coords_match = re.match(r"^click\((\d+)\s*,\s*(\d+)\)$", line)
        if click_coords_match:
            cx = int(click_coords_match.group(1))
            cy = int(click_coords_match.group(2))
            self.sig_log.emit(f"  -> 좌표 클릭 수행: ({cx}, {cy})")
            
            from ..action import click
            click(cx, cy)
            return

        # 4. 정지 구문: sleep(초)
        sleep_match = re.match(r"^sleep\((\d+(?:\.\d+)?)\)$", line)
        if sleep_match:
            sec = float(sleep_match.group(1))
            self.sig_log.emit(f"  -> {sec}초 대기 실행 중...")
            
            total_ms = int(sec * 1000)
            elapsed_ms = 0
            while elapsed_ms < total_ms:
                if self.stop_requested:
                    return
                self.msleep(100)
                elapsed_ms += 100
            return

        raise SyntaxError(f"해석할 수 없는 명령문 구문 오류: '{line}'")


class InspectorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Screen Macro - GUI Inspector & Template Manager")
        self.resize(920, 600)  # 명령어 레퍼런스 가이드 상시 노출을 위해 가로폭 확장
        
        # 기본 변수 초기화
        self.captured_region = None       # (x, y, w, h)
        self.full_screen_pixmap = None    # 캡처 개시 시점 동결 전체화면 스냅샷
        self.captured_pixmap = None       # 메모리에 고정된 크롭 템플릿 이미지
        self.saved_template_path = None   # 선택/저장된 물리 파일 경로
        self.tracking_active = True
        self.highlight_widget = None
        self.match_timestamps = []
        self.worker = None

        # 다크 테마 QSS 스타일시트 적용
        self.setStyleSheet("""
            QWidget {
                background-color: #1E1E1E;
                color: #D4D4D4;
                font-family: 'Segoe UI', 'Malgun Gothic', Arial, sans-serif;
                font-size: 12px;
            }
            QGroupBox {
                border: 1px solid #3E3E3E;
                border-radius: 6px;
                margin-top: 15px;
                font-weight: bold;
                color: #007ACC;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 4px;
            }
            QPushButton {
                background-color: #333333;
                border: 1px solid #454545;
                border-radius: 4px;
                padding: 6px 12px;
                color: #FFFFFF;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #454545;
                border-color: #007ACC;
            }
            QPushButton:pressed {
                background-color: #007ACC;
            }
            QPushButton:disabled {
                background-color: #2D2D2D;
                color: #7A7A7A;
                border-color: #252526;
            }
            QLabel {
                color: #CCCCCC;
            }
            QDoubleSpinBox {
                background-color: #2D2D2D;
                border: 1px solid #454545;
                border-radius: 4px;
                padding: 2px;
                color: #FFFFFF;
            }
            QListWidget {
                background-color: #151515;
                border: 1px solid #3E3E3E;
                border-radius: 4px;
                padding: 5px;
                color: #FFFFFF;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #252526;
            }
            QListWidget::item:hover {
                background-color: #2D2D2D;
            }
            QListWidget::item:selected {
                background-color: #0E639C;
                color: #FFFFFF;
            }
            QTabWidget::pane {
                border: 1px solid #3E3E3E;
                background-color: #1E1E1E;
                border-radius: 4px;
            }
            QTabBar::tab {
                background: #2D2D2D;
                color: #888888;
                padding: 8px 16px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                border: 1px solid #3E3E3E;
                border-bottom: none;
                margin-right: 2px;
            }
            QTabBar::tab:selected, QTabBar::tab:hover {
                background: #1E1E1E;
                color: #FFFFFF;
            }
        """)

        # UI 생성 및 배치
        self.init_ui()

        # 1. 30ms 간격 마우스 좌표 및 색상 트래킹 타이머
        self.track_timer = QTimer(self)
        self.track_timer.timeout.connect(self.track_mouse)
        self.track_timer.start(30)

        # 2. 150ms 간격으로 화면 상의 유사도 매치 트래킹 타이머
        self.match_track_timer = QTimer(self)
        self.match_track_timer.timeout.connect(self.track_match)

        # 템플릿 목록 로드
        self.refresh_template_list()

    def init_ui(self):
        # 최상위 탭 컨테이너 선언
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        # ========================================================
        # 탭 1: 인스펙터 & 템플릿 관리자
        # ========================================================
        self.tab_inspector = QWidget()
        self.tabs.addTab(self.tab_inspector, "인스펙터 & 템플릿 관리 (Inspector)")
        
        tab1_layout = QHBoxLayout(self.tab_inspector)
        tab1_layout.setContentsMargins(15, 10, 15, 15)
        tab1_layout.setSpacing(15)

        # 좌측 레이아웃
        left_layout = QVBoxLayout()
        tab1_layout.addLayout(left_layout, stretch=3)

        # 우측 레이아웃
        right_layout = QVBoxLayout()
        tab1_layout.addLayout(right_layout, stretch=2)

        # 좌측-1. 실시간 마우스 & 색상 감시 그룹
        inspect_group = QGroupBox("실시간 인스펙터 (Mouse Info)")
        inspect_layout = QGridLayout(inspect_group)
        inspect_layout.setContentsMargins(12, 12, 12, 12)

        inspect_layout.addWidget(QLabel("마우스 좌표 (X, Y):"), 0, 0)
        self.lbl_pos = QLabel("X: 0, Y: 0")
        self.lbl_pos.setStyleSheet("font-weight: bold; font-family: Consolas; font-size: 13px; color: #FFFFFF;")
        inspect_layout.addWidget(self.lbl_pos, 0, 1)

        inspect_layout.addWidget(QLabel("픽셀 색상 (RGB / HEX):"), 1, 0)
        self.lbl_color = QLabel("R: 0, G: 0, B: 0 | #000000")
        self.lbl_color.setStyleSheet("font-family: Consolas; font-size: 12px; color: #569CD6;")
        inspect_layout.addWidget(self.lbl_color, 1, 1)

        inspect_layout.addWidget(QLabel("색상 미리보기:"), 2, 0)
        self.preview_box = QWidget()
        self.preview_box.setFixedSize(50, 22)
        self.preview_box.setStyleSheet("background-color: #000000; border: 1px solid #555555; border-radius: 3px;")
        inspect_layout.addWidget(self.preview_box, 2, 1)

        self.btn_toggle_track = QPushButton("트래킹 일시정지")
        self.btn_toggle_track.clicked.connect(self.toggle_tracking)
        inspect_layout.addWidget(self.btn_toggle_track, 3, 0, 1, 2)

        left_layout.addWidget(inspect_group)

        # 좌측-2. 화면 영역 캡처 및 고정 프리뷰 그룹
        capture_group = QGroupBox("템플릿 이미지 캡처 (Capture Region)")
        capture_layout = QGridLayout(capture_group)
        capture_layout.setContentsMargins(12, 12, 12, 12)

        self.btn_capture = QPushButton("영역 선택 캡처 (마우스 드래그)")
        self.btn_capture.clicked.connect(self.start_region_capture)
        capture_layout.addWidget(self.btn_capture, 0, 0, 1, 2)

        capture_layout.addWidget(QLabel("선택된 영역:"), 1, 0)
        self.lbl_region = QLabel("선택 없음")
        self.lbl_region.setStyleSheet("font-family: Consolas; color: #E5C07B;")
        capture_layout.addWidget(self.lbl_region, 1, 1)

        capture_layout.addWidget(QLabel("이미지 미리보기:"), 2, 0)
        self.lbl_img_preview = QLabel("선택된 이미지 없음")
        self.lbl_img_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_img_preview.setStyleSheet("border: 1px dashed #555555; background-color: #151515; border-radius: 4px; padding: 4px;")
        self.lbl_img_preview.setMinimumSize(150, 75)
        capture_layout.addWidget(self.lbl_img_preview, 2, 1)

        self.btn_save_template = QPushButton("선택 영역 파일로 저장")
        self.btn_save_template.setEnabled(False)
        self.btn_save_template.clicked.connect(self.save_template)
        capture_layout.addWidget(self.btn_save_template, 3, 0, 1, 2)

        left_layout.addWidget(capture_group)

        # 좌측-3. 템플릿 매칭 테스트 & 실시간 트래킹 그룹
        verify_group = QGroupBox("템플릿 탐색 검증 (Verify Match)")
        verify_layout = QGridLayout(verify_group)
        verify_layout.setContentsMargins(12, 12, 12, 12)

        verify_layout.addWidget(QLabel("유사도 임계값 (Threshold):"), 0, 0)
        self.spin_threshold = QDoubleSpinBox()
        self.spin_threshold.setRange(0.1, 1.0)
        self.spin_threshold.setSingleStep(0.01)
        self.spin_threshold.setValue(0.88)
        verify_layout.addWidget(self.spin_threshold, 0, 1)

        self.btn_verify = QPushButton("현재 화면에서 템플릿 1회 검증")
        self.btn_verify.setEnabled(False)
        self.btn_verify.clicked.connect(self.verify_template_on_screen)
        verify_layout.addWidget(self.btn_verify, 1, 0, 1, 2)

        self.btn_toggle_match_track = QPushButton("유사도 실시간 트래킹 시작")
        self.btn_toggle_match_track.setCheckable(True)
        self.btn_toggle_match_track.setEnabled(False)
        self.btn_toggle_match_track.clicked.connect(self.toggle_match_tracking)
        verify_layout.addWidget(self.btn_toggle_match_track, 2, 0, 1, 2)

        self.lbl_track_status = QLabel("상태: 비활성화됨")
        self.lbl_track_status.setStyleSheet("color: #888888; font-family: Consolas; font-size: 11px; font-weight: bold; padding: 4px;")
        verify_layout.addWidget(self.lbl_track_status, 3, 0, 1, 2)

        left_layout.addWidget(verify_group)

        # 우측. 저장된 템플릿 목록 및 이름 관리자 그룹
        list_group = QGroupBox("저장된 템플릿 목록 (Double-click to insert)")
        list_layout = QVBoxLayout(list_group)
        list_layout.setContentsMargins(12, 12, 12, 12)

        self.list_widget = QListWidget()
        self.list_widget.setIconSize(QSize(32, 32))
        self.list_widget.itemClicked.connect(self.on_template_selected)
        self.list_widget.itemDoubleClicked.connect(self.insert_template_code_to_editor)
        list_layout.addWidget(self.list_widget)

        btn_action_layout = QHBoxLayout()
        self.btn_rename = QPushButton("이름 변경")
        self.btn_rename.clicked.connect(self.rename_selected_template)
        btn_action_layout.addWidget(self.btn_rename)

        self.btn_delete = QPushButton("템플릿 삭제")
        self.btn_delete.clicked.connect(self.delete_selected_template)
        btn_action_layout.addWidget(self.btn_delete)
        list_layout.addLayout(btn_action_layout)

        right_layout.addWidget(list_group)

        # ========================================================
        # 탭 2: 매크로 스크립트 에디터
        # ========================================================
        self.tab_editor = QWidget()
        self.tabs.addTab(self.tab_editor, "매크로 에디터 (Macro Editor)")
        
        tab2_layout = QHBoxLayout(self.tab_editor)
        tab2_layout.setContentsMargins(15, 10, 15, 15)
        tab2_layout.setSpacing(15)

        # 에디터 좌측 (커스텀 라인번호/화살표 그리기 에디터 창)
        editor_left = QVBoxLayout()
        tab2_layout.addLayout(editor_left, stretch=3)

        editor_left.addWidget(QLabel("매크로 텍스트 스크립트 작성 (Script Edit):"))
        # QPlainTextEdit 대신 룰러 화살표 그리기를 지원하는 CodeEditor 사용 (변경 요건)
        self.txt_script = CodeEditor()
        self.txt_script.setStyleSheet("""
            background-color: #1E1E1E;
            color: #D4D4D4;
            border: 1px solid #3E3E3E;
            border-radius: 4px;
        """)
        self.txt_script.setPlaceholderText(
            "# [매크로 제어 제어문 작성 예시]\n"
            "# 1. 3회 반복하며 버튼을 찾는 예시\n"
            "for i in 3:\n"
            "    pos = find(ok_button)\n"
            "    click(pos)\n"
            "    sleep(0.5)\n\n"
            "# 2. 무한 루프 돌며 조건부 탈출하는 예시\n"
            "while True:\n"
            "    pos = find(start_button)\n"
            "    click(pos)\n"
            "    break  # 루프 즉시 탈출\n"
        )
        editor_left.addWidget(self.txt_script)

        # 에디터 우측 (실행 제어 및 상시 명령어 리스트 패널)
        editor_right = QVBoxLayout()
        tab2_layout.addLayout(editor_right, stretch=2)

        # 매크로 구동 제어 그룹
        script_control_group = QGroupBox("스크립트 제어 (Control)")
        script_control_layout = QVBoxLayout(script_control_group)
        script_control_layout.setContentsMargins(8, 10, 8, 8)

        self.btn_run_script = QPushButton("▶ 매크로 스크립트 실행")
        self.btn_run_script.clicked.connect(self.run_macro_script)
        script_control_layout.addWidget(self.btn_run_script)

        self.btn_stop_script = QPushButton("⏹ 실행 중지")
        self.btn_stop_script.setEnabled(False)
        self.btn_stop_script.clicked.connect(self.stop_macro_script)
        script_control_layout.addWidget(self.btn_stop_script)

        editor_right.addWidget(script_control_group)

        # 명령어 레퍼런스 가이드 상시 노출 그룹 (추가 요건: 상시 함수 리스트 및 더블클릭 자동완성)
        cmd_guide_group = QGroupBox("명령어 가이드 (Double-click to insert)")
        cmd_guide_layout = QVBoxLayout(cmd_guide_group)
        cmd_guide_layout.setContentsMargins(8, 10, 8, 8)

        self.cmd_list_widget = QListWidget()
        self.cmd_list_widget.setStyleSheet("""
            background-color: #1A1A1A;
            border: 1px solid #2D2D2D;
            font-family: 'Consolas', monospace;
            font-size: 11px;
            color: #4EC9B0;
        """)
        # 명령어 정의 목록
        guide_commands = [
            "pos = find(template)  # 템플릿 탐색",
            "click(pos)            # 템플릿 클릭",
            "click(x, y)           # 좌표 직접 클릭",
            "sleep(sec)           # 지연 대기 (초)",
            "for i in 10:         # 지정 횟수 반복문",
            "while True:          # 무한 반복문",
            "break                # 반복문 탈출"
        ]
        self.cmd_list_widget.addItems(guide_commands)
        self.cmd_list_widget.itemDoubleClicked.connect(self.insert_command_code_to_editor)
        cmd_guide_layout.addWidget(self.cmd_list_widget)
        
        editor_right.addWidget(cmd_guide_group, stretch=1)

        # 매크로 실행 로그 그룹
        log_group = QGroupBox("실행 로그 모니터 (Execution Logs)")
        log_layout = QVBoxLayout(log_group)
        log_layout.setContentsMargins(8, 10, 8, 8)

        self.txt_logs = QPlainTextEdit()
        self.txt_logs.setReadOnly(True)
        self.txt_logs.setStyleSheet("""
            font-family: 'Consolas', monospace;
            font-size: 11px;
            background-color: #151515;
            color: #85C1E9;
            border: 1px solid #2D2D2D;
            border-radius: 4px;
        """)
        log_layout.addWidget(self.txt_logs)

        self.btn_clear_logs = QPushButton("로그 비우기")
        self.btn_clear_logs.clicked.connect(self.txt_logs.clear)
        log_layout.addWidget(self.btn_clear_logs)

        editor_right.addWidget(log_group, stretch=2)

    def track_mouse(self):
        """마우스 밑의 좌표와 색상을 실시간 수집하여 UI 업데이트"""
        if not self.tracking_active:
            return

        pos = QCursor.pos()
        x, y = pos.x(), pos.y()
        self.lbl_pos.setText(f"X: {x:4d}, Y: {y:4d}")

        try:
            screen = QGuiApplication.primaryScreen()
            pixmap = screen.grabWindow(0, x, y, 1, 1)
            img = pixmap.toImage()
            if not img.isNull():
                color = img.pixelColor(0, 0)
                r, g, b = color.red(), color.green(), color.blue()
                hex_color = f"#{r:02X}{g:02X}{b:02X}"
                
                self.lbl_color.setText(f"R: {r:3d}, G: {g:3d}, B: {b:3d} | {hex_color}")
                self.preview_box.setStyleSheet(
                    f"background-color: {hex_color}; border: 1px solid #555555; border-radius: 3px;"
                )
        except Exception:
            self.lbl_color.setText("R: N/A, G: N/A, B: N/A")

    def toggle_tracking(self):
        """마우스 트래킹 켜고 끄기"""
        self.tracking_active = not self.tracking_active
        if self.tracking_active:
            self.btn_toggle_track.setText("트래킹 일시정지")
        else:
            self.btn_toggle_track.setText("트래킹 재개")

    def start_region_capture(self):
        """반투명 드래그 오버레이 화면 띄우기"""
        self.tracking_active = False
        self.btn_toggle_track.setText("트래킹 재개")
        
        self.hide()
        QTimer.singleShot(250, self._do_full_screen_grab)

    def _do_full_screen_grab(self):
        # 모든 모니터 개별 캡처 후 바둑판식 병합 (DPI 및 듀얼 모니터 정합성 유지)
        screens = QGuiApplication.screens()
        virtual_geom = QGuiApplication.primaryScreen().virtualGeometry()
        
        self.full_screen_pixmap = QPixmap(virtual_geom.size())
        self.full_screen_pixmap.fill(Qt.GlobalColor.transparent)
        
        painter = QPainter(self.full_screen_pixmap)
        for s in screens:
            geom = s.geometry()
            screen_grab = s.grabWindow(0)
            target_x = geom.x() - virtual_geom.x()
            target_y = geom.y() - virtual_geom.y()
            painter.drawPixmap(target_x, target_y, screen_grab)
        painter.end()
        
        # 동결 이미지를 가진 오버레이 기동
        self.overlay = RegionSelectOverlay(self.full_screen_pixmap)
        self.overlay.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.overlay.region_selected.connect(self.on_region_selected)
        self.overlay.destroyed.connect(self.show)
        self.overlay.show()

    def on_region_selected(self, x, y, w, h):
        """오버레이 영역 드래그 완료 후 콜백"""
        self.captured_region = (x, y, w, h)
        self.lbl_region.setText(f"X={x}, Y={y}, W={w}, H={h}")
        
        # 다중 모니터 좌표계 변환을 위한 가상 데스크톱 시작 원점 계산
        screen_geometry = QGuiApplication.primaryScreen().virtualGeometry()
        crop_x = x - screen_geometry.x()
        crop_y = y - screen_geometry.y()
        
        self.captured_pixmap = self.full_screen_pixmap.copy(QRect(crop_x, crop_y, w, h))
        self._update_preview_label(self.captured_pixmap)
        
        self.btn_save_template.setEnabled(True)
        self.btn_verify.setEnabled(True)
        self.btn_toggle_match_track.setEnabled(True)
        print(f"[GUI] Region captured & image frozen in memory. Size: {w}x{h}")

    def _update_preview_label(self, pixmap):
        scaled_pixmap = pixmap.scaled(
            self.lbl_img_preview.width() - 8,
            self.lbl_img_preview.height() - 8,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self.lbl_img_preview.setPixmap(scaled_pixmap)

    def save_template(self):
        """메모리에 고정된 템플릿 이미지를 지정 파일로 저장"""
        if not self.captured_pixmap:
            return
        
        os.makedirs("templates", exist_ok=True)
        
        # 템플릿 고유 이름 입력 요구 받기
        name, ok = QInputDialog.getText(
            self, "템플릿 이름 지정", 
            "템플릿 아이템 이름을 입력하세요:\n(입력한 이름으로 파일명이 결정됩니다)", 
            text="template_1"
        )
        
        if ok and name.strip():
            safe_name = "".join([c for c in name.strip() if c.isalpha() or c.isdigit() or c in (' ', '_', '-')]).rstrip()
            save_path = os.path.join("templates", f"{safe_name}.png")
            
            try:
                self.captured_pixmap.save(save_path, "PNG")
                self.saved_template_path = save_path
                self.refresh_template_list()
                QMessageBox.information(self, "저장 완료", f"템플릿이 저장되었습니다:\n{save_path}")
            except Exception as e:
                QMessageBox.critical(self, "저장 실패", f"이미지 저장 실패:\n{e}")

    def verify_template_on_screen(self):
        """현재 화면에서 고정된 템플릿이 존재하는지 1회 확인하고 초록 박스로 투사"""
        target_path = self._prepare_verification_target()
        if not target_path:
            return

        threshold = self.spin_threshold.value()
        try:
            match = find_image(target_path, region=None, threshold=threshold)
            if match:
                msg = f"일치하는 대상을 화면에서 발견했습니다!\n\n" \
                      f"- 위치: X={match.x}, Y={match.y}\n" \
                      f"- 크기: W={match.w}, H={match.h}\n" \
                      f"- 유사도(Score): {match.score:.4f}"
                
                if self.highlight_widget:
                    self.highlight_widget.close()
                
                self.highlight_widget = MatchHighlightWidget(match.x, match.y, match.w, match.h)
                self.highlight_widget.show()
                QTimer.singleShot(2000, self.highlight_widget.close)
                
                QMessageBox.information(self, "검증 성공", msg)
            else:
                QMessageBox.warning(self, "검증 실패", f"현재 화면에서 유사도 {threshold:.2f} 이상의 매칭 대상을 찾지 못했습니다.")
        except Exception as e:
            QMessageBox.critical(self, "검증 에러", f"템플릿 매칭 검사 중 에러가 발생했습니다:\n{e}")

    def _prepare_verification_target(self):
        if self.saved_template_path and os.path.exists(self.saved_template_path):
            return self.saved_template_path
        elif self.captured_pixmap:
            os.makedirs("templates", exist_ok=True)
            temp_path = os.path.join("templates", "__temp_verify.png")
            self.captured_pixmap.save(temp_path, "PNG")
            self.saved_template_path = temp_path
            return temp_path
        QMessageBox.warning(self, "오류", "매칭을 수행할 템플릿 이미지가 없습니다.")
        return None

    def toggle_match_tracking(self):
        """실시간 매칭 추적 모드 토글"""
        target_path = self._prepare_verification_target()
        if not target_path:
            self.btn_toggle_match_track.setChecked(False)
            return

        if self.btn_toggle_match_track.isChecked():
            self.btn_toggle_match_track.setText("실시간 트래킹 중지 (Live Tracking)")
            self.btn_toggle_match_track.setStyleSheet("background-color: #0E639C; font-weight: bold; border-color: #007ACC;")
            self.match_timestamps = []
            self.match_track_timer.start(150)
        else:
            self.btn_toggle_match_track.setText("유사도 실시간 트래킹 시작")
            self.btn_toggle_match_track.setStyleSheet("")
            self.match_track_timer.stop()
            if self.highlight_widget:
                self.highlight_widget.close()
                self.highlight_widget = None
            self.lbl_track_status.setText("상태: 비활성화됨")
            self.lbl_track_status.setStyleSheet("color: #888888; font-family: Consolas; font-size: 11px; font-weight: bold; padding: 4px;")

    def track_match(self):
        """실시간 트래킹 매칭 연산 및 초록색 상자 갱신/숨김 및 성능지표(FPS) 표시"""
        if not self.saved_template_path or not os.path.exists(self.saved_template_path):
            self.btn_toggle_match_track.setChecked(False)
            self.toggle_match_tracking()
            return

        curr_time = time.time()
        self.match_timestamps.append(curr_time)
        self.match_timestamps = [t for t in self.match_timestamps if curr_time - t <= 1.0]
        fps = len(self.match_timestamps)

        threshold = self.spin_threshold.value()
        try:
            match = find_image(self.saved_template_path, region=None, threshold=threshold)
            if match:
                if not self.highlight_widget:
                    self.highlight_widget = MatchHighlightWidget(match.x, match.y, match.w, match.h)
                else:
                    self.highlight_widget.setGeometry(match.x - 4, match.y - 4, match.w + 8, match.h + 8)
                self.highlight_widget.show()
                
                self.lbl_track_status.setText(
                    f"상태: 감지됨 (X={match.x}, Y={match.y}, W={match.w}, H={match.h}) | {fps} ops/sec"
                )
                self.lbl_track_status.setStyleSheet(
                    "color: #98C379; font-family: Consolas; font-size: 11px; font-weight: bold; padding: 4px;"
                )
            else:
                if self.highlight_widget:
                    self.highlight_widget.hide()
                
                self.lbl_track_status.setText(
                    f"상태: 미검출 (Not Found) | {fps} ops/sec"
                )
                self.lbl_track_status.setStyleSheet(
                    "color: #E06C75; font-family: Consolas; font-size: 11px; font-weight: bold; padding: 4px;"
                )
        except Exception:
            pass

    def refresh_template_list(self):
        """templates 디렉토리를 긁어와 리스트 및 썸네일 새로고침"""
        self.list_widget.clear()
        
        templates_dir = "templates"
        if not os.path.exists(templates_dir):
            os.makedirs(templates_dir, exist_ok=True)
            
        for file in os.listdir(templates_dir):
            if file.endswith(".png") and not file.startswith("__temp_"):
                name = os.path.splitext(file)[0]
                full_path = os.path.join(templates_dir, file)
                
                item = QListWidgetItem(name)
                item.setData(Qt.ItemDataRole.UserRole, full_path)
                
                pix = QPixmap(full_path)
                if not pix.isNull():
                    scaled_pix = pix.scaled(32, 32, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    item.setIcon(QIcon(scaled_pix))
                
                self.list_widget.addItem(item)

    def on_template_selected(self, item):
        """리스트 아이템 클릭 시, 프리뷰를 로드하고 매칭 타겟으로 설정"""
        if not item:
            return
            
        file_path = item.data(Qt.ItemDataRole.UserRole)
        self.saved_template_path = file_path
        
        self.captured_pixmap = QPixmap(file_path)
        if not self.captured_pixmap.isNull():
            self._update_preview_label(self.captured_pixmap)
            
            self.lbl_region.setText(f"템플릿 로드됨: {item.text()}")
            self.btn_save_template.setEnabled(True)
            self.btn_verify.setEnabled(True)
            self.btn_toggle_match_track.setEnabled(True)

    def insert_template_code_to_editor(self, item):
        """목록 더블 클릭 시, 매크로 에디터에 find(이름) & click(pos) 구문을 자동 완성 삽입 (도우미)"""
        if not item:
            return
        name = item.text()
        code_block = f"pos_{name} = find({name})\nclick(pos_{name})\nsleep(1.0)\n"
        
        cursor = self.txt_script.textCursor()
        cursor.insertText(code_block)
        
        # 탭을 자동으로 매크로 에디터로 변경
        self.tabs.setCurrentIndex(1)
        self.txt_script.setFocus()
        self.txt_logs.appendPlainText(f"[도우미] '{name}' 템플릿 제어 코드를 에디터에 삽입했습니다.")

    def insert_command_code_to_editor(self, item):
        """상시 노출 명령어 목록 더블 클릭 시, 문법 템플릿 자동완성 삽입 (추가 요건 2)"""
        if not item:
            return
        text = item.text()
        clean_command = text.split('#')[0].strip()
        
        # 실제 삽입할 문법 정의
        if "find" in clean_command:
            code = "pos_1 = find(template_name)\nclick(pos_1)\n"
        elif "for" in clean_command:
            code = "for i in 10:\n    "
        elif "while" in clean_command:
            code = "while True:\n    "
        elif "break" in clean_command:
            code = "break\n"
        elif "sleep" in clean_command:
            code = "sleep(1.0)\n"
        elif "click(pos)" in clean_command:
            code = "click(pos)\n"
        elif "click(x, y)" in clean_command:
            code = "click(100, 200)\n"
        else:
            code = clean_command + "\n"
            
        cursor = self.txt_script.textCursor()
        cursor.insertText(code)
        self.txt_script.setFocus()

    def rename_selected_template(self):
        """선택된 템플릿의 파일명(이름)을 바꾸고 디스크 동기화"""
        selected_items = self.list_widget.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "경고", "이름을 변경할 템플릿을 목록에서 선택하세요.")
            return
            
        item = selected_items[0]
        old_name = item.text()
        old_path = item.data(Qt.ItemDataRole.UserRole)
        
        new_name, ok = QInputDialog.getText(
            self, "템플릿 이름 변경", 
            f"'{old_name}'의 새 이름을 입력하세요:", 
            text=old_name
        )
        
        if ok and new_name.strip() and new_name.strip() != old_name:
            safe_new_name = "".join([c for c in new_name.strip() if c.isalpha() or c.isdigit() or c in (' ', '_', '-')]).rstrip()
            new_path = os.path.join("templates", f"{safe_new_name}.png")
            
            if os.path.exists(new_path):
                QMessageBox.warning(self, "경고", "이미 동일한 이름의 템플릿이 존재합니다.")
                return
                
            try:
                if self.btn_toggle_match_track.isChecked():
                    self.btn_toggle_match_track.setChecked(False)
                    self.toggle_match_tracking()

                shutil.move(old_path, new_path)
                self.saved_template_path = new_path
                self.refresh_template_list()
                
                for i in range(self.list_widget.count()):
                    li = self.list_widget.item(i)
                    if li.text() == safe_new_name:
                        self.list_widget.setCurrentItem(li)
                        self.on_template_selected(li)
                        break
                        
                QMessageBox.information(self, "이름 변경 완료", f"이름이 변경되었습니다:\n{old_name} -> {safe_new_name}")
            except Exception as e:
                QMessageBox.critical(self, "에러", f"이름 변경 중 실패:\n{e}")

    def delete_selected_template(self):
        """선택된 템플릿을 파일 및 목록에서 완전 제거"""
        selected_items = self.list_widget.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "경고", "삭제할 템플릿을 목록에서 선택하세요.")
            return
            
        item = selected_items[0]
        name = item.text()
        file_path = item.data(Qt.ItemDataRole.UserRole)
        
        reply = QMessageBox.question(
            self, "템플릿 삭제 확인", 
            f"'{name}' 템플릿을 파일 시스템과 목록에서 완전히 삭제하시겠습니까?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, 
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            try:
                if self.btn_toggle_match_track.isChecked():
                    self.btn_toggle_match_track.setChecked(False)
                    self.toggle_match_tracking()

                if os.path.exists(file_path):
                    os.remove(file_path)
                    
                self.saved_template_path = None
                self.captured_pixmap = None
                self.lbl_region.setText("선택 없음")
                self.lbl_img_preview.clear()
                self.lbl_img_preview.setText("선택된 이미지 없음")
                self.btn_save_template.setEnabled(False)
                self.btn_verify.setEnabled(False)
                self.btn_toggle_match_track.setEnabled(False)
                
                self.refresh_template_list()
                QMessageBox.information(self, "삭제 완료", f"'{name}' 템플릿 삭제가 완료되었습니다.")
            except Exception as e:
                QMessageBox.critical(self, "삭제 에러", f"파일 삭제 실패:\n{e}")

    # ========================================================
    # 매크로 텍스트 스크립트 실행 제어 로직
    # ========================================================
    def run_macro_script(self):
        """에디터에 쓰인 스크립트를 파싱하여 백그라운드 스레드에서 구동"""
        script_text = self.txt_script.toPlainText().strip()
        if not script_text:
            QMessageBox.warning(self, "경고", "실행할 매크로 스크립트 코드가 작성되지 않았습니다.")
            return

        self.btn_run_script.setEnabled(False)
        self.btn_stop_script.setEnabled(True)
        self.txt_script.setReadOnly(True)

        self.worker = MacroScriptWorker(script_text)
        self.worker.sig_log.connect(self.append_script_log)
        self.worker.sig_line.connect(self.highlight_executing_line)
        self.worker.sig_highlight.connect(self.show_script_match_highlight)
        self.worker.sig_finished.connect(self.on_script_finished)
        self.worker.start()

    def stop_macro_script(self):
        """매크로 스레드 중단 요청"""
        if self.worker and self.worker.isRunning():
            self.worker.stop_requested = True
            self.btn_stop_script.setEnabled(False)
            self.append_script_log("\n🛑 매크로 중단을 요청했습니다. 대기 중...")

    def append_script_log(self, msg: str):
        self.txt_logs.appendPlainText(msg)

    def highlight_executing_line(self, line_num: int):
        """에디터 창에서 현재 실행 중인 코드를 파란색 디버거 바 형태로 하이라이트 및 녹색 화살표 표시 (추가 요건 1)"""
        # 1. 에디터 좌측의 마진 영역에 초록색 실행 화살표(▶) 드로잉
        self.txt_script.set_executing_line(line_num)
        
        # 2. 에디터 텍스트 바디에도 은은한 파란색 하이라이트 배경 유지
        self.txt_script.setExtraSelections([])
        selection = QTextEdit.ExtraSelection()
        selection.format.setBackground(QColor(14, 99, 156, 40))
        selection.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        
        cursor = self.txt_script.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        for _ in range(line_num):
            cursor.movePosition(QTextCursor.MoveOperation.Down)
            
        selection.cursor = cursor
        self.txt_script.setExtraSelections([selection])

    def show_script_match_highlight(self, x, y, w, h):
        """스크립트 find 성공 시 화면에 초록 박스를 띄우는 이벤트"""
        if self.highlight_widget:
            self.highlight_widget.close()
        self.highlight_widget = MatchHighlightWidget(x, y, w, h)
        self.highlight_widget.show()
        QTimer.singleShot(2000, self.highlight_widget.close)

    def on_script_finished(self, status: str):
        """스크립트 실행 완료/종료 시 UI 상태 복구"""
        self.btn_run_script.setEnabled(True)
        self.btn_stop_script.setEnabled(False)
        self.txt_script.setReadOnly(False)
        
        # 실행 지시자(녹색 화살표) 및 하이라이트 해제
        self.txt_script.set_executing_line(-1)
        self.txt_script.setExtraSelections([])
        self.worker = None

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.stop_requested = True
            self.worker.wait(1000)
            
        self.match_track_timer.stop()
        self.track_timer.stop()
        if self.highlight_widget:
            self.highlight_widget.close()
        event.accept()
