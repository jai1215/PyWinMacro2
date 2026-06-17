from .screen import screenshot, screenshot_region, save_region
from .inspector import get_mouse_position, get_pixel_color, watch_mouse
from .color import color_near, is_color_near, color_distance, average_color
from .image import find_image, image_exists, click_image, MatchResult
from .action import move_to, click, double_click, right_click, drag_to, press, hotkey, type_text, paste_text, wait
from .wait import wait_until, wait_until_color, wait_until_image, wait_until_region_changed
from .runner import run, run_loop, MacroRunner
from .hotkey import register_hotkeys, wait_for_exit_key
