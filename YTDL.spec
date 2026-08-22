import sys
import os

block_cipher = None

# 1. Setup data files
added_files = [
    ('ui', 'ui'),
    ('server.py', '.'),
    ('icon.ico', '.'),
]

# 2. Handle imageio_ffmpeg binaries
try:
    import imageio_ffmpeg
    imageio_ffmpeg_binaries = os.path.join(
        os.path.dirname(imageio_ffmpeg.__file__), 'binaries'
    )
    if os.path.exists(imageio_ffmpeg_binaries):
        added_files.append((imageio_ffmpeg_binaries, 'imageio_ffmpeg/binaries'))
except ImportError:
    pass

# 3. Define hidden imports (yt_dlp is decoupled and downloaded on-demand)
hidden_imports = [
    'flask',
    'flask.templating',
    'jinja2',
    'werkzeug',
    'webview',
    'webview.platforms',
    'imageio_ffmpeg',
    'engineio',
    'engineio.async_drivers',
    'tkinter',
    'tkinter.filedialog',
]

a = Analysis(
    ['main.py'],
    pathex=['.'],
    binaries=[],
    datas=added_files,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Exclude yt_dlp from bundled binary so users get on-demand / updatable engine
    excludes=['matplotlib', 'numpy', 'pandas', 'yt_dlp'], 
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='YTDL',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False, # Set to True if you need to see error logs during testing
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.ico',
)