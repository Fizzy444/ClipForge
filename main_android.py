"""Android entry point for the python-for-android WebView bootstrap."""

import os

from server import create_app


BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def get_resource_path(relative_path):
    return os.path.join(BASE_DIR, relative_path)


def main():
    # The WebView bootstrap displays http://127.0.0.1:5000 itself and shows a
    # loading page until this server is accepting requests.
    port = int(os.environ.get('YTDL_PORT', '5000'))
    app = create_app(get_resource_path)
    app.run(host='127.0.0.1', port=port, debug=False, use_reloader=False)


if __name__ == '__main__':
    main()
