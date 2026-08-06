[app]

# (str) Title of your application
title = ClipForge Yt-dl

# (str) Package name
package.name = clipforge

# (str) Package domain (needed for android/ios packaging)
package.domain = org.clipforge.app

# (str) Source code where the main.py lives
source.dir = .

# (list) Source files to include (let empty to include all the files)
source.include_exts = py,png,jpg,html,css,js,ico,txt,json

# (str) Application versioning
version = 1.0.0

# (list) Application requirements
# comma separated e.g. requirements = sqlite3,kivy
requirements = python3,flask,yt-dlp

# (str) Custom source folders for requirements
# requirements.source.kivy = ../../kivy

# (list) Permissions
android.permissions = INTERNET,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE,READ_MEDIA_VIDEO,READ_MEDIA_AUDIO

# (int) Target Android API, should be as high as possible.
android.api = 34

# (int) Minimum API your APK will support.
android.minapi = 24

# (list) The Android architectures to build for, choices: armeabi-v7a, arm64-v8a, x86, x86_64
android.archs = arm64-v8a

# (bool) Indicate whether the application should be fullscreen or not
fullscreen = 0

# (str) Supported orientation (one of landscape, sensorLandscape, portrait or all)
orientation = portrait

# Use python-for-android's native WebView bootstrap for the local Flask UI.
# It permits the app's localhost HTTP server on current Android releases.
p4a.bootstrap = webview
p4a.port = 5000

[buildozer]

# (str) Path to build artifact storage, must not contain spaces
build_dir = ~/.buildozer_builds/clipforge

# (int) Log level (0 = error only, 1 = info, 2 = debug (with command output))
log_level = 2

# (int) Display warning if buildozer is run as root (0 = False, 1 = True)
warn_on_root = 1
