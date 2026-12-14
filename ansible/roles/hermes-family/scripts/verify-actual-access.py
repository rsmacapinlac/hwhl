#!/usr/bin/env python3
"""No credentials: verify only the approved firewall delta and HTTPS /info."""
import json
from pathlib import Path
import pwd
import subprocess
import sys

backup = Path(sys.argv[1])
uid = pwd.getpwnam('cheryl').pw_uid
expr = [
    {'match': {'op': '==', 'left': {'meta': {'key': 'skuid'}}, 'right': uid}},
    {'match': {'op': '==', 'left': {'payload': {'protocol': 'ip', 'field': 'daddr'}}, 'right': '10.1.0.42'}},
    {'match': {'op': '==', 'left': {'payload': {'protocol': 'tcp', 'field': 'dport'}}, 'right': 443}},
    {'accept': None},
]

def expected(row):
    r = row.get('rule', {})
    return (r.get('family'), r.get('table'), r.get('chain'), r.get('expr')) == ('inet', 'filter', 'output', expr)

def clean(v):
    if isinstance(v, dict):
        return {k: ({} if k == 'counter' else clean(x)) for k, x in v.items() if k != 'handle'}
    if isinstance(v, list):
        return [clean(x) for x in v]
    return v

before = json.loads((backup / 'nftables-live.json').read_text())['nftables']
after = json.loads(subprocess.check_output(['nft', '-j', 'list', 'ruleset'], text=True))['nftables']
assert sum(map(expected, after)) == 1, 'Expected exactly one approved rule'
strip = lambda rows: [clean(r) for r in rows if 'metainfo' not in r and not expected(r)]
assert strip(before) == strip(after), 'Unrelated live rules changed'
line = '    meta skuid "cheryl" ip daddr 10.1.0.42 tcp dport 443 accept\n'
old = (backup / 'nftables.conf').read_text()
new = Path('/etc/nftables.conf').read_text()
assert new.count(line) == 1
assert old.replace(line, '') == new.replace(line, ''), 'Unrelated persistent content changed'
output = [r['rule'] for r in after if r.get('rule', {}).get('chain') == 'output']
allow_index = next(i for i, r in enumerate(output) if r.get('expr') == expr)
reject_index = next(i for i, r in enumerate(output) if any('reject' in x for x in r.get('expr', [])))
assert allow_index < reject_index
print('PASS: exactly one Cheryl UID %s -> 10.1.0.42:443/TCP allowance before LAN rejection; unrelated live/persistent rules unchanged' % uid)
subprocess.run(['nft', '-c', '-f', '/etc/nftables.conf'], check=True)
print('PASS: persistent nft syntax')
probe = subprocess.check_output(['python3', '-c', 'import socket; s=socket.socket(); s.settimeout(3); print(s.connect_ex(("10.1.0.42",443))); s.close()'], text=True).strip()
assert probe == '113', 'Unapproved root UID unexpectedly allowed'
print('PASS: unapproved root UID -> 10.1.0.42:443 remains rejected (errno 113)')
probe = subprocess.check_output(['runuser', '-u', 'cheryl', '--', 'python3', '-c', 'import socket; s=socket.socket(); s.settimeout(3); print(s.connect_ex(("10.1.0.42",22))); s.close()'], text=True).strip()
assert probe == '113', 'Unapproved Cheryl destination port unexpectedly allowed'
print('PASS: Cheryl -> 10.1.0.42:22 remains rejected (errno 113)')
result = subprocess.run(['runuser', '-u', 'cheryl', '--', 'curl', '--noproxy', '*', '--fail', '--silent', '--show-error', '--connect-timeout', '4', '--max-time', '10', 'https://actual.family.macapinlac.network/info'], capture_output=True, text=True)
assert result.returncode == 0, 'Cheryl HTTPS /info failed (curl exit %s)' % result.returncode
info = json.loads(result.stdout)
version = info['build']['version']
print('PASS: as Cheryl, HTTPS /info with default certificate verification; server version=' + version)
