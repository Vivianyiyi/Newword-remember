"""可复用控件：大按钮、长按家长入口、田字格手写画板、反馈/确认弹窗。

全部用纯 Python 构建（不依赖 .kv 文件），避免打包时漏掉 kv 资源导致白屏。
"""
import os
import random

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.graphics import (Color, Ellipse, Line, Rectangle, RoundedRectangle)
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import escape_markup

from core import config as C


def _rounded_bg(widget, rgba, radius=22):
    widget.canvas.before.clear()
    with widget.canvas.before:
        widget._bg_color = Color(*rgba)
        widget._bg_rect = RoundedRectangle(pos=widget.pos, size=widget.size,
                                           radius=[dp(radius)])

    def _sync(_w, _v):
        widget._bg_rect.pos = widget.pos
        widget._bg_rect.size = widget.size

    widget.bind(pos=_sync, size=_sync)


class BigButton(Button):
    """超大、高对比、圆角纯色按钮。style: primary|second|danger|ghost"""

    def __init__(self, text="", style="primary", font_size=None, height=None, **kw):
        kw.setdefault("markup", True)
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(height or C.BTN_H))
        kw.setdefault("font_size", font_size or C.FS_BODY)
        super().__init__(text=text, **kw)
        self.font_name = C.FONT
        self.bold = True
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)   # 背景由 canvas.before 自绘
        self.color = C.COL_INK if style in ("primary",) else C.COL_WHITE
        base = {
            "primary": C.COL_PRIMARY,
            "second": C.COL_SECOND,
            "danger": C.COL_DANGER,
            "ghost": C.COL_CARD_2,
        }[style]
        down = {
            "primary": C.COL_PRIMARY_DOWN,
            "second": C.COL_SECOND_DOWN,
            "danger": (0.76, 0.24, 0.22, 1),
            "ghost": C.COL_CARD,
        }[style]
        self._base, self._down = base, down
        _rounded_bg(self, base)
        self.bind(on_press=self._on_down, on_release=self._on_up)

    def _set_bg(self, rgba):
        if hasattr(self, "_bg_color"):
            self._bg_color.rgba = rgba

    def _on_down(self, *_):
        self._set_bg(self._down)

    def _on_up(self, *_):
        self._set_bg(self._base)


class LongPressButton(BigButton):
    """家长入口：需长按 hold_time 秒才触发，短按无效，防孩子误触。"""

    def __init__(self, hold_time=1.2, on_long_press=None, **kw):
        super().__init__(**kw)
        self.hold_time = hold_time
        self._cb = on_long_press
        self._ev = None
        self._fired = False

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self._fired = False
            self._cancel()
            self._ev = Clock.schedule_once(self._fire, self.hold_time)
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        self._cancel()
        if self._fired:
            self._fired = False
            self.state = "normal"
            self._set_bg(self._base)
            return True                       # 已消费，不再触发普通点击
        return super().on_touch_up(touch)

    def _fire(self, _dt):
        self._ev = None
        self._fired = True
        self.state = "normal"
        self._set_bg(self._base)
        if self._cb:
            self._cb()

    def _cancel(self):
        if self._ev:
            self._ev.cancel()
            self._ev = None


class TianziGeBoard(Widget):
    """大号田字格手写画板：采集触控轨迹并实时绘制，可导出 PNG 给家长看。"""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.strokes = []
        self._gline = None
        self.stroke_w = dp(11)
        self.bind(pos=self._draw_grid, size=self._draw_grid)
        self._draw_grid()

    def _draw_grid(self, *_):
        self.canvas.before.clear()
        x, y, w, h = self.x, self.y, self.width, self.height
        pad = dp(4)
        cx, cy = x + w / 2.0, y + h / 2.0
        with self.canvas.before:
            Color(*C.COL_PAPER)
            Rectangle(pos=(x, y), size=(w, h))
            Color(*C.COL_GRID)
            Line(rectangle=(x + pad, y + pad, w - 2 * pad, h - 2 * pad),
                 width=dp(3))
            # 田字格：横、竖两条虚线中线
            Line(points=[x + pad, cy, x + w - pad, cy], width=dp(1.8),
                 dash_length=dp(9), dash_offset=dp(5))
            Line(points=[cx, y + pad, cx, y + h - pad], width=dp(1.8),
                 dash_length=dp(9), dash_offset=dp(5))

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        if getattr(touch, "is_mouse_scrolling", False):
            return False
        touch.grab(self)
        with self.canvas:
            Color(*C.COL_INK)
            self._gline = Line(points=[touch.x, touch.y], width=self.stroke_w,
                               joint="round")
        self.strokes.append([(touch.x, touch.y)])
        return True

    def on_touch_move(self, touch):
        if touch.grab_current is not self:
            return False
        self.strokes[-1].append((touch.x, touch.y))
        flat = []
        for px, py in self.strokes[-1]:
            flat.extend((px, py))
        if self._gline is not None:
            self._gline.points = flat
        return True

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return False
        touch.ungrab(self)
        if self.strokes and len(self.strokes[-1]) == 1:
            # 只点了一下：补一个圆点，避免笔迹看不见
            px, py = self.strokes[-1][0]
            r = self.stroke_w / 2.0
            with self.canvas:
                Color(*C.COL_INK)
                Ellipse(pos=(px - r, py - r), size=(2 * r, 2 * r))
        self._gline = None
        return True

    def clear(self):
        self.strokes = []
        self._gline = None
        self.canvas.clear()      # 只清笔迹层，canvas.before 的田字格保留

    def has_stroke(self):
        return bool(self.strokes)

    def export_png(self, path):
        try:
            self.export_to_png(path)
            return path if os.path.isfile(path) else None
        except Exception:
            return None


def label(text, size=None, color=None, bold=True, wrap=False, **kw):
    kw.setdefault("markup", True)
    kw.setdefault("halign", "center")
    kw.setdefault("valign", "middle")
    lab = Label(text=text, font_size=size or C.FS_BODY,
                color=color or C.COL_WHITE, font_name=C.FONT, **kw)
    if wrap:
        # 长提示按宽度自动换行，并让高度跟着内容长，避免被裁掉
        lab.bind(size=lambda _w, _v: setattr(lab, "text_size", (lab.width, None)))
        lab.bind(texture_size=lambda _w, tv: setattr(lab, "height",
                                                     max(dp(56), tv[1] + dp(10))))
    else:
        lab.bind(size=lambda _w, _v: setattr(lab, "text_size", lab.size))
    return lab


def field(hint, text="", multiline=False, **kw):
    kw.setdefault("size_hint_y", None)
    kw.setdefault("height", dp(230 if multiline else 62))
    return TextInput(text=text, hint_text=hint, multiline=multiline,
                     font_name=C.FONT, font_size=C.FS_SMALL,
                     foreground_color=C.COL_INK, background_color=(1, 1, 1, 1),
                     padding=(dp(14), dp(14)), **kw)


def card(orientation="vertical", padding=20, spacing=14, rgba=None, **kw):
    box = BoxLayout(orientation=orientation, padding=dp(padding),
                    spacing=dp(spacing), **kw)
    _rounded_bg(box, rgba or C.COL_CARD)
    return box


# ---------------- 弹窗 ----------------
def _popup_base(height=430):
    mv = ModalView(size_hint=(0.92, None), height=dp(height),
                   auto_dismiss=False, background="",
                   background_color=(0, 0, 0, 0),
                   pos_hint={"center_x": 0.5, "center_y": 0.5})
    box = card(padding=24, spacing=18, rgba=C.COL_CARD_2)
    mv.add_widget(box)
    return mv, box


def toast(msg, seconds=2.2):
    """轻提示：自动消失，用于孩子端（不会卡流程）。"""
    mv = ModalView(size_hint=(0.86, None), height=dp(150), auto_dismiss=True,
                   background="", background_color=(0, 0, 0, 0))
    box = card(padding=18, spacing=8, rgba=C.COL_CARD_2)
    box.add_widget(label(escape_markup(str(msg)), C.FS_BODY, C.COL_WHITE))
    mv.add_widget(box)
    mv.open()
    Clock.schedule_once(lambda _dt: mv.dismiss(), seconds)
    return mv


def info_popup(title, msg):
    """家长操作结果 / 错误：需点「知道了」，确保信息被看到。"""
    mv, box = _popup_base(400)
    box.add_widget(label(escape_markup(str(title)), C.FS_TITLE, C.COL_PRIMARY))
    box.add_widget(label(escape_markup(str(msg)), C.FS_SMALL, C.COL_SUB))
    box.add_widget(BigButton("知道了", "primary", on_release=lambda *_: mv.dismiss()))
    mv.open()
    return mv


def confirm_popup(title, msg, on_yes, yes_text="确定"):
    """二次确认（所有重新开始 / 清空词库 专用）。"""
    mv, box = _popup_base(420)
    box.add_widget(label(escape_markup(str(title)), C.FS_TITLE, C.COL_PRIMARY))
    box.add_widget(label(escape_markup(str(msg)), C.FS_SMALL, C.COL_SUB))
    row = BoxLayout(spacing=dp(14), size_hint_y=None, height=dp(C.BTN_H))
    row.add_widget(BigButton("取消", "ghost", on_release=lambda *_: mv.dismiss()))

    def _yes(*_):
        mv.dismiss()
        on_yes()

    row.add_widget(BigButton(yes_text, "danger", on_release=_yes))
    box.add_widget(row)
    mv.open()
    return mv


PRAISES = ("太棒啦！", "写得真工整！", "记住这个字啦！", "又学会一个！",
           "进步好快呀！", "真厉害，继续加油！")


def show_feedback(ok, entry, on_next, auto_seconds=2.0):
    """判卷反馈：醒目对错 + 正向鼓励 + 轻动效 + 可选音效 + 进入下一题。"""
    app = App.get_running_app()
    try:
        app.speaker.play_feedback(ok)
    except Exception:
        pass

    mv, box = _popup_base(470)
    _rounded_bg(box, C.COL_OK if ok else C.COL_BAD, radius=28)

    if ok:
        head = label("[b]✓  正确！[/b]", C.FS_HUGE, C.COL_WHITE)
        box.add_widget(head)
        box.add_widget(label(random.choice(PRAISES), C.FS_BIG, C.COL_WHITE))
        box.add_widget(label("这个字已掌握，以后不再出现～", C.FS_SMALL, C.COL_WHITE))
    else:
        box.add_widget(label("[b]再练一次[/b]", C.FS_TITLE, C.COL_WHITE))
        box.add_widget(label("正确答案是", C.FS_SMALL, C.COL_WHITE))
        big = label(entry.get("hanzi", ""), "92sp", C.COL_WHITE)
        box.add_widget(big)
        reading = (entry.get("reading") or "").strip()
        if reading:
            box.add_widget(label(reading, C.FS_SMALL, C.COL_WHITE))
        box.add_widget(label("还没掌握，待会儿会再考到哦", C.FS_SMALL, C.COL_WHITE))
        head = big

    done = {"fired": False}

    def _next(*_):
        if done["fired"]:
            return
        done["fired"] = True
        mv.dismiss()
        on_next()

    box.add_widget(BigButton("下一题 →", "primary", font_size=C.FS_BIG,
                             on_release=_next))
    mv.open()
    # 轻动效：闪一下 + 放大回弹（单一动画序列，避免属性竞争）
    head.opacity = 0.35
    base_fs = head.font_size
    (Animation(opacity=1, duration=0.22) +
     Animation(font_size=base_fs * 1.10, duration=0.16) +
     Animation(font_size=base_fs, duration=0.18)).start(head)
    Clock.schedule_once(_next, auto_seconds + (0.6 if not ok else 0))
    return mv
