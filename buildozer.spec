[app]
title = AFAD Acil Sinyal
package.name = afadsos
package.domain = org.afad
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json
version = 1.0
requirements = python3,kivy,pyjnius
orientation = portrait
fullscreen = 0

android.permissions = BLUETOOTH_CONNECT,BLUETOOTH_ADVERTISE,ACCESS_FINE_LOCATION,POST_NOTIFICATIONS,WAKE_LOCK,FOREGROUND_SERVICE
android.api = 33
android.minapi = 21
android.ndk = 25b
android.archs = arm64-v8a
android.allow_backup = True
p4a.branch = master

[buildozer]
log_level = 2
warn_on_root = 1
