[app]
title = Bedrock Addon Studio
package.name = bedrockaddonstudio
package.domain = org.edercraft
source.dir = .
source.include_exts = py,png,jpg,jpeg,webp,bmp,kv,atlas,json
version = 1.0.0
requirements = python3,kivy,pillow==10.4.0,charset-normalizer==3.3.2
orientation = portrait
fullscreen = 0
android.permissions = WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE,INTERNET
android.api = 34
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a
android.allow_backup = True
presplash.filename = %(source.dir)s/presplash.png
icon.filename = %(source.dir)s/icon.png

[buildozer]
log_level = 2
warn_on_root = 1
