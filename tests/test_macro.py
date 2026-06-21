import unittest
import numpy as np
import cv2
import tempfile
import os
import sys
from unittest.mock import patch

# macro 패키지를 임포트할 수 있도록 sys.path에 추가합니다.
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from macro.color import color_distance, is_color_near
from macro.image import find_image, image_exists

class TestColorFunctions(unittest.TestCase):
    def test_color_distance(self):
        # (0, 0, 0)과 (3, 4, 0)의 유클리드 거리는 5.0입니다.
        c1 = (0, 0, 0)
        c2 = (3, 4, 0)
        self.assertAlmostEqual(color_distance(c1, c2), 5.0)

    def test_is_color_near(self):
        c1 = (100, 100, 100)
        c2 = (110, 110, 110)
        # 차이가 sqrt(300) = ~17.32 이므로 tolerance가 20이면 True, 5이면 False여야 합니다.
        self.assertTrue(is_color_near(c1, c2, tolerance=20))
        self.assertFalse(is_color_near(c1, c2, tolerance=5))

class TestImageMatching(unittest.TestCase):
    def setUp(self):
        # 테스트용 임시 디렉토리 생성
        self.temp_dir = tempfile.TemporaryDirectory()
        self.template_path = os.path.join(self.temp_dir.name, "test_ok_button.png")
        
        # 10x10 크기의 패턴이 있는 템플릿 이미지 생성 (단색일 경우 분산이 0이 되어 정규화 매칭 시 무조건 1.0이 반환되는 버그 방지)
        template_img = np.zeros((10, 10, 3), dtype=np.uint8)
        template_img[2:8, 2:8] = 255  # 중앙에 흰색 사각형 배치
        cv2.imwrite(self.template_path, template_img)
        
        # 50x50 크기의 회색(128, 128, 128) 화면을 만들고, (20, 20) 위치에 해당 템플릿 삽입
        self.mock_screen = np.ones((50, 50, 3), dtype=np.uint8) * 128
        self.mock_screen[20:30, 20:30] = template_img

    def tearDown(self):
        # 임시 디렉토리 및 파일 정리
        self.temp_dir.cleanup()

    @patch('macro.image.screenshot')
    def test_find_image_success(self, mock_screenshot):
        # screenshot()이 가상 화면 이미지(mock_screen)를 반환하도록 모킹
        mock_screenshot.return_value = self.mock_screen
        
        result = find_image(self.template_path, region=None, threshold=0.9)
        self.assertIsNotNone(result)
        self.assertEqual(result.x, 20)
        self.assertEqual(result.y, 20)
        self.assertEqual(result.w, 10)
        self.assertEqual(result.h, 10)
        self.assertGreaterEqual(result.score, 0.9)
        self.assertEqual(result.center, (25, 25))

    @patch('macro.image.screenshot')
    def test_find_image_fail(self, mock_screenshot):
        # 흰색 단색 화면에서는 검은색 버튼을 찾을 수 없어야 합니다.
        mock_screenshot.return_value = np.ones((50, 50, 3), dtype=np.uint8) * 255
        
        result = find_image(self.template_path, region=None, threshold=0.9)
        self.assertIsNone(result)

    @patch('macro.image.screenshot')
    def test_image_exists(self, mock_screenshot):
        mock_screenshot.return_value = self.mock_screen
        self.assertTrue(image_exists(self.template_path, threshold=0.9))
        
        mock_screenshot.return_value = np.ones((50, 50, 3), dtype=np.uint8) * 255
        self.assertFalse(image_exists(self.template_path, threshold=0.9))

class TestGUI(unittest.TestCase):
    def test_gui_imports(self):
        from macro.gui.inspector_window import InspectorWindow
        from macro.gui.overlay import RegionSelectOverlay
        self.assertIsNotNone(InspectorWindow)
        self.assertIsNotNone(RegionSelectOverlay)

    def test_gui_instantiation(self):
        from PySide6.QtWidgets import QApplication
        from macro.gui.inspector_window import InspectorWindow
        app = QApplication.instance()
        if app is None:
            app = QApplication([])
        
        window = InspectorWindow()
        self.assertEqual(window.windowTitle(), "Screen Macro - GUI Inspector & Template Manager")
        self.assertTrue(window.tracking_active)
        window.close()

class TestInterpreter(unittest.TestCase):
    def test_interpreter_for_loop(self):
        from macro.gui.inspector_window import MacroScriptWorker
        
        # 3회 반복 지연 매크로 테스트
        script = (
            "for i in 3:\n"
            "    sleep(0.01)\n"
        )
        worker = MacroScriptWorker(script)
        worker.run()  # 동기식으로 직접 구동하여 루프 흐름 테스트
        
        # 루프 변수가 N-1 (즉 2)에 도달했는지 확인
        self.assertEqual(worker.variables.get('i'), 2)

    def test_interpreter_while_break(self):
        from macro.gui.inspector_window import MacroScriptWorker
        
        # 무한 루프 내 break를 통한 강제 즉시 탈출 테스트
        script = (
            "while True:\n"
            "    sleep(0.01)\n"
            "    break\n"
            "    sleep(100.0)  # 실행되어서는 안 되는 라인\n"
        )
        worker = MacroScriptWorker(script)
        worker.run()  # 무한루프에 빠지지 않고 break로 즉시 끝나는지 확인

    def test_interpreter_find_with_region(self):
        from macro.gui.inspector_window import MacroScriptWorker, save_regions
        from unittest.mock import patch
        
        # Mock 탐색 영역 등록
        regions = {"test_reg": [100, 200, 300, 400]}
        save_regions(regions)
        
        script = (
            "pos = find(test_temp, test_reg)\n"
        )
        worker = MacroScriptWorker(script)
        
        from macro.image import MatchResult
        with patch('os.path.exists') as mock_exists, \
             patch('macro.gui.inspector_window.find_image') as mock_find_image:
            # templates/test_temp.png 및 regions.json 존재 여부를 True로 모킹
            mock_exists.side_effect = lambda path: True if ("test_temp.png" in path or "regions.json" in path) else False
            mock_find_image.return_value = MatchResult(150, 250, 10, 10, 0.95)
            
            worker.execute_line("pos = find(test_temp, test_reg)")
            
            # find_image가 지정한 영역 coords와 함께 제대로 호출되었는지 검정
            mock_find_image.assert_called_with(
                os.path.join("templates", "test_temp.png"),
                region=(100, 200, 300, 400),
                threshold=0.85
            )
            
            self.assertIn('pos', worker.variables)
            self.assertEqual(worker.variables['pos'].x, 150)
            self.assertEqual(worker.variables['pos'].y, 250)

    def test_interpreter_key_command(self):
        from macro.gui.inspector_window import MacroScriptWorker
        from unittest.mock import patch
        
        script = 'key("hello world")\n'
        worker = MacroScriptWorker(script)
        
        with patch('macro.action.type_text') as mock_type_text, \
             patch('macro.action.paste_text') as mock_paste_text:
            worker.execute_line('key("hello world")')
            mock_type_text.assert_called_once_with("hello world")
            mock_paste_text.assert_not_called()

    def test_interpreter_key_command_korean(self):
        from macro.gui.inspector_window import MacroScriptWorker
        from unittest.mock import patch
        
        script = 'key("안녕하세요")\n'
        worker = MacroScriptWorker(script)
        
        with patch('macro.action.type_text') as mock_type_text, \
             patch('macro.action.paste_text') as mock_paste_text:
            worker.execute_line('key("안녕하세요")')
            mock_paste_text.assert_called_once_with("안녕하세요")
            mock_type_text.assert_not_called()

    def test_interpreter_if_exists_true(self):
        from macro.gui.inspector_window import MacroScriptWorker
        from macro.image import MatchResult
        
        script = (
            "if exists(test_temp):\n"
            "    pos = find(test_temp)\n"
        )
        worker = MacroScriptWorker(script)
        
        with patch('os.path.exists') as mock_exists, \
             patch('macro.gui.inspector_window.image_exists') as mock_image_exists, \
             patch('macro.gui.inspector_window.find_image') as mock_find_image:
            mock_exists.side_effect = lambda path: True if "test_temp.png" in path else False
            mock_image_exists.return_value = True
            mock_find_image.return_value = MatchResult(100, 200, 10, 10, 0.95)
            
            worker.run()
            
            mock_image_exists.assert_called_once()
            mock_find_image.assert_called_once()
            self.assertIn('pos', worker.variables)
            self.assertEqual(worker.variables['pos'].x, 100)

    def test_interpreter_if_exists_false(self):
        from macro.gui.inspector_window import MacroScriptWorker
        
        script = (
            "if exists(test_temp):\n"
            "    pos = find(test_temp)\n"
        )
        worker = MacroScriptWorker(script)
        
        with patch('os.path.exists') as mock_exists, \
             patch('macro.gui.inspector_window.image_exists') as mock_image_exists, \
             patch('macro.gui.inspector_window.find_image') as mock_find_image:
            mock_exists.side_effect = lambda path: True if "test_temp.png" in path else False
            mock_image_exists.return_value = False
            
            worker.run()
            
            mock_image_exists.assert_called_once()
            mock_find_image.assert_not_called()
            self.assertNotIn('pos', worker.variables)

    def test_interpreter_mouse_double_click_pos(self):
        from macro.gui.inspector_window import MacroScriptWorker
        from macro.image import MatchResult
        
        script = "double_click(pos)\n"
        worker = MacroScriptWorker(script)
        worker.variables['pos'] = MatchResult(100, 200, 10, 10, 0.95)
        
        with patch('macro.action.double_click') as mock_double_click:
            worker.execute_line("double_click(pos)")
            mock_double_click.assert_called_once_with(105, 205)

    def test_interpreter_mouse_double_click_coords(self):
        from macro.gui.inspector_window import MacroScriptWorker
        
        script = "double_click(150, 250)\n"
        worker = MacroScriptWorker(script)
        
        with patch('macro.action.double_click') as mock_double_click:
            worker.execute_line("double_click(150, 250)")
            mock_double_click.assert_called_once_with(150, 250)

    def test_interpreter_mouse_right_click_pos(self):
        from macro.gui.inspector_window import MacroScriptWorker
        from macro.image import MatchResult
        
        script = "right_click(pos)\n"
        worker = MacroScriptWorker(script)
        worker.variables['pos'] = MatchResult(300, 400, 20, 20, 0.95)
        
        with patch('macro.action.right_click') as mock_right_click:
            worker.execute_line("right_click(pos)")
            mock_right_click.assert_called_once_with(310, 410)

    def test_interpreter_mouse_right_click_coords(self):
        from macro.gui.inspector_window import MacroScriptWorker
        
        script = "right_click(350, 450)\n"
        worker = MacroScriptWorker(script)
        
        with patch('macro.action.right_click') as mock_right_click:
            worker.execute_line("right_click(350, 450)")
            mock_right_click.assert_called_once_with(350, 450)

    def test_interpreter_mouse_scroll(self):
        from macro.gui.inspector_window import MacroScriptWorker
        
        script = "scroll(-150)\n"
        worker = MacroScriptWorker(script)
        
        with patch('macro.action.scroll') as mock_scroll:
            worker.execute_line("scroll(-150)")
            mock_scroll.assert_called_once_with(-150)

if __name__ == "__main__":
    unittest.main()
