[app]
title = Bedrock Addon Studio
package.name = bedrockaddonstudio
package.domain = org.bedrockstudio
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json
version = 1.0

# pyjnius es necesario para guardar en Descargas (MediaStore)
requirements = python3,kivy==2.3.0,pyjnius

orientation = portrait
fullscreen = 0

# En Android 10+ no hacen falta permisos amplios (se usa MediaStore).
# Solo para Android 9 o menor se usa carpeta privada de la app.
android.permissions =
android.api = 34
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
