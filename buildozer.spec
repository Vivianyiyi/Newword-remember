[app]
# (str) 应用名称
title = 生字默写小助手

# (str) 包名，不含空格和特殊字符
package.name = shengzimoxie
package.domain = org.example.shengzimoxie

# (str) 源码目录
source.dir = .
source.include_exts = py,png,jpg,ttf,ttc,otf,csv,json,wav,mp3,ogg,kv
source.exclude_dirs = tests,bin,.git,.userdata,__pycache__,.venv,venv
source.exclude_patterns = *~

version = 0.1.0

# (list) p4a recipes。pyjnius 用于直接调 Android TextToSpeech 设置慢速；
# plyer 用于文件选择器与 TTS 兜底；两者都不需要联网即可工作。
requirements = python3,kivy,plyer,pyjnius

# 入口固定为 source.dir 下的 main.py（p4a 约定），无需额外配置项

orientation = portrait
fullscreen = 0

# Android 版本
android.api = 35
android.minapi = 24
android.archs = arm64-v8a,armeabi-v7a

# 读取 Download 目录里的 CSV 用（Android 10+ 分区存储下建议用「粘贴导入」）
android.permissions = android.permission.READ_EXTERNAL_STORAGE
android.allow_backup = True

# 中文字体随包打入，避免系统无中文字库时显示方块
# assets/fonts/wqy-microhei.ttf 已在项目内，无需额外配置

[buildozer]
log_level = 2
warn_on_root = 1

# ------------------------------------------------------------------
# 打包命令（在 Linux / WSL2 / Ubuntu 虚拟机 / Docker 中执行）：
#   pip install buildozer
#   buildozer -v android debug          # 生成 bin/*.apk
#   buildozer android deploy run logcat # 真机安装并查看日志
# ------------------------------------------------------------------
