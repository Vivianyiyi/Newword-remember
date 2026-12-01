"""手写内容 → 文本的可插拔识别层，以及判卷分流。

方案结论（详见 README「需求确认与技术方案」）：
一年级字迹 + 田字格 + 离线手机环境，轻量 OCR / 系统手写输入的误判代价
远大于收益，因此【默认不把自动识别当作判卷依据】，主判卷路径是
「保存手写笔迹截图 → 家长确认页目视比对 → 点 ✓/✗」。

本模块仍保留标准接口：将来接入系统手写输入、PaddleOCR-lite、tesseract
等方案时，只需实现 recognize(png_path) -> str；返回 None 表示「不可靠」，
UI 会自动回落到家长确认，流程永远不会被卡住。
"""
import os


class BaseRecognizer:
    name = "base"

    def available(self):
        return False

    def recognize(self, png_path):
        return None


class ParentConfirmRecognizer(BaseRecognizer):
    """默认实现（手机端就用它）：不猜字，交给家长目视比对。
    零依赖、离线可用、对一年级字迹 100% 可靠。"""

    name = "家长确认"

    def available(self):
        return True

    def recognize(self, png_path):
        return None


class OptionalTesseractRecognizer(BaseRecognizer):
    """可选增强：仅桌面端且显式设置 SZMX_ENABLE_OCR=1、并装好
    pytesseract + Pillow + chi_sim 语言包时才生效。

    安全策略：只有识别文本与答案【完全一致】才自动判对；
    识别不一致、为空、抛异常一律回落家长确认，避免把孩子写对的字误判为错。
    """

    name = "可选OCR"

    def __init__(self):
        self._ok = False
        if os.environ.get("SZMX_ENABLE_OCR") == "1":
            try:
                import pytesseract  # noqa: F401
                from PIL import Image  # noqa: F401
                self._ok = True
            except Exception:
                self._ok = False

    def available(self):
        return self._ok

    def recognize(self, png_path):
        if not self._ok or not png_path or not os.path.isfile(png_path):
            return None
        try:
            import pytesseract
            from PIL import Image, ImageOps
            img = Image.open(png_path).convert("L")
            img = ImageOps.autocontrast(img)
            txt = pytesseract.image_to_string(img, lang="chi_sim", config="--psm 10")
            txt = "".join(ch for ch in txt if "\u3400" <= ch <= "\u9fff")
            return txt or None
        except Exception:
            return None   # 语言包缺失、超时等 → 交回家长确认


def build_recognizer():
    """手机打包默认返回 ParentConfirmRecognizer，不引入任何 OCR 依赖。"""
    r = OptionalTesseractRecognizer()
    return r if r.available() else ParentConfirmRecognizer()


def judge(recognizer, png_path, answer):
    """判卷分流：'auto_correct' | 'need_parent'。

    自动识别只用来「确认写对了」，绝不用来「判定写错了」——
    后者会误伤一年级字迹，所以全部交给家长确认。
    """
    try:
        text = recognizer.recognize(png_path)
    except Exception:
        text = None
    if text and answer and text.strip() == answer.strip():
        return "auto_correct"
    return "need_parent"
