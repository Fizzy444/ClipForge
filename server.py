import os
import re
import json
import uuid
import socket
import threading
import sys
import subprocess
import shutil
import urllib.request
import urllib.error
from flask import Flask, request, jsonify, render_template_string

# Optional fallback for yt_dlp if available locally
try:
    import yt_dlp
    HAS_YTDLP_MODULE = True
except ImportError:
    HAS_YTDLP_MODULE = False
    yt_dlp = None

try:
    from tkinter import Tk, filedialog
    HAS_TKINTER = True
except ImportError:
    HAS_TKINTER = False


class YtDlpManager:
    """Manages downloading, updating, and detecting standalone yt-dlp binaries."""

    @staticmethod
    def get_bin_dir():
        if hasattr(sys, 'getandroidapilevel') or 'ANDROID_ARGUMENT' in os.environ:
            base = '/data/data/com.clipforge/files' if os.path.exists('/data/data/com.clipforge') else os.path.expanduser('~')
        else:
            base = os.path.join(os.path.expanduser('~'), '.clipforge')
        bin_dir = os.path.join(base, 'bin')
        try:
            os.makedirs(bin_dir, exist_ok=True)
        except Exception:
            pass
        return bin_dir

    @staticmethod
    def get_binary_name():
        return 'yt-dlp.exe' if sys.platform == 'win32' else 'yt-dlp'

    @staticmethod
    def find_binary(get_resource_path=None):
        bin_name = YtDlpManager.get_binary_name()

        # 1. User bin directory (~/.clipforge/bin/yt-dlp[.exe])
        user_path = os.path.join(YtDlpManager.get_bin_dir(), bin_name)
        if os.path.isfile(user_path) and (sys.platform == 'win32' or os.access(user_path, os.X_OK)):
            return user_path

        # 2. Local app directory bin/
        local_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bin', bin_name)
        if os.path.isfile(local_path):
            return local_path

        # 3. Bundled resource directory (if bundled)
        if get_resource_path:
            try:
                bundled = get_resource_path(os.path.join('bin', bin_name))
                if os.path.isfile(bundled):
                    return bundled
            except Exception:
                pass

        # 4. System PATH
        which_path = shutil.which('yt-dlp') or shutil.which('yt-dlp.exe')
        if which_path:
            return which_path

        return None

    @staticmethod
    def get_installed_version(get_resource_path=None):
        bin_path = YtDlpManager.find_binary(get_resource_path)
        if bin_path:
            try:
                out = subprocess.check_output(
                    [bin_path, '--version'],
                    text=True,
                    timeout=5,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
                )
                return out.strip()
            except Exception:
                pass

        if HAS_YTDLP_MODULE and yt_dlp:
            try:
                import yt_dlp.version
                return yt_dlp.version.__version__
            except Exception:
                pass

        return None

    @staticmethod
    def get_latest_github_version():
        try:
            url = 'https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest'
            req = urllib.request.Request(url, headers={'User-Agent': 'ClipForge-App'})
            with urllib.request.urlopen(req, timeout=6) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode('utf-8'))
                    tag = data.get('tag_name', '').lstrip('v').strip()
                    return tag or None
        except Exception:
            pass
        return None

    @staticmethod
    def get_download_url():
        if sys.platform == 'win32':
            return 'https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe'
        elif sys.platform == 'darwin':
            return 'https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_macos'
        else:
            return 'https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp'

    @staticmethod
    def download_and_install(progress_hook=None):
        bin_dir = YtDlpManager.get_bin_dir()
        os.makedirs(bin_dir, exist_ok=True)
        bin_name = YtDlpManager.get_binary_name()
        target_path = os.path.join(bin_dir, bin_name)
        temp_path = os.path.join(bin_dir, f"{bin_name}.tmp_{uuid.uuid4().hex[:6]}")

        try:
            url = YtDlpManager.get_download_url()
            req = urllib.request.Request(url, headers={'User-Agent': 'ClipForge-App'})
            with urllib.request.urlopen(req, timeout=60) as resp, open(temp_path, 'wb') as out_f:
                total_bytes = int(resp.headers.get('Content-Length', 0))
                downloaded = 0
                block_size = 65536
                while True:
                    chunk = resp.read(block_size)
                    if not chunk:
                        break
                    out_f.write(chunk)
                    downloaded += len(chunk)
                    if progress_hook:
                        percent = int((downloaded / total_bytes) * 100) if total_bytes > 0 else 50
                        progress_hook(percent, downloaded, total_bytes)

            if sys.platform != 'win32':
                os.chmod(temp_path, 0o755)

            # Replace target
            if os.path.exists(target_path):
                try:
                    os.remove(target_path)
                except Exception:
                    old_backup = target_path + ".old"
                    if os.path.exists(old_backup):
                        try: os.remove(old_backup)
                        except Exception: pass
                    os.rename(target_path, old_backup)

            os.rename(temp_path, target_path)
            if sys.platform != 'win32':
                os.chmod(target_path, 0o755)

            return target_path
        except Exception:
            if os.path.exists(temp_path):
                try: os.remove(temp_path)
                except Exception: pass
            raise


def find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]


def get_ffmpeg_path(get_resource_path):
    try:
        import imageio_ffmpeg
        path = imageio_ffmpeg.get_ffmpeg_exe()
        if os.path.exists(path): return path
    except: pass
    ext = '.exe' if sys.platform == 'win32' else ''
    bundled = get_resource_path(os.path.join('ffmpeg', f'ffmpeg{ext}'))
    if os.path.exists(bundled): return bundled
    return 'ffmpeg'


def parse_time(t):
    if not t or str(t).strip() == "": return None
    t = str(t).strip()
    try:
        if re.match(r'^\d+$', t): return int(t)
        parts = list(map(int, t.split(':')))
        if len(parts) == 2: return parts[0] * 60 + parts[1]
        if len(parts) == 3: return parts[0] * 3600 + parts[1] * 60 + parts[2]
    except: return None
    return None


def format_bytes_per_second(value):
    if not value or value <= 0:
        return 'Speed --'

    units = ['B/s', 'KB/s', 'MB/s', 'GB/s']
    speed = float(value)
    unit_index = 0
    while speed >= 1024 and unit_index < len(units) - 1:
        speed /= 1024
        unit_index += 1

    if unit_index == 0:
        return f'{speed:.0f} {units[unit_index]}'
    return f'{speed:.1f} {units[unit_index]}'


def format_eta(value):
    if value is None:
        return 'ETA --'

    try:
        seconds = int(value)
    except (TypeError, ValueError, OverflowError):
        return 'ETA --'

    if seconds < 0:
        return 'ETA --'

    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f'ETA {hours:d}:{minutes:02d}:{seconds:02d}'
    return f'ETA {minutes:02d}:{seconds:02d}'


def clean_percent(value):
    value = str(value or '0').replace('%', '').strip()
    try:
        return f'{float(value):.1f}'.rstrip('0').rstrip('.')
    except ValueError:
        return '0'


def calculate_percent(progress):
    downloaded = progress.get('downloaded_bytes') or 0
    total = progress.get('total_bytes') or progress.get('total_bytes_estimate') or 0

    if downloaded and total:
        percent = min(max((downloaded / total) * 100, 0), 100)
        return f'{percent:.1f}'.rstrip('0').rstrip('.')

    return clean_percent(progress.get('_percent_str', '0%'))


def parse_ffmpeg_time(value):
    if not value:
        return None

    value = str(value).strip()
    try:
        if ':' not in value:
            return float(value)
        hours, minutes, seconds = value.split(':')
        return (int(hours) * 3600) + (int(minutes) * 60) + float(seconds)
    except (TypeError, ValueError):
        return None


def parse_ffmpeg_progress_seconds(key, value):
    if key in ('out_time_us', 'out_time_ms'):
        try:
            return int(value) / 1000000
        except (TypeError, ValueError):
            return None

    if key == 'out_time':
        return parse_ffmpeg_time(value)

    return None


def calculate_trim_duration(start, end, source_duration):
    start = start or 0
    if end is not None:
        return max(end - start, 0)
    if source_duration:
        return max(float(source_duration) - start, 0)
    return None


def detect_js_runtime_args():
    """Return --js-runtimes args if a non-default JS runtime (e.g. node) is needed."""
    if shutil.which('deno'):
        return []

    home_deno = os.path.join(
        os.path.expanduser('~'),
        '.deno',
        'bin',
        'deno.exe' if sys.platform == 'win32' else 'deno',
    )
    if os.path.isfile(home_deno):
        return ['--js-runtimes', f'deno:{home_deno}']

    for runtime, exe in (('node', 'node'), ('bun', 'bun'), ('quickjs', 'qjs')):
        found = shutil.which(exe)
        if found:
            return ['--js-runtimes', f'{runtime}:{found}']

    return []


def build_format_options(fmt, quality, mode):
    if fmt == 'audio':
        return 'bestaudio/best', ['abr', 'asr', 'filesize']

    if quality in ['480', '720', '1080', '1440', '2160']:
        height_filter = f'[height<={quality}]'
    else:
        height_filter = ''

    if height_filter:
        format_str = f'bestvideo{height_filter}+bestaudio/best{height_filter}'
    else:
        format_str = 'bestvideo+bestaudio/best'

    sort_order = ['res', 'fps', 'hdr', 'vbr', 'abr', 'filesize']
    if mode != 'full':
        sort_order = ['res', 'fps', 'vcodec:h264,hevc,vp9,av01', 'vbr', 'abr', 'filesize']

    return format_str, sort_order


def create_app(get_resource_path):
    app = Flask(__name__)
    if hasattr(sys, 'getandroidapilevel') or 'ANDROID_ARGUMENT' in os.environ or os.path.exists('/sdcard/Download'):
        default_dir = '/sdcard/Download/ClipForge'
    else:
        default_dir = os.path.join(os.path.expanduser('~'), 'Downloads', 'YTDL')
    app.config['DOWNLOAD_DIR'] = default_dir
    app.config['COOKIE_FILE'] = None
    try:
        os.makedirs(app.config['DOWNLOAD_DIR'], exist_ok=True)
    except Exception:
        pass

    jobs = {}
    ffmpeg_bin = get_ffmpeg_path(get_resource_path)

    def trim_with_ffmpeg(input_path, output_path, start, end, source_duration, job):
        trim_duration = calculate_trim_duration(start, end, source_duration)
        if not trim_duration:
            return input_path

        command = [
            ffmpeg_bin,
            '-hide_banner',
            '-nostdin',
            '-y',
        ]
        if start:
            command.extend(['-ss', str(start)])
        command.extend(['-i', input_path, '-t', str(trim_duration)])
        command.extend([
            '-c', 'copy',
            '-avoid_negative_ts', 'make_zero',
            '-progress', 'pipe:1',
            '-nostats',
            '-loglevel', 'error',
            output_path,
        ])

        job.update({'percent': '0', 'progress': 'Trimming: 0%'})
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            universal_newlines=True,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0,
        )

        if process.stdout:
            for line in process.stdout:
                line = line.strip()
                if '=' not in line:
                    continue
                key, value = line.split('=', 1)
                seconds_done = parse_ffmpeg_progress_seconds(key, value)
                if seconds_done is None:
                    continue
                percent = min(max((seconds_done / trim_duration) * 100, 0), 100)
                p_raw = f'{percent:.1f}'.rstrip('0').rstrip('.')
                job.update({'percent': p_raw, 'progress': f'Trimming: {p_raw}%'})

        _, stderr = process.communicate()
        if process.returncode != 0:
            raise Exception(stderr.strip() or 'FFmpeg trim failed.')

        job.update({'percent': '100', 'progress': 'Trimming: 100%'})
        return output_path

    def do_download(job_id, url, start, end, fmt, quality, mode, browser):
        job = jobs[job_id]
        download_path = app.config['DOWNLOAD_DIR']
        job.update({'percent': '0', 'status': 'running', 'progress': 'Initializing...'})
        
        bin_path = YtDlpManager.find_binary(get_resource_path)
        container = 'mkv' if mode == 'full' else 'mp4'

        if not bin_path and not (HAS_YTDLP_MODULE and yt_dlp):
            job.update({
                'status': 'error',
                'progress': 'yt-dlp engine is not installed. Please click "Install Engine" at the top.'
            })
            return

        try:
            uid = str(uuid.uuid4())[:8]
            raw_template = os.path.join(download_path, f'tmp_{uid}.%(ext)s')
            format_str, sort_order = build_format_options(fmt, quality, mode)

            video_title = 'video'
            video_duration = None

            if bin_path:
                js_runtime_args = detect_js_runtime_args()

                def build_cli_cmd(extra_args=None):
                    cli_cmd = [
                        bin_path,
                        '--newline',
                        '--no-playlist',
                        '--no-colors',
                        '--progress-template', 'CF_PROGRESS:%(progress._percent_str)s|%(progress._speed_str)s|%(progress._eta_str)s',
                        '--http-chunk-size', '10485760',
                        '--retries', '10',
                        '--fragment-retries', '10',
                        '-f', format_str,
                        '--format-sort', ','.join(sort_order),
                        '--format-sort-force',
                        '-o', raw_template,
                        '--ffmpeg-location', ffmpeg_bin,
                        '--merge-output-format', container,
                        '--postprocessor-args', 'merger:-c copy',
                    ]
                    cli_cmd.extend(js_runtime_args)

                    if browser == 'file' and app.config['COOKIE_FILE']:
                        cli_cmd.extend(['--cookies', app.config['COOKIE_FILE']])
                    elif browser and browser != 'none':
                        cli_cmd.extend(['--cookies-from-browser', browser])

                    if fmt == 'audio':
                        cli_cmd.extend(['-x', '--audio-format', 'mp3', '--audio-quality', '320k'])

                    if (start is not None or end is not None) and mode == 'quick':
                        s = start if start is not None else 0
                        e = end if end is not None else 'inf'
                        cli_cmd.extend(['--download-sections', f"*{s}-{e}", '--force-keyframes-at-cuts'])

                    if extra_args:
                        cli_cmd.extend(extra_args)

                    cli_cmd.append(url)
                    return cli_cmd

                def cleanup_temp_files():
                    for fname in os.listdir(download_path):
                        if fname.startswith(f'tmp_{uid}'):
                            try:
                                os.remove(os.path.join(download_path, fname))
                            except Exception:
                                pass

                def has_completed_output():
                    return any(
                        f.startswith(f'tmp_{uid}') and not f.endswith(('.part', '.ytdl'))
                        for f in os.listdir(download_path)
                    )

                def run_cli_download(cli_cmd):
                    process = subprocess.Popen(
                        cli_cmd,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        universal_newlines=True,
                        bufsize=1,
                        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0,
                    )

                    err_lines = []
                    for line in process.stdout:
                        line = line.strip()
                        if not line:
                            continue
                        if 'CF_PROGRESS:' in line:
                            prog_part = line.split('CF_PROGRESS:', 1)[1].strip()
                            parts = prog_part.split('|')
                            p_raw = clean_percent(parts[0])
                            speed = parts[1].strip() if len(parts) > 1 and parts[1].strip() != 'NA' else 'Speed --'
                            eta = parts[2].strip() if len(parts) > 2 and parts[2].strip() != 'NA' else 'ETA --'
                            job.update({
                                'percent': p_raw,
                                'speed': speed,
                                'eta': eta,
                                'progress': f'Downloading: {p_raw}% | {speed} | {eta}',
                            })
                        elif '[Merger]' in line or 'Merging' in line:
                            job['progress'] = 'Merging...'
                        elif 'ERROR:' in line:
                            err_lines.append(line)

                    process.wait()
                    return process.returncode, err_lines

                # Fetch video metadata for title and duration
                try:
                    info_cmd = [bin_path, '--dump-single-json', '--no-playlist', '--no-warnings', '--quiet', *js_runtime_args, url]
                    if browser == 'file' and app.config['COOKIE_FILE']:
                        info_cmd.extend(['--cookies', app.config['COOKIE_FILE']])
                    elif browser and browser != 'none':
                        info_cmd.extend(['--cookies-from-browser', browser])
                    info_out = subprocess.check_output(
                        info_cmd,
                        text=True,
                        timeout=15,
                        stderr=subprocess.DEVNULL,
                        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
                    )
                    info_data = json.loads(info_out)
                    video_title = info_data.get('title', 'video')
                    video_duration = info_data.get('duration')
                except Exception:
                    pass

                clean_title = re.sub(r'[^\w\s\-]', '', video_title).strip()[:50] or f"video_{uid}"

                returncode, error_lines = run_cli_download(build_cli_cmd())
                if returncode != 0 and not has_completed_output():
                    joined_errors = ' '.join(error_lines)
                    if 'drm protected' in joined_errors.lower():
                        cleanup_temp_files()
                        job.update({'percent': '0', 'progress': 'Retrying without TV DRM clients...'})
                        returncode, error_lines = run_cli_download(
                            build_cli_cmd(['--extractor-args', 'youtube:player_client=default,-tv,-tv_samsung,-tv_simply,web_safari,web_embedded'])
                        )

                if returncode != 0 and not has_completed_output():
                    cleanup_temp_files()
                    err_msg = ' '.join(error_lines) if error_lines else f"Download process failed (exit code {returncode})."
                    raise Exception(err_msg)

            else:
                # Python library fallback
                ydl_opts = {
                    'format': format_str,
                    'format_sort': sort_order, 
                    'format_sort_force': True,
                    'outtmpl': raw_template,
                    'quiet': True,
                    'no_warnings': True,
                    'ffmpeg_location': ffmpeg_bin,
                    'noplaylist': True,
                    'merge_output_format': container,
                    'postprocessor_args': {'merger': ['-c', 'copy']},
                    'http_chunk_size': 10485760,
                    'retries': 10,
                    'fragment_retries': 10,
                }

                if browser == 'file' and app.config['COOKIE_FILE']:
                    ydl_opts['cookiefile'] = app.config['COOKIE_FILE']
                elif browser and browser != 'none':
                    try:
                        ydl_opts['cookiesfrombrowser'] = (browser, None, None, None)
                    except Exception:
                        pass

                if fmt == 'audio':
                    ydl_opts['postprocessors'] = [{
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': 'mp3',
                        'preferredquality': '320',
                    }]

                if (start is not None or end is not None) and mode == 'quick':
                    s = start if start is not None else 0
                    e = end if end is not None else float('inf')
                    ydl_opts['download_ranges'] = yt_dlp.utils.download_range_func(None, [(s, e)])
                    ydl_opts['force_keyframes_at_cuts'] = True

                def progress_hook(d):
                    if d['status'] == 'downloading':
                        p_raw = calculate_percent(d)
                        speed = format_bytes_per_second(d.get('speed'))
                        eta = format_eta(d.get('eta'))
                        job.update({
                            'percent': p_raw,
                            'speed': speed,
                            'eta': eta,
                            'progress': f'Downloading: {p_raw}% | {speed} | {eta}',
                        })
                    elif d['status'] == 'finished':
                        job['progress'] = 'Merging...'

                ydl_opts['progress_hooks'] = [progress_hook]

                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                    if not info:
                        raise Exception("Could not fetch video info.")
                    video_title = info.get('title', 'video')
                    video_duration = info.get('duration')
                    clean_title = re.sub(r'[^\w\s\-]', '', video_title).strip()[:50] or f"video_{uid}"

            # 2. Locate the file on disk
            downloaded_file = None
            disk_ext = 'mp4'
            for f in os.listdir(download_path):
                if f.startswith(f'tmp_{uid}') and not f.endswith(('.part', '.ytdl')):
                    downloaded_file = os.path.join(download_path, f)
                    disk_ext = f.split('.')[-1]
                    break

            if not downloaded_file:
                raise FileNotFoundError('Process finished but output file not found.')

            if mode == 'cut' and (start is not None or end is not None):
                trim_ext = 'mp3' if fmt == 'audio' else disk_ext
                trimmed_file = os.path.join(download_path, f'tmp_{uid}_trimmed.{trim_ext}')
                source_file = downloaded_file
                downloaded_file = trim_with_ffmpeg(
                    downloaded_file,
                    trimmed_file,
                    start,
                    end,
                    video_duration,
                    job,
                )
                if downloaded_file != source_file and os.path.exists(source_file):
                    os.remove(source_file)
                disk_ext = trim_ext

            # 3. Final Renaming
            final_ext = 'mp3' if fmt == 'audio' else disk_ext
            final_path = os.path.join(download_path, f"{clean_title}.{final_ext}")

            counter = 1
            while os.path.exists(final_path):
                final_path = os.path.join(download_path, f"{clean_title} ({counter}).{final_ext}")
                counter += 1

            os.rename(downloaded_file, final_path)
            job.update({'status': 'done', 'progress': 'Ready!', 'filename': os.path.basename(final_path)})

        except Exception as e:
            job.update({'status': 'error', 'progress': str(e)})

    @app.route('/')
    def index():
        ui_path = get_resource_path(os.path.join('ui', 'index.html'))
        if os.path.exists(ui_path):
            with open(ui_path, 'r', encoding='utf-8') as f: return render_template_string(f.read())
        return "UI index.html not found."

    @app.route('/api/config')
    def get_config(): return jsonify({'download_dir': app.config['DOWNLOAD_DIR']})

    @app.route('/api/ytdlp/status')
    def ytdlp_status():
        installed_ver = YtDlpManager.get_installed_version(get_resource_path)
        bin_path = YtDlpManager.find_binary(get_resource_path)
        latest_ver = YtDlpManager.get_latest_github_version()
        
        has_update = False
        if installed_ver and latest_ver:
            has_update = (installed_ver != latest_ver)

        return jsonify({
            'installed': bool(installed_ver or bin_path),
            'version': installed_ver or 'Not Installed',
            'latest_version': latest_ver,
            'update_available': has_update,
            'path': bin_path or ''
        })

    @app.route('/api/ytdlp/install', methods=['POST'])
    def ytdlp_install():
        job_id = str(uuid.uuid4())
        jobs[job_id] = {'status': 'running', 'percent': '0', 'progress': 'Connecting to GitHub...'}
        
        def run_install():
            try:
                def on_progress(percent, downloaded, total):
                    dl_mb = f"{downloaded / (1024*1024):.1f} MB"
                    tot_mb = f"{total / (1024*1024):.1f} MB" if total else "--"
                    jobs[job_id].update({
                        'percent': str(percent),
                        'progress': f"Downloading yt-dlp: {percent}% ({dl_mb}/{tot_mb})"
                    })

                installed_path = YtDlpManager.download_and_install(progress_hook=on_progress)
                ver = YtDlpManager.get_installed_version(get_resource_path)
                jobs[job_id].update({
                    'status': 'done',
                    'percent': '100',
                    'progress': f'yt-dlp v{ver or "latest"} ready!',
                    'version': ver,
                    'path': installed_path
                })
            except Exception as e:
                jobs[job_id].update({
                    'status': 'error',
                    'progress': f"Installation failed: {str(e)}"
                })

        threading.Thread(target=run_install, daemon=True).start()
        return jsonify({'job_id': job_id})

    @app.route('/api/select_folder', methods=['POST'])
    def select_folder():
        if not HAS_TKINTER:
            return jsonify({'download_dir': app.config['DOWNLOAD_DIR'], 'message': 'Folder picker not available on mobile devices.'})
        try:
            root = Tk(); root.withdraw(); root.attributes("-topmost", True)
            f = filedialog.askdirectory(initialdir=os.path.abspath(app.config['DOWNLOAD_DIR']))
            root.destroy()
            if f: app.config['DOWNLOAD_DIR'] = os.path.abspath(f)
            return jsonify({'download_dir': app.config['DOWNLOAD_DIR']})
        except: return jsonify({'error': 'Failed'}), 500

    @app.route('/api/select_cookie_file', methods=['POST'])
    def select_cookie_file():
        if not HAS_TKINTER:
            return jsonify({'error': 'File dialog not available on mobile devices.'}), 400
        try:
            root = Tk(); root.withdraw(); root.attributes("-topmost", True)
            f = filedialog.askopenfilename(filetypes=[("Text files", "*.txt")])
            root.destroy()
            if f: app.config['COOKIE_FILE'] = os.path.abspath(f)
            return jsonify({'filename': os.path.basename(f) if f else None})
        except: return jsonify({'error': 'Failed'}), 500

    @app.route('/api/download', methods=['POST'])
    def start_download():
        data = request.json
        job_id = str(uuid.uuid4())
        jobs[job_id] = {'status': 'queued', 'progress': 'Preparing...'}
        threading.Thread(
            target=do_download,
            args=(job_id, data.get('url'), parse_time(data.get('start')), parse_time(data.get('end')),
                  data.get('format'), data.get('quality'), data.get('mode'), data.get('browser')),
            daemon=True
        ).start()
        return jsonify({'job_id': job_id})

    @app.route('/api/status/<job_id>')
    def status(job_id): return jsonify(jobs.get(job_id, {'status': 'error', 'progress': 'Job missing'}))

    @app.route('/api/search', methods=['POST'])
    def search_video():
        data = request.json or {}
        query = data.get('query', '').strip()
        if not query:
            return jsonify({'error': 'No query provided'}), 400
        
        bin_path = YtDlpManager.find_binary(get_resource_path)

        if bin_path:
            cmd = [
                bin_path,
                '--dump-json',
                '--flat-playlist',
                '--no-warnings',
                '--quiet',
                f'ytsearch10:{query}'
            ]
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    universal_newlines=True,
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0,
                )
                stdout, stderr = proc.communicate(timeout=30)
                results = []
                for line in stdout.splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        entry = json.loads(line)
                        thumbnail = entry.get('thumbnail', '')
                        if not thumbnail and entry.get('thumbnails'):
                            thumbnail = entry['thumbnails'][-1].get('url', '')
                        
                        duration = entry.get('duration')
                        if duration:
                            m, s = divmod(int(duration), 60)
                            h, m = divmod(m, 60)
                            dur_str = f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
                        else:
                            dur_str = entry.get('duration_string', "--:--")

                        results.append({
                            'title': entry.get('title', 'Unknown'),
                            'url': entry.get('url', entry.get('webpage_url', '')),
                            'duration': dur_str,
                            'uploader': entry.get('uploader', entry.get('channel', 'Unknown')),
                            'thumbnail': thumbnail
                        })
                    except Exception:
                        continue
                return jsonify({'results': results})
            except Exception as e:
                return jsonify({'error': f"Search failed: {str(e)}"}), 500

        elif HAS_YTDLP_MODULE and yt_dlp:
            ydl_opts = {
                'extract_flat': True,
                'quiet': True,
                'no_warnings': True,
            }
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(f"ytsearch10:{query}", download=False)
                    results = []
                    for entry in info.get('entries', []):
                        thumbnail = entry.get('thumbnail', '')
                        if not thumbnail and entry.get('thumbnails'):
                            thumbnail = entry['thumbnails'][-1].get('url', '')
                        
                        duration = entry.get('duration')
                        if duration:
                            m, s = divmod(int(duration), 60)
                            h, m = divmod(m, 60)
                            dur_str = f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
                        else:
                            dur_str = "--:--"

                        results.append({
                            'title': entry.get('title', 'Unknown'),
                            'url': entry.get('url', ''),
                            'duration': dur_str,
                            'uploader': entry.get('uploader', 'Unknown'),
                            'thumbnail': thumbnail
                        })
                    return jsonify({'results': results})
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        else:
            return jsonify({'error': 'yt-dlp engine is not installed. Please click "Install Engine" at the top.'}), 400

    @app.route('/api/open_folder', methods=['POST'])
    def open_folder():
        target = os.path.normpath(app.config['DOWNLOAD_DIR'])
        try:
            if sys.platform == 'win32':
                subprocess.Popen(['explorer', target], creationflags=subprocess.CREATE_NEW_CONSOLE)
            else:
                subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', target])
        except Exception as e:
            print(f"Error opening folder: {e}")
        return jsonify({'ok': True})

    return app


if __name__ == '__main__':
    def get_resource_path(relative_path):
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)

    try:
        port = int(os.environ.get('YTDL_PORT', '5000'))
    except ValueError:
        port = 5000

    app = create_app(get_resource_path)
    app.run(host='0.0.0.0', port=port, debug=False)
