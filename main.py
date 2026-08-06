import sys
import os
import threading
import time


def is_android():
    """Return whether this process is running inside python-for-android."""
    return hasattr(sys, 'getandroidapilevel') or 'ANDROID_ARGUMENT' in os.environ


# python-for-android always launches ``main.py``.  Keep the desktop-only
# dependencies out of Android's import path, then hand control to its native
# Kivy/WebView launcher below.
if not is_android():
    import webview
    from server import create_app

def get_resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)

def get_server_port():
    try:
        return int(os.environ.get('YTDL_PORT', '5000'))
    except ValueError:
        return 5000

def main():
    if is_android():
        from main_android import main as android_main
        android_main()
        return

    port = get_server_port()
    app = create_app(get_resource_path)

    server_thread = threading.Thread(
        target=lambda: app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False),
        daemon=True
    )
    server_thread.start()

    time.sleep(1)

    window = webview.create_window(
        title='YTDL — Clip Cutter',
        url=f'http://127.0.0.1:{port}',
        width=720,
        height=640,
        resizable=True,
        min_size=(560, 500),
        background_color='#0a0a0a',
    )

    webview.start(debug=False, icon=get_resource_path('icon.ico'))

if __name__ == '__main__':
    main()
