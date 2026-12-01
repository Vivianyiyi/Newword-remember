"""小学一年级语文生字默写辅助 —— Kivy 应用入口。"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from kivy.app import App                       # noqa: E402
from kivy.core.window import Window            # noqa: E402
from kivy.logger import Logger                 # noqa: E402
from kivy.uix.screenmanager import FadeTransition, ScreenManager  # noqa: E402
from kivy.utils import platform                # noqa: E402

from core import config as C                   # noqa: E402
from core.audio import Speaker                 # noqa: E402
from core.recognize import build_recognizer    # noqa: E402
from core.store import WordStore               # noqa: E402
from ui.screens import (ConfirmScreen, HomeScreen, LibraryScreen,  # noqa: E402
                        QuizScreen, SummaryScreen)


class ShengziApp(App):
    title = C.APP_TITLE

    def build(self):
        # 必须先注册中文字体，再创建任何 Label/Button，否则中文会显示方块
        C.FONT = C.setup_font()
        Window.clearcolor = C.COL_BG
        if platform in ("linux", "win", "macosx"):
            Window.size = (430, 860)           # 桌面调试模拟手机竖屏

        self.store = WordStore()               # 从私有目录读回词库 + 掌握状态
        self.speaker = Speaker()
        self.recognizer = build_recognizer()
        self.current = None                    # 当前题目
        self.current_png = None                # 当前手写笔迹截图
        self.write_seq = 0                     # 笔迹文件名轮换，避开图片缓存
        self.rewrite_current = False           # 「让孩子重写」标记

        Logger.info("Shengzi: font=%s tts=%s recognizer=%s words=%d mastered=%d"
                    % (C.FONT, self.speaker.tts_kind, self.recognizer.name,
                       self.store.total(), self.store.mastered_count()))

        self.sm = ScreenManager(transition=FadeTransition(duration=0.16))
        for cls, name in ((HomeScreen, "home"), (LibraryScreen, "library"),
                          (QuizScreen, "quiz"), (ConfirmScreen, "confirm"),
                          (SummaryScreen, "summary")):
            self.sm.add_widget(cls(name=name))
        return self.sm

    def go(self, name):
        """切页并显式刷新目标页。

        不依赖 ScreenManager 转场动画结束才派发的 on_enter：
        动画在低端机/后台恢复时可能延迟，进度、抽题、读音播放必须立即生效。
        """
        self.sm.current = name
        hook = getattr(self.sm.get_screen(name), "enter_hook", None)
        if hook:
            hook()

    def on_pause(self):
        # Android 切后台返回 True：不销毁进程，掌握状态已在磁盘，不会被重置
        return True

    def on_resume(self):
        pass

    def on_stop(self):
        try:
            self.speaker.stop()
        except Exception:
            pass


if __name__ == "__main__":
    ShengziApp().run()
