[app]
title = Jarvis Guard
package.name = jarvisguard
package.domain = org.jarvis
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json,html,md
version = 0.1.0
requirements = python3,kivy
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,ACCESS_NETWORK_STATE,RECORD_AUDIO
android.archs = arm64-v8a
android.allow_backup = True
android.accept_sdk_license = True
android.api = 34
android.build_tools = 34.0.0

[buildozer]
log_level = 2
warn_on_root = 1
