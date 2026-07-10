import os
import sys
import time
import threading
from server import create_app

def get_resource_path(relative_path):
    """ Get absolute path to resource on Android or Desktop """
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, relative_path)

def start_flask_server(port=5000):
    app = create_app(get_resource_path)
    # On Android, serve on 127.0.0.1
    app.run(host='127.0.0.1', port=port, debug=False, use_reloader=False)

def open_android_webview(url):
    """
    Attempts to open the URL in an Android WebView via Kivy or Android Intents.
    """
    try:
        # Check if running under Kivy / Python-for-Android
        from jnius import autoclass
        from android.runnable import run_on_ui_thread

        PythonActivity = autoclass('org.kivy.android.PythonActivity')
        Intent = autoclass('android.content.Intent')
        Uri = autoclass('android.net.Uri')

        currentActivity = PythonActivity.mActivity
        intent = Intent(Intent.ACTION_VIEW)
        intent.setData(Uri.parse(url))
        currentActivity.startActivity(intent)
        return True
    except Exception:
        pass

    try:
        import webbrowser
        webbrowser.open(url)
        return True
    except Exception:
        return False

def main():
    port = int(os.environ.get('YTDL_PORT', '5000'))

    # Start Flask server thread
    server_thread = threading.Thread(
        target=lambda: start_flask_server(port=port),
        daemon=True
    )
    server_thread.start()

    # Wait for server to initialize
    time.sleep(1.5)

    url = f'http://127.0.0.1:{port}'
    print(f"ClipForge Android Server running at {url}")
    open_android_webview(url)

    # Keep main thread alive for background Flask server
    while True:
        time.sleep(1)

if __name__ == '__main__':
    main()
