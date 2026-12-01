[app]
# ------------------------------------------------------------------
# 应用信息
# ------------------------------------------------------------------
title = 生字默写小助手
package.name = shengzimoxie
package.domain = org.example          # 最终包名 org.example.shengzimoxie

# ------------------------------------------------------------------
# 源码与资源
# include_exts 会递归扫描 source.dir，字体 / 词库 / 音频均在内，
# 无需再写 source.include_patterns
# ------------------------------------------------------------------
source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,json,ttf,ttc,otf,csv,wav,mp3,ogg
source.exclude_dirs = .git,__pycache__,venv,.venv,tests,bin,.userdata,.buildozer
source.exclude_patterns = *~

version = 0.1.0
android.numeric_version = 1           # 每次发版手动 +1，别让 p4a 从版本号猜

# ------------------------------------------------------------------
# p4a recipes（只认这里，不认 requirements.txt）
# kivy 锁版本，与 requirements.txt 的 <3 对齐，防止拉到 3.x 换 SDL3
# pyjnius：直调 Android TextToSpeech 慢速朗读
# plyer：文件选择器与 TTS 兜底
# pyttsx3 / pytesseract 仅桌面可选，不进包；core/ 中须函数内惰性导入
# ------------------------------------------------------------------
requirements = python3,kivy==2.3.0,plyer,pyjnius

orientation = portrait
fullscreen = 0

# 仓库目前的 assets/ 只有 fonts/wqy-microhei.ttf，没有图标与启动图。
# 保持注释；等放入 512×512 PNG 后再取消注释，否则构建会因文件不存在报错。
# icon.filename = %(source.dir)s/assets/icon.png
# presplash.filename = %(source.dir)s/assets/splash.png

# ------------------------------------------------------------------
# Android 工具链（本地 / CI 自测路线）
# ------------------------------------------------------------------
p4a.branch = master
android.api = 31
android.minapi = 21
android.ndk = 25b
android.ndk_api = 21
android.archs = arm64-v8a             # 先单架构出包，验证通过再加 armeabi-v7a

# Android 10+ 分区存储下该权限对 Download 目录无效，Android 13+ 已改为
# READ_MEDIA_*。词库导入走「粘贴导入 / SAF 文件选择器」，故不声明权限。
# 若 core/ 里确实直接读公共目录绝对路径，取消下一行注释：
# android.permissions = READ_EXTERNAL_STORAGE

android.allow_backup = True

# CI 无 TTY，必须自动接受 SDK 许可协议；仅用于自动化环境
android.accept_sdk_license = True

# ------------------------------------------------------------------
# 上架路线（2026-08-31 起 Play 要求新应用/更新以 API 36 为目标）
# 把上面工具链 5 行替换为：
#   p4a.branch = develop
#   android.api = 36
#   android.ndk = 29
#   android.minapi = 21
#   android.archs = arm64-v8a
# 并把 workflow 的 setup-python 改 3.14、buildozer 换 git master 版 +
# Cython 0.29.34 + Rust，详见文末说明。
# ------------------------------------------------------------------

[buildozer]
log_level = 2
warn_on_root = 1
