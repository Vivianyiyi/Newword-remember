[app]
# ------------------------------------------------------------------
# 应用信息
# ------------------------------------------------------------------
title = 生字默写小助手
package.name = shengzimoxie
package.domain = org.example

# ------------------------------------------------------------------
# 源码与资源
# include_exts 会递归扫描 source.dir，字体 / 词库 / 音频均在内
# ------------------------------------------------------------------
source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,json,ttf,ttc,otf,csv,wav,mp3,ogg
source.exclude_dirs = .git,__pycache__,venv,.venv,tests,bin,.userdata,.buildozer
source.exclude_patterns = *~

version = 0.1.0
android.numeric_version = 1

# ------------------------------------------------------------------
# p4a recipes（只认这里，不认 requirements.txt）
# kivy 锁版本，与 requirements.txt 的 <3 对齐
# pyjnius：直调 Android TextToSpeech 慢速朗读
# plyer：文件选择器与 TTS 兜底
# pyttsx3 / pytesseract 仅桌面可选，不进包
# ------------------------------------------------------------------
requirements = python3,kivy==2.3.0,plyer,pyjnius

orientation = portrait
fullscreen = 0

# 仓库 assets/ 目前只有 fonts/wqy-microhei.ttf，没有图标与启动图
# 保持注释；放入 512x512 PNG 后再取消注释，否则路径不存在会直接失败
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
android.archs = arm64-v8a

# Android 10+ 分区存储下 READ_EXTERNAL_STORAGE 对 Download 无效
# 词库导入走粘贴导入 / SAF 文件选择器，故不声明权限
# android.permissions = READ_EXTERNAL_STORAGE

android.allow_backup = True

# CI 无 TTY，自动接受 SDK 许可协议
android.accept_sdk_license = True

# ------------------------------------------------------------------
# 上架路线（2026-08-31 起 Play 要求新应用/更新以 API 36 为目标）
# 把上面工具链 5 行替换为：
# p4a.branch = develop
# android.api = 36
# android.ndk = 29
# android.minapi = 21
# android.archs = arm64-v8a
# 同时 workflow 改 Python 3.14 + buildozer git master 版 + Rust
# ------------------------------------------------------------------

[buildozer]
log_level = 2
warn_on_root = 1
