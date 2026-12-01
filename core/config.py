"""全局常量、路径与中文字体注册。"""
import os
import re

APP_TITLE = "生字默写小助手"
DB_FILENAME = "shengzi_db.json"
MAX_WORDS = 500

# ---------- 儿童友好配色（深底 + 亮黄主按钮 + 高对比反馈色） ----------
COL_BG = (0.06, 0.14, 0.28, 1)
COL_CARD = (0.11, 0.24, 0.42, 1)
COL_CARD_2 = (0.16, 0.32, 0.52, 1)
COL_PRIMARY = (1.00, 0.79, 0.18, 1)
COL_PRIMARY_DOWN = (0.88, 0.66, 0.10, 1)
COL_SECOND = (0.20, 0.55, 0.90, 1)
COL_SECOND_DOWN = (0.14, 0.42, 0.72, 1)
COL_DANGER = (0.93, 0.35, 0.32, 1)
COL_OK = (0.16, 0.80, 0.44, 1)
COL_BAD = (0.96, 0.30, 0.28, 1)
COL_WHITE = (1, 1, 1, 1)
COL_SUB = (0.78, 0.87, 0.98, 1)
COL_INK = (0.08, 0.11, 0.18, 1)
COL_PAPER = (1, 1, 1, 1)
COL_GRID = (0.86, 0.38, 0.34, 0.75)

FS_HUGE = "64sp"
FS_TITLE = "42sp"
FS_BIG = "34sp"
FS_BODY = "26sp"
FS_SMALL = "20sp"
BTN_H = 88
BTN_H_BIG = 112

# 汉字（含扩展 A，覆盖一年级常用字），允许 1~6 字，便于词语默写
HANZI_RE = re.compile(r"^[\u3400-\u4dbf\u4e00-\u9fff]{1,6}$")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def assets_dir():
    return os.path.join(_ROOT, "assets")


def data_dir():
    return os.path.join(_ROOT, "data")


def user_dir():
    """可写的私有数据目录；APP 启动前后都能安全调用。"""
    try:
        from kivy.app import App
        app = App.get_running_app()
        if app is not None and app.user_data_dir:
            os.makedirs(app.user_data_dir, exist_ok=True)
            return app.user_data_dir
    except Exception:
        pass
    d = os.path.join(_ROOT, ".userdata")
    os.makedirs(d, exist_ok=True)
    return d


def db_path():
    return os.path.join(user_dir(), DB_FILENAME)


def writing_path(seq=0):
    return os.path.join(user_dir(), "writing_%d.png" % (seq % 4))


def setup_font():
    """注册随包自带的中文字体。Kivy 默认 Roboto 不含汉字，不注册会显示方块。

    Android 打包时 assets/fonts/wqy-microhei.ttf 会被打进 APK；
    桌面调试优先用同目录字体，找不到再回退系统字体。
    """
    from kivy.core.text import LabelBase

    candidates = [
        os.path.join(assets_dir(), "fonts", "wqy-microhei.ttf"),
        os.path.join(assets_dir(), "fonts", "wqy-microhei.ttc"),
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/system/fonts/NotoSansCJK-Regular.ttc",
        "/system/fonts/DroidSansFallback.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                LabelBase.register(name="CJK", fn_regular=path)
                return "CJK"
            except Exception:
                continue
    return "Roboto"  # 兜底不崩，README 中提示需自带字体


FONT = "Roboto"  # main.py 启动时会被 setup_font() 覆盖
