#!/usr/bin/env python3
"""Verify this one approved firewall change without reading credentials/messages."""
import json
from pathlib import Path
import pwd
import re
import subprocess
import sys

backup = Path(sys.argv[1])
uid = pwd.getpwnam('cheryl').pw_uid
expected_expr = [
    {'match': {'op': '==', 'left': {'meta': {'key': 'skuid'}}, 'right': uid}},
    {'match': {'op': '==', 'left': {'payload': {'protocol': 'ip', 'field': 'daddr'}}, 'right': '10.1.0.234'}},
    {'match': {'op': '==', 'left': {'payload': {'protocol': 'tcp', 'field': 'dport'}}, 'right': 1234}},
    {'accept': None},
]


def is_expected(entry):
    rule = entry.get('rule', {})
    return (rule.get('family'), rule.get('table'), rule.get('chain'), rule.get('expr')) == (
        'inet', 'filter', 'output', expected_expr)


def clean(value):
    if isinstance(value, dict):
        return {key: ({} if key == 'counter' else clean(item))
                for key, item in value.items() if key != 'handle'}
    if isinstance(value, list):
        return [clean(item) for item in value]
    return value


before = json.loads((backup / 'nftables-live.json').read_text())['nftables']
after = json.loads(subprocess.check_output(['nft', '-j', 'list', 'ruleset'], text=True))['nftables']
assert sum(is_expected(item) for item in after) == 1, 'Expected exactly one account/destination/port rule'
strip_expected = lambda rows: [clean(item) for item in rows if 'metainfo' not in item and not is_expected(item)]
assert strip_expected(before) == strip_expected(after), 'Unrelated live firewall rules changed'
strip_block = lambda text: re.sub(
    r'^    # BEGIN ANSIBLE HERMES ACCOUNT LAN ALLOWLIST\n.*?^    # END ANSIBLE HERMES ACCOUNT LAN ALLOWLIST\n',
    '', text, flags=re.M | re.S)
assert strip_block((backup / 'nftables.conf').read_text()) == strip_block(Path('/etc/nftables.conf').read_text()), 'Unrelated persistent firewall content changed'
print('PASS: one Cheryl UID -> 10.1.0.234:1234/TCP rule; all unrelated live/persistent rules unchanged')

# Actual no-credential request from the affected account, not a root reachability check.
result = subprocess.run([
    'runuser', '-u', 'cheryl', '--', 'curl', '--noproxy', '*', '--silent', '--show-error',
    '--output', '/dev/null', '--write-out', '%{http_code}', '--connect-timeout', '4',
    '--max-time', '6', 'http://10.1.0.234:1234/api/v1/ping',
], capture_output=True, text=True)
assert result.returncode == 0 and result.stdout == '401', 'BlueBubbles reachability/auth-boundary test failed'
print('PASS: as Cheryl, BlueBubbles answers HTTP 401 without credentials (no messages accessed or sent)')

# Root has no approved LAN exception: the new rule must not apply to all accounts.
probe = subprocess.run([
    'python3', '-c',
    'import socket; s=socket.socket(); s.settimeout(3); '
    'result=s.connect_ex(("10.1.0.234",1234)); s.close(); print(result)',
], capture_output=True, text=True, check=True)
assert probe.stdout.strip() == '113', 'Unexpected access from an unapproved UID'
print('PASS: unapproved root UID remains rejected (errno 113) at the same destination')

for port in (9119, 9120):
    result = subprocess.run([
        'curl', '--noproxy', '*', '--silent', '--output', '/dev/null', '--write-out', '%{http_code}',
        '--max-time', '6', 'http://10.1.0.43:' + str(port) + '/',
    ], capture_output=True, text=True)
    assert result.returncode == 0 and result.stdout == '302', 'Existing Hermes webapp health changed'
    print('PASS: existing Hermes listener ' + str(port) + ' retains login redirect')
