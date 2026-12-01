"""读音播放：本地音频优先 → 慢速 TTS → 明确的降级提示（绝不白屏）。

优先级：
1) 条目带 audio 且文件存在 → SoundLoader 播放该文件；
2) 没有音频 / 音频丢失 → TTS 朗读「读音文本(拼音)」，再退而朗读汉字；
3) TTS 不可用（无引擎 / 无中文语音包 / 无网络）→ 返回可显示的提示文案，
   让家长照着拼音读给孩子听；提示里只出现拼音，不出现汉字，避免泄题。
"""
import os

from kivy.core.audio import SoundLoader
from kivy.logger import Logger
from kivy.utils import platform

from . import config as C


class SpeechUnavailable(Exception):
    pass


class Speaker:
    def __init__(self):
        self._sound = None
        self._tts = None           # Android: dict holder / plyer: facade / 桌面: engine
        self._tts_kind = "none"
        self._queue_flush = 0
        self._init_tts()

    # ---------------- 本地音频 ----------------
    def play_file(self, path):
        if not path or not os.path.isfile(path):
            return False, "音频文件找不到或路径不可读"
        try:
            self.stop()
            snd = SoundLoader.load(path)
            if snd is None:
                return False, "音频格式不支持（建议 mp3 / wav / ogg）"
            self._sound = snd
            snd.play()
            return True, ""
        except Exception as e:
            return False, "播放失败：%s" % e

    def stop(self):
        try:
            if self._sound:
                self._sound.stop()
                self._sound.unload()
        except Exception:
            pass
        self._sound = None

    # ---------------- TTS 初始化（多级回落） ----------------
    def _init_tts(self):
        if platform == "android":
            try:
                self._init_android_tts(0.70)   # 0.7 倍速 = 偏慢，适合一年级
                self._tts_kind = "android"
                return
            except Exception as e:
                Logger.warning("Speaker: Android TTS unavailable: %s" % e)
        # 回落 1（桌面优先）：pyttsx3 离线且能设置慢速，最贴合「语速偏慢」
        try:
            import pyttsx3
            eng = pyttsx3.init()
            eng.setProperty("rate", max(90, int(eng.getProperty("rate") * 0.7)))
            self._tts = eng
            self._tts_kind = "pyttsx3"
            return
        except Exception:
            pass
        # 回落 2：plyer（iOS AVSpeech / Linux espeak / Windows sapi）
        try:
            from plyer import tts as plyer_tts
            self._tts = plyer_tts
            self._tts_kind = "plyer"
            return
        except Exception:
            pass
        self._tts_kind = "none"

    def _init_android_tts(self, rate):
        """用 pyjnius 直接调 android.speech.tts.TextToSpeech，以便设置语速。
        初始化是异步的：未 ready 时先入队，onInit 后统一 flush。
        """
        from jnius import autoclass, PythonJavaClass, java_method

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        TTS = autoclass("android.speech.tts.TextToSpeech")
        Locale = autoclass("java.util.Locale")
        self._queue_flush = TTS.QUEUE_FLUSH
        holder = {"engine": None, "ready": False, "queue": []}

        class _OnInit(PythonJavaClass):
            __javainterfaces__ = ["android/speech/tts/TextToSpeech$OnInitListener"]
            __javacontext__ = "app"

            @java_method("(I)V")
            def onInit(self, status):
                if status != 0:            # TextToSpeech.SUCCESS == 0
                    return
                eng = holder["engine"]
                if eng is None:            # 极端竞态：回调早于赋值
                    return
                try:
                    eng.setLanguage(Locale.CHINESE)
                    eng.setSpeechRate(rate)
                    eng.setPitch(1.0)
                except Exception as e:
                    Logger.warning("Speaker: TTS config: %s" % e)
                holder["ready"] = True
                for text in holder["queue"]:
                    try:
                        eng.speak(text, TTS.QUEUE_FLUSH, None, "szmx")
                    except Exception:
                        pass
                holder["queue"] = []

        holder["engine"] = TTS(PythonActivity.mActivity, _OnInit())
        self._tts = holder

    @property
    def tts_available(self):
        return self._tts_kind != "none"

    @property
    def tts_kind(self):
        return self._tts_kind

    def speak(self, text, slow=True):
        """朗读；任何失败抛 SpeechUnavailable，由 UI 显示降级提示。"""
        text = (text or "").strip()
        if not text:
            raise SpeechUnavailable("没有可朗读的文本")
        if self._tts_kind == "none" or self._tts is None:
            raise SpeechUnavailable("未检测到语音引擎")
        try:
            if self._tts_kind == "android":
                h = self._tts
                if h["ready"]:
                    h["engine"].speak(text, self._queue_flush, None, "szmx")
                else:
                    h["queue"].append(text)
                    h["queue"] = h["queue"][-5:]   # 防无限堆积
            elif self._tts_kind == "plyer":
                self._tts.speak(text)
            else:
                if slow:
                    r = self._tts.getProperty("rate")
                    self._tts.setProperty("rate", max(80, int(r * 0.75)))
                self._tts.say(text)
                self._tts.runAndWait()
        except Exception as e:
            raise SpeechUnavailable(str(e))

    # ---------------- 统一入口 ----------------
    def play_entry(self, entry):
        """返回 (ok, source, hint)。hint 为「需要显示给家长的提示」，
        成功且无异常时为空串。hint 中绝不出现汉字本身。"""
        reading = (entry.get("reading") or "").strip()
        hint_reading = reading or "（本条未填读音，请到词库补填）"
        audio = (entry.get("audio") or "").strip()

        if audio:
            ok, why = self.play_file(audio)
            if ok:
                return True, "audio", ""
            # 音频文件丢失：继续尝试 TTS，并把原因带回给家长
            if self._speak_any(entry):
                return True, "tts", "音频找不到（%s），已改用语音朗读" % why
            return False, "none", ("音频找不到（%s），本机也没有可用语音；"
                                   "请家长读给孩子听 → %s" % (why, hint_reading))

        if self._speak_any(entry):
            return True, "tts", ""
        return False, "none", ("语音暂不可用（无引擎/无中文语音包/未联网）；"
                               "请家长读给孩子听 → %s" % hint_reading)

    def _speak_any(self, entry):
        """优先朗读拼音，拼音为空才朗读汉字（听的是读音，不算显示答案）。"""
        for text in ((entry.get("reading") or "").strip(),
                     (entry.get("hanzi") or "").strip()):
            if not text:
                continue
            try:
                self.speak(text)
                return True
            except SpeechUnavailable as e:
                Logger.warning("Speaker: TTS failed: %s" % e)
                break
        return False

    # ---------------- 轻音效（可选） ----------------
    def play_feedback(self, ok=True):
        """assets/correct.wav / wrong.wav 存在才播；缺失就静默跳过，不报错。"""
        name = "correct.wav" if ok else "wrong.wav"
        path = os.path.join(C.assets_dir(), name)
        if os.path.isfile(path):
            self.play_file(path)
