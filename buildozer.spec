[app]

title = 生字默写小助手

package.name = shengzimoxie

package.domain = org.example

source.dir = .

source.include_exts = py,png,jpg,jpeg,kv,json,ttf,ttc,otf,csv,wav,mp3,ogg

source.exclude_dirs = .git,__pycache__,venv,.venv,tests,bin,.userdata

source.exclude_patterns = *~

version = 0.1.0

requirements = python3,kivy,plyer,pyjnius

orientation = portrait

fullscreen = 0

android.api = 31

android.minapi = 21

android.ndk = 25b

android.archs = arm64-v8a

android.permissions = READ_EXTERNAL_STORAGE

android.allow_backup = True

[buildozer]

log_level = 2

warn_on_root = 1
android.accept_sdk_license = True
