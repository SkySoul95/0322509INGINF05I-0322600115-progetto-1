"""Avvio quattro processi separati e verifico i log senza coordinare il ring."""
import json
import subprocess
import sys
import time
from pathlib import Path
from atm import transaction


def verify(scenario):
    processes = []
    files = []
    folder = Path('evidence') / scenario
    folder.mkdir(parents=True, exist_ok=True)
    try:
        for node in (2, 3, 4, 1):
            f = (folder / f'atm{node}.jsonl').open('w')
            files.append(f)
            processes.append(subprocess.Popen([sys.executable, 'atm.py', str(node), '--delay', '0.12', '--scenario', scenario], stdout=f, stderr=subprocess.STDOUT))
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            time.sleep(.15)
            rows = [json.loads(line) for p in folder.glob('*.jsonl') for line in p.read_text().splitlines() if line.startswith('{') and line.endswith('}')]
            if any(r['event'] == 'TOKEN_RECEIVED' and r['hop'] >= 12 for r in rows):
                break
        else:
            raise AssertionError('Timeout')
    finally:
        for p in processes: p.terminate()
        for p in processes: p.wait(timeout=5)
        for f in files: f.close()
    begins = sorted((r for r in rows if r['event']=='TX_BEGIN'), key=lambda r:r['tx'])
    ends = sorted((r for r in rows if r['event']=='TX_END'), key=lambda r:r['tx'])
    assert [r['balance'] for r in ends] == ([80000,90000,40000] if scenario=='demo' else [80000,90000,40000,40000])
    assert [r['tx'] for r in begins] == [r['tx'] for r in ends] == list(range(1,len(ends)+1))
    for a,b in zip(begins,ends):
        assert a['atm']==b['atm'] and a['hop']==b['hop'] and a['time']<=b['time']
        assert transaction(a['balance'],a['operation'],a['amount'])==(b['balance'],b['result'])
    assert all(a['time']<=b['time'] and a['hop']<b['hop'] for a,b in zip(ends,begins[1:]))
    received = sorted(r['hop'] for r in rows if r['event']=='TOKEN_RECEIVED')
    assert received == list(range(len(received)))
    print(f'{scenario}: PASS; {len(ends)} transazioni, saldo finale {ends[-1]["balance"]/100:.2f} EUR, {len(received)} ricezioni consecutive')

if __name__=='__main__':
    assert transaction(100,'deposit',0)==(100,'REJECTED')
    assert transaction(100,'withdraw',101)==(100,'REJECTED')
    assert transaction(100,'withdraw',100)==(0,'OK')
    verify('demo')
    verify('reject')
