"""Registra quattro console Windows reali; richiede FFmpeg nel PATH."""
import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verify import check_ports, read_rows, validate_rows


def wait_for(predicate, seconds, message):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.1)
    raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds', type=int, default=30, help='Durata video, minimo 25 secondi')
    args = parser.parse_args()
    if sys.platform != 'win32':
        parser.error('La registrazione delle console richiede Windows.')
    if args.seconds < 25:
        parser.error('Servono almeno 25 secondi per mostrare tre giri completi.')
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        parser.error('FFmpeg non trovato nel PATH (necessario solo per registrare il video).')
    check_ports()
    ctypes.windll.user32.SetProcessDPIAware()
    area = wintypes.RECT()
    ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(area), 0)
    width, height = area.right - area.left, area.bottom - area.top
    # Il taskbar resta fuori dall'inquadratura; registro solo l'area delle console.
    width, height = width // 2 * 2, height // 2 * 2
    folder = ROOT / 'evidence' / 'video'
    folder.mkdir(parents=True, exist_ok=True)
    video = ROOT / 'video_dimostrativo.mp4'
    windows, recorder = [], None
    print('Apro quattro console reali; il video registra lo schermo principale.', flush=True)
    with tempfile.TemporaryDirectory(prefix='token-ring-demo-') as temporary:
        control = Path(temporary)
        try:
            for node in range(1, 5):
                windows.append(subprocess.Popen(
                    [str(Path(os.environ['SystemRoot']) / 'System32' / 'conhost.exe'),
                     sys.executable, '-u', str(ROOT / 'tools' / 'demo_terminal.py'), str(node), str(control)],
                    cwd=ROOT,
                ))
            wait_for(lambda: all((control / f'ready{n}').exists() for n in range(1, 5)), 20,
                     'Una console non e\' pronta: controllare le finestre aperte.')
            time.sleep(1)
            with (folder / 'ffmpeg.log').open('w', encoding='utf-8') as log:
                recorder = subprocess.Popen([
                    ffmpeg, '-y', '-hide_banner', '-loglevel', 'info', '-f', 'gdigrab',
                    '-framerate', '15', '-draw_mouse', '0', '-offset_x', str(area.left), '-offset_y', str(area.top),
                    '-video_size', f'{width}x{height}', '-i', 'desktop', '-t', str(args.seconds),
                    '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
                    '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(video),
                ], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log,
                    creationflags=subprocess.CREATE_NO_WINDOW)
                time.sleep(2)
                if recorder.poll() is not None:
                    raise RuntimeError('FFmpeg non avviato: consultare evidence/video/ffmpeg.log')
                (control / 'start').touch()
                print('Registrazione in corso: ATM1 parte per ultimo, token e transazioni live.', flush=True)
                # Lascio una schermata finale leggibile, con tutti i processi arrestati.
                time.sleep(args.seconds - 6)
                (control / 'stop').touch()
                wait_for(lambda: all((control / f'done{n}').exists() for n in range(1, 5)), 8,
                         'Un processo ATM non si e\' arrestato correttamente.')
                recorder.wait(timeout=15)
                if recorder.returncode:
                    raise RuntimeError('Registrazione fallita: consultare evidence/video/ffmpeg.log')
            result = validate_rows(read_rows(folder, strict=True), 'demo')
            manifest = {
                'video': video.name, 'resolution': f'{width}x{height}', 'fps': 15,
                'duration_seconds': args.seconds,
                'atm_pids': {str(n): int((control / f'pid{n}').read_text()) for n in range(1, 5)},
                'validation': result,
            }
            (folder / 'recording.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
            (folder / 'results.txt').write_text(result + '\n', encoding='utf-8')
            print(f'{result}\nVideo: {video}', flush=True)
        finally:
            (control / 'stop').touch()
            if recorder is not None and recorder.poll() is None:
                try:
                    recorder.communicate(b'q\n', timeout=10)
                except subprocess.TimeoutExpired:
                    recorder.kill()
                    recorder.wait(timeout=5)
            # I wrapper hanno un thread dedicato alla terminazione dei figli.
            time.sleep(1)
            (control / 'close').touch()
            for window in windows:
                try:
                    window.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    # Termino solo l'albero di processi creato per questa demo.
                    subprocess.run(['taskkill', '/PID', str(window.pid), '/T', '/F'],
                                   capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    return 0


if __name__ == '__main__':
    sys.exit(main())
