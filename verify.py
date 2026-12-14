"""Test di transazioni, CLI e ring con quattro processi TCP reali."""
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

from atm import BASE, HOST, transaction

ROOT = Path(__file__).resolve().parent


def check_ports():
    """Fallisco prima di avviare processi se un altro ring e' gia' attivo."""
    listeners = []
    try:
        for node in range(1, 5):
            listener = socket.socket()
            listeners.append(listener)
            if sys.platform == 'win32':
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            listener.bind((HOST, BASE + node))
    except OSError as exc:
        raise RuntimeError(f'Porta {BASE + node} occupata: arrestare gli altri ATM.') from exc
    finally:
        for listener in listeners:
            listener.close()


def read_rows(folder, strict=False):
    rows = []
    for path in sorted(folder.glob('atm*.jsonl')):
        for line in path.read_text(encoding='utf-8').splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                if strict:
                    raise AssertionError(f'Log non JSON in {path.name}: {line}')
                # Il processo potrebbe non aver ancora completato l'ultima riga.
    return rows


def validate_rows(rows, scenario):
    """Verifica anche i log della registrazione, senza partecipare al protocollo."""
    ready = [r for r in rows if r['event'] == 'READY']
    assert sorted(r['atm'] for r in ready) == [1, 2, 3, 4], 'Devono partire tutti i quattro nodi'
    assert all(r['port'] == BASE + r['atm'] and r['successor'] == r['atm'] % 4 + 1 for r in ready)
    begins = sorted((r for r in rows if r['event'] == 'TX_BEGIN'), key=lambda r: r['tx'])
    ends = sorted((r for r in rows if r['event'] == 'TX_END'), key=lambda r: r['tx'])
    expected_balances = [80000, 90000, 40000] + ([40000] if scenario == 'reject' else [])
    assert [r['balance'] for r in ends] == expected_balances, 'Saldi transazioni errati'
    assert [r['result'] for r in ends] == ['OK', 'OK', 'OK'] + (['REJECTED'] if scenario == 'reject' else [])
    assert [r['atm'] for r in ends] == [2, 3, 4] + ([4] if scenario == 'reject' else [])
    assert [r['tx'] for r in begins] == [r['tx'] for r in ends] == list(range(1, len(ends) + 1))
    for begin, end in zip(begins, ends):
        assert begin['atm'] == end['atm'] and begin['hop'] == end['hop'] and begin['time'] <= end['time']
        assert transaction(begin['balance'], begin['operation'], begin['amount']) == (end['balance'], end['result'])
    assert all(a['time'] <= b['time'] and a['hop'] < b['hop'] for a, b in zip(ends, begins[1:]))
    received = sorted((r for r in rows if r['event'] == 'TOKEN_RECEIVED'), key=lambda r: r['hop'])
    assert len(received) >= 13, 'Servono almeno tre giri completi e il ritorno ad ATM1'
    assert [r['hop'] for r in received] == list(range(len(received))), 'Token duplicato o hop mancante'
    assert all(r['atm'] == r['hop'] % 4 + 1 for r in received), 'Ordine del ring errato'
    assert received[0]['balance'] == 100000 and received[0]['tx'] == 0
    forwards = {r['hop']: r for r in rows if r['event'] == 'TOKEN_FORWARD'}
    for row in received[1:]:
        sent = forwards[row['hop']]
        assert sent['successor'] == row['atm'] and sent['atm'] == (row['atm'] - 2) % 4 + 1
        assert (sent['balance'], sent['tx']) == (row['balance'], row['tx']), 'Token alterato nel trasferimento'
    assert all(r['balance'] == 40000 for r in received if r['hop'] >= 4), 'Saldo non conservato nei giri successivi'
    return f'{scenario}: PASS; {len(ends)} transazioni, saldo finale {ends[-1]["balance"]/100:.2f} EUR, {len(received)} ricezioni consecutive; 4 nodi'


def verify(scenario):
    check_ports()
    processes, files = [], []
    folder = ROOT / 'evidence' / scenario
    folder.mkdir(parents=True, exist_ok=True)
    try:
        for node in (2, 3, 4, 1):
            handle = (folder / f'atm{node}.jsonl').open('w', encoding='utf-8')
            files.append(handle)
            processes.append(subprocess.Popen(
                [sys.executable, '-u', str(ROOT / 'atm.py'), str(node), '--delay', '0.12', '--scenario', scenario],
                cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT,
            ))
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            time.sleep(.1)
            assert all(p.poll() is None for p in processes), f'Un ATM si e\' arrestato: consultare {folder}'
            rows = read_rows(folder)
            if any(r['event'] == 'TOKEN_RECEIVED' and r['hop'] >= 12 for r in rows):
                break
        else:
            raise AssertionError(f'Timeout del ring: consultare {folder}')
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        for handle in files:
            handle.close()
    return validate_rows(read_rows(folder, strict=True), scenario)


def check_transactions():
    cases = [
        (100, 'deposit', 50, (150, 'OK')),
        (100, 'withdraw', 50, (50, 'OK')),
        (100, 'withdraw', 100, (0, 'OK')),
        (100, 'withdraw', 101, (100, 'REJECTED')),
        (0, 'withdraw', 1, (0, 'REJECTED')),
        (0, 'deposit', 1, (1, 'OK')),
        (100, 'transfer', 1, (100, 'REJECTED')),
    ]
    for amount in (0, -1, 1.5, True, '10', None):
        for operation in ('deposit', 'withdraw'):
            cases.append((100, operation, amount, (100, 'REJECTED')))
    for balance, operation, amount, expected in cases:
        assert transaction(balance, operation, amount) == expected, (balance, operation, amount)
    return f'transaction: PASS; {len(cases)} casi, inclusi importi non validi e fondi insufficienti'


def check_cli():
    cases = [('0',), ('5',), ('1', '--delay', '-1'), ('1', '--delay', '11'),
             ('1', '--delay', 'nan'), ('1', '--delay', 'inf'), ('1', '--scenario', 'unknown')]
    for args in cases:
        result = subprocess.run([sys.executable, str(ROOT / 'atm.py'), *args], capture_output=True, timeout=5)
        assert result.returncode == 2, f'CLI non rifiuta {args}: {result.returncode}'
    return f'CLI: PASS; {len(cases)} argomenti non validi rifiutati'


def main():
    results = []
    try:
        for check in (check_transactions, check_cli, lambda: verify('demo'), lambda: verify('reject')):
            results.append(check())
            print(results[-1], flush=True)
    except Exception as exc:
        results.append(f'FAIL: {type(exc).__name__}: {exc}')
        print(results[-1], file=sys.stderr, flush=True)
        return 1
    finally:
        (ROOT / 'evidence').mkdir(exist_ok=True)
        (ROOT / 'evidence' / 'results.txt').write_text('\n'.join(results) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
