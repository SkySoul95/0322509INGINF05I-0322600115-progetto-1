"""Simulazione Token Ring: quattro processi, un conto, un token."""
import argparse
import json
import socket
import time
from collections import deque
from datetime import datetime

HOST = '127.0.0.1'
BASE = 9100
DEMO = {1: [], 2: [('withdraw', 20000)], 3: [('deposit', 10000)], 4: [('withdraw', 50000)]}


def transaction(balance, operation, amount):
    # Valido prima di modificare il saldo, espresso in centesimi interi.
    if type(amount) is not int or amount <= 0 or operation not in ('deposit', 'withdraw'):
        return balance, 'REJECTED'
    if operation == 'withdraw' and amount > balance:
        return balance, 'REJECTED'
    return balance + (amount if operation == 'deposit' else -amount), 'OK'


def run(node, delay, scenario):
    successor = node % 4 + 1
    pending = deque(DEMO[node])
    if scenario == 'reject' and node == 4:
        pending.append(('withdraw', 999999))
    def log(event, **fields):
        print(json.dumps(dict(time=datetime.now().isoformat(timespec='milliseconds'), atm=node, event=event, **fields)), flush=True)
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, BASE + node))
        listener.listen(1)
        log('READY', port=BASE + node, successor=successor)
        # Creo il token una sola volta, esclusivamente nel processo ATM1.
        token = {'balance': 100000, 'hop': 0, 'tx': 0} if node == 1 else None
        while True:
            if token is None:
                # Uso una connessione per messaggio: EOF delimita il JSON.
                conn, _ = listener.accept()
                with conn, conn.makefile('rb') as stream:
                    raw = stream.read(4097)
                    if len(raw) > 4096:
                        raise ValueError('Messaggio troppo grande')
                    token = json.loads(raw)
                if set(token) != {'balance', 'hop', 'tx'} or any(type(v) is not int or v < 0 for v in token.values()) or token['hop'] % 4 != node - 1:
                    raise ValueError('Token non valido')
            log('TOKEN_RECEIVED', **token)
            if pending:
                # Entro nella sezione critica solo mentre detengo il token.
                op, amount = pending.popleft()
                token['tx'] += 1
                log('TX_BEGIN', operation=op, amount=amount, **token)
                token['balance'], result = transaction(token['balance'], op, amount)
                log('TX_END', result=result, **token)
            # La pausa opzionale simula la latenza del collegamento, non un lock.
            time.sleep(delay)
            token['hop'] += 1
            payload = json.dumps(token).encode()
            # Ritento solo la connessione, mai una trasmissione dall'esito incerto.
            while True:
                try:
                    conn = socket.create_connection((HOST, BASE + successor), timeout=1)
                    break
                except OSError:
                    time.sleep(.2)
            with conn:
                log('TOKEN_FORWARD', successor=successor, **token)
                conn.sendall(payload)
                conn.shutdown(socket.SHUT_WR)
            token = None


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('node', type=int, choices=range(1, 5))
    parser.add_argument('--delay', type=float, default=0, help='Latenza dimostrativa in secondi')
    parser.add_argument('--scenario', choices=['demo', 'reject'], default='demo')
    args = parser.parse_args()
    if not 0 <= args.delay <= 10:
        parser.error('delay deve essere tra 0 e 10')
    try:
        run(args.node, args.delay, args.scenario)
    except KeyboardInterrupt:
        print('ATM arrestato; riavviare tutti i nodi per una nuova sessione.')
