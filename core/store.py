"""词库与掌握状态：持久化、CRUD、导入、随机抽题、全局重置。

全 APP 的掌握状态只由本模块读写；除 reset_all() 外没有任何路径会把
mastered 从 True 改回 False。
"""
import csv
import io
import json
import os
import random
import uuid

from . import config as C


HANZI_KEYS = ("汉字", "hanzi", "字", "word")
READ_KEYS = ("读音", "拼音", "pinyin", "reading", "读音文本")
AUDIO_KEYS = ("音频", "音频文件", "audio", "audio_file", "音频路径")


def _new_result():
    return dict(ok=False, added=0, skipped_dup=0, skipped_bad=0,
                kept_mastered=0, msg="")


def _finish(res):
    res["ok"] = True
    res["msg"] = ("导入完成：新增 %d 个，重复跳过 %d 个，非法跳过 %d 个，"
                  "已有 %d 个保留原进度"
                  % (res["added"], res["skipped_dup"],
                     res["skipped_bad"], res["kept_mastered"]))
    return res


class WordStore:
    def __init__(self, path=None):
        self.path = path or C.db_path()
        self.words = []
        self._last_id = None
        self._write_seq = 0
        self.load()

    # ==================== 持久化 ====================
    def load(self):
        """【关键逻辑 4/4：状态本地持久化】

        掌握状态 mastered 与词库存在同一个 JSON 文件里，每次启动只读这里。
        退出 APP、被系统杀进程、切后台、重启都不会丢；
        磁盘文件损坏时备份并从空库继续，避免白屏且家长可重新导入。
        除 reset_all() 外，本模块没有任何代码会把 mastered 批量清零。
        """
        if not os.path.isfile(self.path):
            self.words = []
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.words = [x for x in (self._normalize(w) for w in data.get("words", [])) if x]
        except Exception:
            try:
                os.replace(self.path, self.path + ".bak")
            except Exception:
                pass
            self.words = []

    def save(self):
        """原子写：先写 .tmp 再 replace，防止写到一半被杀导致进度回退。"""
        tmp = self.path + ".tmp"
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"version": 1, "words": self.words}, f,
                      ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    @staticmethod
    def _normalize(w):
        try:
            return {
                "id": str(w.get("id") or uuid.uuid4().hex[:8]),
                "hanzi": str(w["hanzi"]).strip(),
                "reading": str(w.get("reading") or "").strip(),
                "audio": str(w.get("audio") or "").strip(),
                "mastered": bool(w.get("mastered", False)),
            }
        except Exception:
            return None

    # ==================== 查询 ====================
    def all(self):
        return list(self.words)

    def total(self):
        return len(self.words)

    def mastered_count(self):
        return sum(1 for w in self.words if w["mastered"])

    def remaining(self):
        # 未掌握题目池的大小，也是进度条的分母来源
        return sum(1 for w in self.words if not w["mastered"])

    def get(self, wid):
        return next((w for w in self.words if w["id"] == wid), None)

    @staticmethod
    def validate(hanzi):
        h = (hanzi or "").strip()
        if not h:
            return False, "汉字不能为空", ""
        if not C.HANZI_RE.match(h):
            return False, "只能填 1~6 个汉字，不能含字母/数字/标点/空格", ""
        return True, "", h

    # ==================== 增删改 ====================
    def add(self, hanzi, reading="", audio=""):
        ok, msg, h = self.validate(hanzi)
        if not ok:
            return False, msg
        if any(w["hanzi"] == h for w in self.words):
            return False, "「%s」已在词库中" % h
        if len(self.words) >= C.MAX_WORDS:
            return False, "最多支持 %d 个字" % C.MAX_WORDS
        self.words.append({"id": uuid.uuid4().hex[:8], "hanzi": h,
                           "reading": (reading or "").strip(),
                           "audio": (audio or "").strip(),
                           "mastered": False})  # 新字一律「未掌握」
        self.save()
        return True, "已添加"

    def update(self, wid, hanzi, reading, audio):
        w = self.get(wid)
        if not w:
            return False, "条目不存在"
        ok, msg, h = self.validate(hanzi)
        if not ok:
            return False, msg
        if any(x["hanzi"] == h and x["id"] != wid for x in self.words):
            return False, "「%s」已存在" % h
        # 只改内容字段，绝不触碰 mastered：
        # 编辑词库属于「非重置操作」，不能改变任何进度
        w.update(hanzi=h, reading=(reading or "").strip(), audio=(audio or "").strip())
        self.save()
        return True, "已保存"

    def delete(self, wid):
        self.words = [w for w in self.words if w["id"] != wid]
        if self._last_id == wid:
            self._last_id = None
        self.save()

    def clear_words(self):
        """清空词库（家长显式二次确认后调用）。这是「重建词库」，
        不是进度重置：删除的是条目本身，进度重置仍只有 reset_all 一个入口。"""
        self.words = []
        self._last_id = None
        self.save()

    # ==================== 导入 ====================
    def import_csv(self, path):
        """从文件路径导入。缺列 / 编码异常 / 空文件都返回明确 msg，不抛异常。"""
        res = _new_result()
        if not path or not os.path.isfile(path):
            res["msg"] = "找不到导入文件：%s" % (path or "(空路径)")
            return res
        rows = None
        for enc in ("utf-8-sig", "utf-8", "gbk"):
            try:
                with open(path, "r", encoding=enc, newline="") as f:
                    rows = self._rows_from_file(f)
                break
            except UnicodeDecodeError:
                continue
            except Exception as e:
                res["msg"] = "读取文件失败：%s" % e
                return res
        if rows is None:
            res["msg"] = "文件编码无法识别，请用 UTF-8 或 GBK 另存"
            return res
        if isinstance(rows, str):        # 表头校验的错误信息
            res["msg"] = rows
            return res
        self._merge(rows, res)
        self.save()
        return _finish(res)

    def import_text(self, text):
        """手机端最实用通道：家长把表格内容直接粘贴进来，不依赖文件系统。"""
        res = _new_result()
        s = (text or "").strip().lstrip("\ufeff")
        if not s:
            res["msg"] = "内容为空，请先粘贴 CSV 内容"
            return res
        first = s.splitlines()[0]
        delim = max((",", "\t", ";"), key=lambda d: first.count(d))
        if first.count(delim) == 0:
            delim = ","
        try:
            rows = list(csv.DictReader(io.StringIO(s), delimiter=delim))
            fields = self._clean_fields(rows[0].keys() if rows else [])
            bad = self._check_fields(fields)
            if bad:
                res["msg"] = bad
                return res
        except Exception as e:
            res["msg"] = "解析失败：%s" % e
            return res
        self._merge(rows, res)
        self.save()
        return _finish(res)

    def _rows_from_file(self, f):
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(f, dialect=dialect)
        fields = self._clean_fields(reader.fieldnames or [])
        bad = self._check_fields(fields)
        if bad:
            return bad
        reader.fieldnames = fields
        return list(reader)

    @staticmethod
    def _clean_fields(fields):
        return [(x or "").strip().lstrip("\ufeff") for x in fields]

    @staticmethod
    def _check_fields(fields):
        keys = set(fields)
        has_h = bool(keys & set(HANZI_KEYS))
        has_r = bool(keys & set(READ_KEYS))
        if not has_h or not has_r:
            return ("导入失败：表头必须包含「汉字」和「读音」两列"
                    "（可选「音频」）。当前表头：%s"
                    % (", ".join(fields) or "空文件/无表头"))
        return None

    @staticmethod
    def _pick(row, keys):
        for k in keys:
            v = row.get(k)
            if v not in (None, ""):
                return str(v).strip()
        return ""

    def _merge(self, rows, res):
        """合并式导入：文件内重复字跳过；词库已有字跳过并【保留 mastered】，
        因此导入永远不会重置进度（唯一重置入口是 reset_all）。"""
        seen = set()
        for row in rows:
            if not isinstance(row, dict):
                res["skipped_bad"] += 1
                continue
            row = {str(k).strip().lstrip("\ufeff"): ("" if v is None else str(v).strip())
                   for k, v in row.items()}
            h = self._pick(row, HANZI_KEYS)
            ok, _msg, h = self.validate(h)
            if not ok:
                res["skipped_bad"] += 1      # 非法字符 / 空行 / 非汉字，跳过但继续
                continue
            if h in seen:
                res["skipped_dup"] += 1      # 文件内重复字
                continue
            seen.add(h)
            reading = self._pick(row, READ_KEYS)
            audio = self._pick(row, AUDIO_KEYS)
            exist = next((w for w in self.words if w["hanzi"] == h), None)
            if exist:
                res["kept_mastered"] += 1
                if reading and reading != exist["reading"]:
                    exist["reading"] = reading
                if audio and audio != exist["audio"]:
                    exist["audio"] = audio
                continue
            if self.total() >= C.MAX_WORDS:
                res["skipped_bad"] += 1
                continue
            self.words.append({"id": uuid.uuid4().hex[:8], "hanzi": h,
                               "reading": reading, "audio": audio,
                               "mastered": False})
            res["added"] += 1

    # ==================== 默写核心 ====================
    def pick_next(self):
        """【关键逻辑 1/4：随机抽取】【关键逻辑 2/4：已掌握跳过】

        题目池 = 所有 mastered == False 的条目。已掌握的字在这里被直接过滤掉，
        之后任何一次抽题都不会再出现（除非走 reset_all）。
        池为空返回 None → 切到「全部完成」总结页。
        池 > 1 时排除刚做过的那一题，避免同一个错字连续出现；只剩 1 个字时
        允许连续出现，保证「仅 1 个字」的边界也能正常反复练。
        """
        pool = [w for w in self.words if not w["mastered"]]
        if not pool:
            return None
        if len(pool) > 1 and self._last_id:
            others = [w for w in pool if w["id"] != self._last_id]
            if others:
                pool = others
        w = random.choice(pool)
        self._last_id = w["id"]
        return w

    def mark_mastered(self, wid):
        """答对 → 标记「已掌握」并立即落盘；此后 pick_next 会跳过它。"""
        w = self.get(wid)
        if w and not w["mastered"]:
            w["mastered"] = True
            self.save()

    def keep_unmastered(self, wid):
        """答错 → 保持「未掌握」：刻意什么都不做，条目继续留在抽题池，
        下一轮仍可能被随机抽到。不写盘、不改状态，避免误把它挪出池子。"""
        return None

    def reset_all(self):
        """【关键逻辑 3/4：全局重置 —— 全 APP 唯一重置入口】

        只把 mastered 全部置 False；不删词库、不删读音/音频、不改 id。
        仅由「所有重新开始」按钮经二次确认后调用。
        重启 APP、切后台、导入文件、增删改条目、清空词库都不会调用本方法，
        因此除该按钮外任何操作都不会清空掌握进度。
        """
        for w in self.words:
            w["mastered"] = False
        self._last_id = None
        self.save()
