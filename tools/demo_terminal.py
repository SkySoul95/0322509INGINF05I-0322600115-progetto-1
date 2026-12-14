"""Console dimostrativa: visualizza e conserva lo stdout del vero processo ATM."""
import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]


def configure_console(node):
    # Ogni console configura soltanto la propria finestra e il proprio output.
    user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
    user.SetProcessDPIAware()
    kernel.GetConsoleWindow.restype = wintypes.HWND
    kernel.GetStdHandle.restype = wintypes.HANDLE
    window = kernel.GetConsoleWindow()
    kernel.SetConsoleTitleW(f'Token Ring - ATM {node} - TCP {9100 + node}')
    handle = kernel.GetStdHandle(-11)
    mode = wintypes.DWORD()
    kernel.GetConsoleMode(handle, ctypes.byref(mode))
    kernel.SetConsoleMode(handle, mode.value | 4)

    class Font(ctypes.Structure):
        _fields_ = [('size', wintypes.ULONG), ('index', wintypes.DWORD),
                    ('coord', wintypes._COORD), ('family', wintypes.UINT),
                    ('weight', wintypes.UINT), ('face', wintypes.WCHAR * 32)]

    font = Font()
    font.size = ctypes.sizeof(font)
    font.coord.X, font.coord.Y = 0, 16
    font.family, font.weight, font.face = 54, 400, 'Consolas'
    kernel.SetCurrentConsoleFontEx(handle, False, ctypes.byref(font))
    area = wintypes.RECT()
    user.SystemParametersInfoW(48, 0, ctypes.byref(area), 0)
    width, height = area.right - area.left, area.bottom - area.top
    x = area.left + ((node - 1) % 2) * (width // 2)
    y = area.top + ((node - 1) // 2) * (height // 2)
    user.ShowWindow(window, 1)
    user.SetWindowPos(window, 0, x - 7, y, width // 2 + 14, height // 2 + 7, 0x0040)
    size = os.get_terminal_size()
    return min(88, size.columns - 1), min(24, size.lines - 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('node', type=int, choices=range(1, 5))
    parser.add_argument('control', type=Path)
    args = parser.parse_args()
    node, control = args.node, args.control
    columns, rows = configure_console(node)
    history, transactions = [], []
    child = None
    status = 'IN ATTESA DI AVVIO'
    balance, hop = '---', '---'
    color = '\033[96m'

    def render():
        lines = [
            f'{color}TOKEN RING BANCARIO | ATM {node} | TCP {9100 + node}\033[0m',
            'Ring: ATM1 -> ATM2 -> ATM3 -> ATM4 -> ATM1',
            f'Processo ATM: {child.pid if child else "in avvio"} | Successore: ATM {node % 4 + 1}',
            '-' * columns,
            f'{color}{status}\033[0m',
            f'SALDO: EUR {balance}    |    HOP: {hop}',
            '-' * columns,
            'TRANSAZIONI DI QUESTO NODO (importi in EUR)',
            *(transactions or ['Nessuna transazione eseguita']),
        ]
        while len(lines) < 11:
            lines.append('')
        lines.extend(['-' * columns, 'LOG LIVE (stdout di atm.py; JSON completo in evidence/video/)'])
        lines.extend(history[-max(1, rows - len(lines)):])
        while len(lines) < rows:
            lines.append('')
        print('\033[?25l\033[H\033[2J' + '\n'.join(lines), end='', flush=True)

    render()
    (control / f'ready{node}').touch()
    try:
        while not (control / 'start').exists():
            if (control / 'stop').exists():
                return 0
            time.sleep(.05)
        if node == 1:
            # ATM1 crea il token dopo che gli altri listener sono stati avviati.
            time.sleep(2)
        log_path = ROOT / 'evidence' / 'video' / f'atm{node}.jsonl'
        with log_path.open('w', encoding='utf-8', buffering=1) as log:
            child = subprocess.Popen(
                [sys.executable, '-u', str(ROOT / 'atm.py'), str(node), '--delay', '1.3'],
                cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding='utf-8', creationflags=subprocess.CREATE_NO_WINDOW,
            )
            (control / f'pid{node}').write_text(str(child.pid))

            def stop_when_requested():
                while child.poll() is None:
                    if (control / 'stop').exists():
                        child.terminate()
                        return
                    time.sleep(.05)

            threading.Thread(target=stop_when_requested, daemon=True).start()
            for line in child.stdout:
                log.write(line)
                row = json.loads(line)
                event = row['event']
                stamp = row['time'].split('T')[1]
                if 'balance' in row:
                    balance = f'{row["balance"] / 100:.2f}'
                    hop = row['hop']
                if event == 'READY':
                    status = 'READY - listener TCP attivo, in attesa del token'
                    text = f'{stamp} READY porta={row["port"]}'
                elif event == 'TOKEN_RECEIVED':
                    status, color = 'TOKEN RICEVUTO - accesso esclusivo al conto', '\033[92m'
                    text = f'{stamp} TOKEN_RECEIVED hop={hop} EUR={balance}'
                elif event == 'TOKEN_FORWARD':
                    status, color = f'TOKEN INOLTRATO -> ATM {row["successor"]}', '\033[96m'
                    text = f'{stamp} TOKEN_FORWARD ->ATM{row["successor"]} hop={hop}'
                elif event == 'TX_BEGIN':
                    operation = 'PRELIEVO' if row['operation'] == 'withdraw' else 'DEPOSITO'
                    description = f'{operation} EUR {row["amount"]/100:.2f}'
                    text = f'{stamp} TX_BEGIN #{row["tx"]} {operation} {row["amount"]/100:.2f}'
                elif event == 'TX_END':
                    result = f'TX #{row["tx"]}: {description}'
                    transactions.extend([result, f'  {row["result"]} -> saldo EUR {balance}'])
                    text = f'{stamp} TX_END #{row["tx"]} {row["result"]} EUR={balance}'
                else:
                    text = line.rstrip()
                history.append(text)
                render()
            child.wait(timeout=5)
            if not (control / 'stop').exists():
                raise RuntimeError(f'ATM{node} terminato: {child.returncode}')
        status = 'RUN COMPLETATO - processo ATM arrestato'
        color = '\033[93m'
        render()
        (control / f'done{node}').touch()
        # Mantengo visibili i risultati fino al termine della registrazione.
        while not (control / 'close').exists():
            time.sleep(.1)
        return 0
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            child.wait(timeout=5)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception:
        import traceback
        traceback.print_exc()
        time.sleep(10)
        sys.exit(1)
