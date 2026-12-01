[app]

# 应用名称
title = 生字默写小助手

# 包名
package.name = shengzimoxie

# 域名（建议不要带 package.name）
package.domain = org.example

# 源码目录
source.dir = .

# 打包文件类型
source.include_exts = py,png,jpg,jpeg,kv,json,ttf,ttc,otf,csv,wav,mp3,ogg

# 排除目录
source.exclude_dirs = .git,__pycache__,venv,.venv,tests,bin,.userdata

# 排除文件
source.exclude_patterns = *~

# 版本号
version = 0.1.0

# Python依赖
requirements = python3,kivy,plyer,pyjnius

# 屏幕方向
orientation = portrait

# 非全屏
fullscreen = 0

# --------------------------
# Android配置
# --------------------------

# Buildozer最稳定组合
android.api = 33

android.minapi = 24

android.sdk = 33

android.ndk = 25b

# CPU架构
android.archs = arm64-v8a,armeabi-v7a

# 权限
android.permissions = READ_EXTERNAL_STORAGE

# 允许备份
android.allow_backup = True

# Android应用图标（可选）
# icon.filename = assets/icon.png

# Android启动图（可选）
# presplash.filename = assets/presplash.png


# --------------------------
# 日志配置
# --------------------------

[buildozer]

log_level = 2

warn_on_root = 1
