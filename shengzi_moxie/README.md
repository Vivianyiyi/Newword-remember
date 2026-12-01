<img width="1111" height="912" alt="image" src="https://github.com/user-attachments/assets/5c25d4cf-519b-4e75-a5e8-17fa6b6dadf0" /># 生字默写小助手（小学一年级语文）

家长导入生字词库，孩子独立听音 → 田字格手写 → 提交 → 看对错。
Python + Kivy，可打包为 Android APK。

## 目录结构

```
shengzi_moxie/
├── main.py                    # APP 入口：ScreenManager 与切页刷新
├── core/
│   ├── config.py              # 配色/字号/路径/中文字体注册
│   ├── store.py               # 词库 CRUD、导入、持久化、抽题、重置（核心逻辑）
│   ├── audio.py               # 本地音频 + 慢速 TTS + 降级提示
│   └── recognize.py           # 手写识别可插拔接口 + 家长确认兜底
├── ui/
│   ├── widgets.py             # 大按钮 / 长按入口 / 田字格画板 / 弹窗动效
│   └── screens.py             # 首页 / 词库管理 / 默写 / 家长确认 / 全部完成
├── assets/
│   └── fonts/wqy-microhei.ttf # 随包中文字体（缺它中文会显示方块）
├── data/
│   ├── words_sample.csv       # 标准示例（20 字）
│   ├── words_with_audio.csv   # 带音频路径的示例
│   └── words_edge_cases.csv   # 重复/非法/空行/音频丢失 边界演示
├── requirements.txt           # 桌面调试依赖
├── buildozer.spec             # Android 打包配置
└── README.md
```

## 桌面运行

```bash
cd shengzi_moxie
python3 -m pip install -r requirements.txt
python3 main.py          # 窗口按手机竖屏尺寸显示，鼠标可模拟手写
```

Linux 无桌面环境时：`xvfb-run -a python3 main.py`。

首次进入词库为空：首页**长按 1 秒**「家长入口」→「载入示例词库」即可开始。

## 导入格式

CSV（UTF-8，带不带 BOM 均可；也支持 GBK、分号/制表符分隔）：

```csv
汉字,读音,音频
天,tiān,
地,dì,
春,chūn,/storage/emulated/0/Download/audio/chun.wav
```

- `汉字` **必填**：1~6 个汉字，不允许字母/数字/标点/空格（也接受 `hanzi`/`字`）。
- `读音` **必填列**：拼音或任意读音文本，如 `tiān`；也接受 `拼音`/`pinyin`/`reading`。列必须存在，单元格可留空（留空时 TTS 直接朗读汉字）。
- `音频` **可选列**：本地音频绝对路径；也接受 `audio`/`音频文件`。留空或文件不存在 → 自动改用 TTS，并显示提示。

三种导入通道（家长页）：
1. **导入文件**：填绝对路径；桌面可点「浏览…」选择。
2. **粘贴导入**：把表格内容直接粘进输入框，手机端最省事，不依赖文件系统。
3. **载入示例词库**：内置 20 个一年级常用字。

导入是**合并式**：文件内重复字跳过；词库里已有的字跳过并**保留其掌握状态**，所以导入绝不会清空进度。

## 手机打包（Android）

需要 Linux / WSL2 / Ubuntu 虚拟机（或 Buildozer 官方 Docker 镜像）：

```bash
sudo apt install -y python3-pip openjdk-17-jdk autoconf libtool pkg-config \
    zlib1g-dev libncurses5-dev libffi-dev libssl-dev cmake
pip install buildozer cython
cd shengzi_moxie

buildozer -v android debug               # 产物 bin/shengzimoxie-0.1.0-arm64-v8a_armeabi-v7a-debug.apk
buildozer android deploy run logcat      # 数据线连真机安装并看日志
```

首次构建会下载 Android SDK/NDK 和 p4a recipes，耗时较长（30~60 分钟）。
`buildozer.spec` 已把 `py`、`ttf`、`csv`、`png`、`wav/mp3/ogg` 等扩展名纳入源码包。

iOS：用 `kivy-ios` + Xcode（`toolchain build kivy plyer`），代码无需改动；TTS 由 plyer 走
`AVSpeechSynthesizer` 兜底。未在 iOS 实机验证。

## 四处关键逻辑（代码内均有注释）

| 逻辑 | 位置 | 说明 |
|---|---|---|
| 随机抽取 | `core/store.py::pick_next` | 从 `mastered == False` 的池子 `random.choice`，池 > 1 时排除上一题 |
| 已掌握跳过 | `core/store.py::pick_next` | 抽题时直接过滤掉已掌握的字 |
| 全局重置 | `core/store.py::reset_all` | 全 APP 唯一重置入口，只清 `mastered`，需二次确认 |
| 持久化 | `core/store.py::load/save` | JSON 原子写进 `App.user_data_dir`，`on_pause` 返回 True |

进度口径：`第 (已掌握数 + 1) / 词库总数 题`。答错不推进，答对后下一题才 +1。

## 已知限制

见交付说明「已知限制」一节；这里只列与文件相关的两点：

- `assets/fonts/wqy-microhei.ttf` 约 4.5 MB，是必需资源，打包时不要排除 `ttf`。
- Android 10+ 分区存储下，填公共目录路径读 CSV 可能受限，优先用「粘贴导入」。
- APK Build Test
- Build Test 2
- Build Test 3
- - Build Test 4

