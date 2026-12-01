"""五个页面：首页 / 词库管理(家长) / 默写 / 家长确认 / 全部完成。

界面文案刻意只使用随包中文字体确定覆盖的字形，避免出现豆腐块。
"""
import os

from kivy.app import App
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.utils import escape_markup

from core import config as C
from core.recognize import judge
from .widgets import (BigButton, LongPressButton, TianziGeBoard, _popup_base,
                      card, confirm_popup, field, info_popup, label,
                      show_feedback, toast)


def app():
    return App.get_running_app()


# ==================================================================
# 首页（孩子）
# ==================================================================
class HomeScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        root = BoxLayout(orientation="vertical", padding=dp(26), spacing=dp(18))
        root.add_widget(label("生字默写", C.FS_HUGE, C.COL_PRIMARY,
                              size_hint_y=None, height=dp(110)))
        root.add_widget(label("听一听 · 写一写", C.FS_BODY, C.COL_SUB,
                              size_hint_y=None, height=dp(50)))

        stat = card(padding=20, spacing=8, size_hint_y=None, height=dp(160))
        self.progress = label("", C.FS_BIG, C.COL_WHITE)
        self.remain = label("", C.FS_SMALL, C.COL_SUB)
        stat.add_widget(self.progress)
        stat.add_widget(self.remain)
        root.add_widget(stat)

        self.start_btn = BigButton("开始默写", "primary", font_size=C.FS_BIG,
                                   height=C.BTN_H_BIG, on_release=self.start)
        root.add_widget(self.start_btn)
        root.add_widget(BoxLayout(size_hint_y=1))     # 弹性留白

        root.add_widget(label("家长功能需长按进入", C.FS_SMALL, C.COL_SUB,
                              size_hint_y=None, height=dp(40)))
        root.add_widget(LongPressButton(
            text="家长入口（长按 1 秒）", style="ghost",
            font_size=C.FS_SMALL, height=76, hold_time=1.0,
            on_long_press=self.open_parent))
        self.add_widget(root)

    def enter_hook(self):
        self.refresh()

    def refresh(self):
        s = app().store
        n, m, r = s.total(), s.mastered_count(), s.remaining()
        self.progress.text = "已掌握 %d / %d 个字" % (m, n)
        if n == 0:
            self.remain.text = "词库还是空的，请长按下方按钮导入生字"
            self.start_btn.text = "先导入生字"
            self.start_btn.disabled = True
        elif r == 0:
            self.remain.text = "全部掌握啦！"
            self.start_btn.text = "看看成绩"
            self.start_btn.disabled = False
        else:
            self.remain.text = "还有 %d 个字要练习" % r
            self.start_btn.text = "开始默写"
            self.start_btn.disabled = False

    def start(self, *_):
        s = app().store
        if s.total() == 0:
            toast("词库是空的，请家长先导入生字")
            return
        if s.remaining() == 0:
            app().go("summary")
            return
        app().go("quiz")

    def open_parent(self):
        app().go("library")


# ==================================================================
# 词库管理（家长，长按进入）
# ==================================================================
class LibraryScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        root = BoxLayout(orientation="vertical", padding=dp(18), spacing=dp(12))

        top = BoxLayout(size_hint_y=None, height=dp(70), spacing=dp(12))
        top.add_widget(label("词库管理（家长）", C.FS_BODY, C.COL_PRIMARY))
        top.add_widget(BigButton("← 返回", "ghost", font_size=C.FS_SMALL,
                                 height=64, size_hint_x=None, width=dp(140),
                                 on_release=lambda *_: app().go("home")))
        root.add_widget(top)

        self.stat = label("", C.FS_SMALL, C.COL_SUB,
                          size_hint_y=None, height=dp(44))
        root.add_widget(self.stat)

        grid = GridLayout(cols=2, spacing=dp(10), size_hint_y=None,
                          height=dp(3 * 72 + 2 * 10))
        specs = [
            ("导入文件", "second", self.import_file_dialog),
            ("粘贴导入", "second", self.paste_dialog),
            ("新增生字", "second", lambda: self.edit_dialog(None)),
            ("载入示例词库", "ghost", self.load_sample),
            ("所有重新开始", "danger", self.reset_all_dialog),
            ("清空词库", "danger", self.clear_dialog),
        ]
        for text, style, cb in specs:
            grid.add_widget(BigButton(text, style, font_size=C.FS_SMALL,
                                      height=72,
                                      on_release=lambda *_a, _c=cb: _c()))
        root.add_widget(grid)

        root.add_widget(label("汉字 · 读音 · 掌握状态", C.FS_SMALL, C.COL_SUB,
                              size_hint_y=None, height=dp(36)))
        self.list_box = GridLayout(cols=1, spacing=dp(8), size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        sv = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        sv.add_widget(self.list_box)
        root.add_widget(sv)
        self.add_widget(root)

    def enter_hook(self):
        self.refresh()

    def refresh(self):
        s = app().store
        self.stat.text = ("共 %d 个字 ｜ 已掌握 %d ｜ 未掌握 %d"
                          % (s.total(), s.mastered_count(), s.remaining()))
        self.list_box.clear_widgets()
        if not s.words:
            self.list_box.add_widget(label("词库为空，点「载入示例词库」或导入 CSV",
                                           C.FS_SMALL, C.COL_SUB,
                                           size_hint_y=None, height=dp(120)))
            return
        for w in s.all():
            row = card(orientation="horizontal", padding=10, spacing=8,
                       rgba=C.COL_CARD_2, size_hint_y=None, height=dp(76))
            row.add_widget(label(w["hanzi"], C.FS_BIG, C.COL_WHITE,
                                 size_hint_x=None, width=dp(78)))
            row.add_widget(label(escape_markup(w["reading"] or "—"),
                                 C.FS_SMALL, C.COL_SUB,
                                 size_hint_x=None, width=dp(130)))
            st = ("✓ 已掌握" if w["mastered"] else "○ 未掌握")
            row.add_widget(label(st, C.FS_SMALL,
                                 C.COL_OK if w["mastered"] else C.COL_SUB))
            row.add_widget(BigButton("改", "ghost", font_size=C.FS_SMALL,
                                     height=58, size_hint_x=None, width=dp(78),
                                     on_release=lambda *_a, _w=w: self.edit_dialog(_w)))
            row.add_widget(BigButton("删", "danger", font_size=C.FS_SMALL,
                                     height=58, size_hint_x=None, width=dp(78),
                                     on_release=lambda *_a, _w=w: self.delete(_w)))
            self.list_box.add_widget(row)

    def _report(self, res):
        info_popup("导入结果" if res["ok"] else "导入未完成", res["msg"])
        self.refresh()

    # ---------- 导入文件 ----------
    def import_file_dialog(self):
        mv, box = _popup_base(500)
        box.add_widget(label("导入 CSV 文件", C.FS_TITLE, C.COL_PRIMARY))
        box.add_widget(label("表头：汉字,读音,音频（音频列可省）\n"
                             "手机端请把 CSV 放到 Download 目录后填完整路径，\n"
                             "或直接用「粘贴导入」，无需文件路径。",
                             C.FS_SMALL, C.COL_SUB))
        inp = field("CSV 完整路径，如 /storage/emulated/0/Download/words.csv")
        box.add_widget(inp)

        def _import(*_):
            mv.dismiss()
            self._report(app().store.import_csv(inp.text.strip()))

        row = BoxLayout(spacing=dp(10), size_hint_y=None, height=dp(72))
        row.add_widget(BigButton("浏览…", "ghost", font_size=C.FS_SMALL,
                                 height=72,
                                 on_release=lambda *_: self._browse(inp)))
        row.add_widget(BigButton("导入", "primary", font_size=C.FS_SMALL,
                                 height=72, on_release=_import))
        box.add_widget(row)
        box.add_widget(BigButton("取消", "ghost", font_size=C.FS_SMALL,
                                 on_release=lambda *_: mv.dismiss()))
        mv.open()

    def _browse(self, path_input):
        try:
            from plyer import filechooser
            filechooser.open_file(
                on_selection=lambda sel: self._on_selected(sel, path_input))
        except Exception as e:
            info_popup("无法打开文件选择器",
                       "请直接填写 CSV 完整路径，或改用「粘贴导入」。\n%s" % e)

    @staticmethod
    def _on_selected(selection, path_input):
        if not selection:
            return
        p = selection[0]
        if isinstance(p, (list, tuple)):
            p = p[0]
        p = str(p)
        if p.startswith("content://"):
            info_popup("请改用粘贴导入",
                       "系统返回的是 content:// 分享路径，APP 无法直接读取。"
                       "请把 CSV 放到 Download 后手动填路径，或使用「粘贴导入」。")
            return
        path_input.text = p

    # ---------- 粘贴导入 ----------
    def paste_dialog(self):
        mv, box = _popup_base(560)
        box.add_widget(label("粘贴导入", C.FS_TITLE, C.COL_PRIMARY))
        box.add_widget(label("第一行写表头，后面每行一个字：\n"
                             "汉字,读音,音频", C.FS_SMALL, C.COL_SUB))
        inp = field("汉字,读音,音频\n天,tiān\n地,dì\n人,rén", multiline=True)
        box.add_widget(inp)

        def _import(*_):
            mv.dismiss()
            self._report(app().store.import_text(inp.text))

        box.add_widget(BigButton("导入", "primary", font_size=C.FS_BODY,
                                 on_release=_import))
        box.add_widget(BigButton("取消", "ghost", font_size=C.FS_SMALL,
                                 on_release=lambda *_: mv.dismiss()))
        mv.open()

    def load_sample(self):
        res = app().store.import_csv(os.path.join(C.data_dir(), "words_sample.csv"))
        if not res["ok"]:
            # 打包漏掉示例文件时也不失败，直接内联导入
            res = app().store.import_text(
                "汉字,读音,音频\n天,tiān\n地,dì\n人,rén\n你,nǐ\n我,wǒ\n"
                "他,tā\n上,shàng\n下,xià\n大,dà\n小,xiǎo\n"
                "口,kǒu\n手,shǒu\n日,rì\n月,yuè\n水,shuǐ\n"
                "火,huǒ\n山,shān\n石,shí\n田,tián\n木,mù")
        self._report(res)

    # ---------- 新增 / 修改 ----------
    def edit_dialog(self, entry):
        mv, box = _popup_base(560)
        box.add_widget(label("修改生字" if entry else "新增生字",
                             C.FS_TITLE, C.COL_PRIMARY))
        h = field("汉字（必填，1~6 个汉字）", entry["hanzi"] if entry else "")
        r = field("读音 / 拼音（如 tiān）", entry["reading"] if entry else "")
        a = field("音频文件路径（可留空，留空用语音朗读）",
                  entry["audio"] if entry else "")
        box.add_widget(h)
        box.add_widget(r)
        box.add_widget(a)

        def _save(*_):
            ok, msg = (app().store.update(entry["id"], h.text, r.text, a.text)
                       if entry else app().store.add(h.text, r.text, a.text))
            mv.dismiss()
            if ok:
                self.refresh()
            else:
                info_popup("没能保存", msg)

        box.add_widget(BigButton("保存", "primary", font_size=C.FS_BODY,
                                 on_release=_save))
        box.add_widget(BigButton("取消", "ghost", font_size=C.FS_SMALL,
                                 on_release=lambda *_: mv.dismiss()))
        mv.open()

    def delete(self, entry):
        app().store.delete(entry["id"])
        self.refresh()
        toast("已删除「%s」" % entry["hanzi"])

    # ---------- 全局重置 / 清空 ----------
    def reset_all_dialog(self):
        def _do():
            # 全 APP 唯一的进度重置调用点，且必须经二次确认
            app().store.reset_all()
            self.refresh()
            toast("已全部重新开始，所有生字重新进入抽题池")
            app().go("home")

        confirm_popup(
            "所有重新开始？",
            "会把所有生字的「已掌握」清空，全部重新进入抽题池。\n"
            "词库内容不会删除。此操作不可撤销。",
            _do, yes_text="确定重新开始")

    def clear_dialog(self):
        def _do():
            app().store.clear_words()
            self.refresh()
            toast("词库已清空")

        confirm_popup("清空词库？",
                      "会删除全部生字条目及其掌握状态，需要重新导入才能开始默写。\n"
                      "此操作不可撤销。",
                      _do, yes_text="确定清空")


# ==================================================================
# 默写页（孩子）—— 只给读音，绝不显示汉字
# ==================================================================
class QuizScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        root = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(10))

        head = BoxLayout(size_hint_y=None, height=dp(64), spacing=dp(10))
        self.prog = label("", C.FS_BODY, C.COL_PRIMARY, size_hint_x=0.55)
        self.remain = label("", C.FS_SMALL, C.COL_SUB, size_hint_x=0.45)
        head.add_widget(self.prog)
        head.add_widget(self.remain)
        root.add_widget(head)

        listen = card(padding=14, spacing=8, size_hint_y=None, height=dp(200))
        listen.add_widget(label("仔细听，把字写出来", C.FS_BODY, C.COL_WHITE))
        listen.add_widget(BigButton("再听一次", "second", font_size=C.FS_BIG,
                                    height=dp(84),
                                    on_release=lambda *_: self.play()))
        listen.add_widget(BigButton("听不清？点这里", "ghost",
                                    font_size=C.FS_SMALL, height=dp(54),
                                    on_release=lambda *_: self.show_reading_hint()))
        root.add_widget(listen)

        self.hint_label = label("", C.FS_SMALL, C.COL_PRIMARY, wrap=True,
                                size_hint_y=None, height=dp(60))
        root.add_widget(self.hint_label)

        self.board = TianziGeBoard(size_hint=(1, 1))
        root.add_widget(self.board)

        row = BoxLayout(size_hint_y=None, height=dp(C.BTN_H), spacing=dp(12))
        row.add_widget(BigButton("清空重写", "ghost", font_size=C.FS_BODY,
                                 on_release=lambda *_: self.board.clear()))
        row.add_widget(BigButton("提交", "primary", font_size=C.FS_BIG,
                                 on_release=lambda *_: self.submit()))
        root.add_widget(row)
        self.add_widget(root)

    def enter_hook(self):
        a = app()
        if getattr(a, "rewrite_current", False):
            # 从家长确认页「让孩子重写」回来：保留同一题，只清空画板
            a.rewrite_current = False
            self.board.clear()
            self.update_progress()
            self.play()
        else:
            self.load_next()

    def update_progress(self):
        """进度口径：第 (已掌握数 + 1) / 词库总数 题。
        答错不推进（mastered 不变），答对后下一题才 +1，
        与「已掌握跳过」的抽题逻辑严格一致。"""
        s = app().store
        m, n, r = s.mastered_count(), s.total(), s.remaining()
        self.prog.text = "第 %d / %d 题" % (min(m + 1, n), n)
        self.remain.text = "还剩 %d 个" % r

    def load_next(self):
        a = app()
        entry = a.store.pick_next()          # 已掌握的字在这里被跳过
        if entry is None:
            a.go("summary")                  # 抽题池为空 → 全部完成页
            return
        a.current = entry
        a.current_png = None
        self.board.clear()
        self.hint_label.text = ""
        self.update_progress()
        Clock.schedule_once(lambda _dt: self.play(), 0.30)  # 自动播放读音

    def play(self):
        a = app()
        if not a.current:
            return
        _ok, _src, hint = a.speaker.play_entry(a.current)
        # 降级提示只含拼音、不含汉字；转义避免路径里的 [ ] 被当成 markup
        self.hint_label.text = escape_markup(hint) if hint else ""

    def show_reading_hint(self):
        """TTS 无声 / 缺中文语音包时的兜底入口：给家长看拼音，不显示汉字。"""
        a = app()
        reading = (a.current or {}).get("reading", "").strip()
        msg = ("读音：%s\n请家长读给孩子听。" % reading) if reading else \
              "这一条没有填读音，请到词库补填；也可先让孩子凭听写。"
        info_popup("读音提示（给家长）", msg)
        self.play()

    def submit(self):
        a = app()
        if not a.current:
            return
        if not self.board.has_stroke():
            toast("先写一写再提交哦")
            return
        a.write_seq = getattr(a, "write_seq", 0) + 1
        png = self.board.export_png(C.writing_path(a.write_seq))
        # 截图失败也不卡流程：仍进家长确认页，只是不显示笔迹图
        a.current_png = png
        verdict = judge(a.recognizer, png, a.current["hanzi"])
        if verdict == "auto_correct":
            self.finish_correct()
        else:
            a.go("confirm")                  # 兜底：家长确认 / 手动判对判错

    def finish_correct(self):
        a = app()
        a.store.mark_mastered(a.current["id"])
        show_feedback(True, a.current, on_next=self.load_next)


# ==================================================================
# 家长确认页（手动判对判错，保证流程不被卡住）
# ==================================================================
class ConfirmScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        root = BoxLayout(orientation="vertical", padding=dp(18), spacing=dp(12))
        root.add_widget(label("请家长看一眼", C.FS_TITLE, C.COL_PRIMARY,
                              size_hint_y=None, height=dp(70)))
        root.add_widget(label("孩子写的和正确答案一样吗？", C.FS_BODY, C.COL_SUB,
                              size_hint_y=None, height=dp(50)))

        compare = BoxLayout(spacing=dp(12), size_hint_y=1)
        left = card(padding=10, spacing=8, size_hint_x=0.5)
        left.add_widget(label("孩子写的", C.FS_SMALL, C.COL_SUB,
                              size_hint_y=None, height=dp(40)))
        self.img = Image(fit_mode="contain")
        self.no_img = label("（笔迹截图不可用，\n请直接看屏幕上的字）",
                            C.FS_SMALL, C.COL_SUB,
                            size_hint_y=None, height=dp(90))
        left.add_widget(self.img)
        left.add_widget(self.no_img)
        right = card(padding=10, spacing=8, size_hint_x=0.5, rgba=C.COL_CARD_2)
        right.add_widget(label("正确答案", C.FS_SMALL, C.COL_SUB,
                               size_hint_y=None, height=dp(40)))
        self.answer = label("", C.FS_HUGE, C.COL_PRIMARY)
        self.reading = label("", C.FS_SMALL, C.COL_WHITE,
                             size_hint_y=None, height=dp(48))
        right.add_widget(self.answer)
        right.add_widget(self.reading)
        compare.add_widget(left)
        compare.add_widget(right)
        root.add_widget(compare)

        row = BoxLayout(size_hint_y=None, height=dp(C.BTN_H_BIG), spacing=dp(12))
        row.add_widget(BigButton("写错了", "danger", font_size=C.FS_BIG,
                                 height=C.BTN_H_BIG,
                                 on_release=lambda *_: self.finish_wrong()))
        row.add_widget(BigButton("写对了", "primary", font_size=C.FS_BIG,
                                 height=C.BTN_H_BIG,
                                 on_release=lambda *_: self.finish_correct()))
        root.add_widget(row)

        row2 = BoxLayout(size_hint_y=None, height=dp(64), spacing=dp(12))
        row2.add_widget(BigButton("让孩子重写", "ghost", font_size=C.FS_SMALL,
                                  height=64,
                                  on_release=lambda *_: self.rewrite()))
        row2.add_widget(BigButton("再听一次", "second", font_size=C.FS_SMALL,
                                  height=64,
                                  on_release=lambda *_: self.replay()))
        root.add_widget(row2)
        self.add_widget(root)

    def enter_hook(self):
        a = app()
        entry = a.current or {}
        self.answer.text = entry.get("hanzi", "")
        self.reading.text = (entry.get("reading") or "").strip()
        png = a.current_png
        if png and os.path.isfile(png):
            self.img.opacity = 1
            self.no_img.opacity = 0
            self.img.source = png
            try:
                self.img.reload()      # 文件名轮换 + reload，避开图片缓存
            except Exception:
                pass
        else:
            self.img.opacity = 0
            self.no_img.opacity = 1

    def replay(self):
        if app().current:
            app().speaker.play_entry(app().current)

    def rewrite(self):
        a = app()
        a.rewrite_current = True
        a.go("quiz")

    def finish_correct(self):
        a = app()
        a.store.mark_mastered(a.current["id"])
        show_feedback(True, a.current, on_next=lambda: a.go("quiz"))

    def finish_wrong(self):
        a = app()
        a.store.keep_unmastered(a.current["id"])   # 保持未掌握，留在抽题池
        show_feedback(False, a.current, on_next=lambda: a.go("quiz"))


# ==================================================================
# 全部完成
# ==================================================================
class SummaryScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        root = BoxLayout(orientation="vertical", padding=dp(26), spacing=dp(20))
        root.add_widget(label("★", C.FS_HUGE, C.COL_PRIMARY,
                              size_hint_y=None, height=dp(140)))
        root.add_widget(label("[b]全部完成！[/b]", C.FS_HUGE, C.COL_WHITE,
                              size_hint_y=None, height=dp(110)))
        self.stat = label("", C.FS_BIG, C.COL_SUB,
                          size_hint_y=None, height=dp(80))
        root.add_widget(self.stat)
        root.add_widget(label("每个字都写对啦，真了不起！", C.FS_BODY, C.COL_SUB,
                              size_hint_y=None, height=dp(56)))
        root.add_widget(BoxLayout(size_hint_y=1))
        root.add_widget(BigButton("所有重新开始", "primary",
                                  font_size=C.FS_BIG, height=C.BTN_H_BIG,
                                  on_release=lambda *_: self.reset_all_dialog()))
        root.add_widget(BigButton("回首页", "ghost", font_size=C.FS_BODY,
                                  on_release=lambda *_: app().go("home")))
        self.add_widget(root)

    def enter_hook(self):
        self.stat.text = "%d 个字，全部掌握" % app().store.total()

    def reset_all_dialog(self):
        def _do():
            # 全 APP 唯一的进度重置调用点，且必须经二次确认
            app().store.reset_all()
            toast("已全部重新开始")
            app().go("quiz")

        confirm_popup("所有重新开始？",
                      "清空全部「已掌握」状态，所有生字重新进入抽题池。\n"
                      "词库内容保留。此操作不可撤销。",
                      _do, yes_text="确定重新开始")
