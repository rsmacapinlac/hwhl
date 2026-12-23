# Gertie / Cheryl: BlueBubbles network access

> **Superseded 2026-12-22.** The assistants VM no longer filters outbound traffic: every account may reach any internal address, and UFW filters inbound only ([assistants-vm-traefik-plan.md](assistants-vm-traefik-plan.md), Phase 2). The exception, playbook and verify script described below were removed. Kept as a record.

## Approved scope and implementation

On `assistants.int.macapinlac.network` (10.1.0.43), allow only the existing Linux
account `cheryl` (observed UID 1003) to connect to Cheryl's Mac mini at
**10.1.0.234, TCP 1234**. This is an egress exception, not a listener/public route
or account-wide LAN access. Ritchie explicitly approved this scope.

The original failure was reproducible as Cheryl: TCP failed immediately with
errno 113 and unauthenticated HTTP returned 000. From the existing LAN-enabled
Ritchie account, TCP worked and BlueBubbles returned HTTP 401. Live nftables
confirmed there was no Cheryl exception before the generic LAN reject.

Desired configuration lives in
`ansible/roles/hermes-family/defaults/main.yml` under
`hermes_family_account_lan_allow`. The general nftables template renders the same
account/destination/port rule. The focused playbook is:

```sh
./bin/ansible-playbook.sh hermes-bluebubbles-access.yml --syntax-check --limit assistants.int.macapinlac.network
./bin/ansible-playbook.sh hermes-bluebubbles-access.yml --limit assistants.int.macapinlac.network
```

Use the strict SSH wrappers on PATH. This playbook patches only its managed
allowlist block in the existing `/etc/nftables.conf`, validates with `nft -c`,
then applies it if changed. It does not run the full family role, install anything,
change Hermes config/credentials, restart gateways or send messages.

The local assistant inventory is stale and omits Cheryl. Do not render the full
firewall from it merely to add one exception: that could erase working unrelated
rules, including Cheryl's 9120 ingress. Reconcile inventory separately through
the laptop-owned working-file sync. The checked-in host/account map ensures the
new exception is not lost during a later correctly scoped template deployment.
A missing target account makes nft validation fail rather than creating an account.

## Verification

Deployment exited 0 (`ok=14 changed=5 failed=0 unreachable=0`). Read-back proved:

- Exactly one live rule: `meta skuid 1003 ip daddr 10.1.0.234 tcp dport 1234 accept`.
- All unrelated live rules match the pre-change snapshot after excluding only
  handles and packet counters; persistent contents outside the managed block match.
- Running the unauthenticated BlueBubbles ping **as Cheryl** now returns HTTP 401.
  That proves reachability and the server's authentication boundary, not validity
  of Gertie's stored credential or message-reading/sending functionality.
- An unapproved UID (root) still gets errno 113 at the exact same destination.
- Hermes 9119/9120 still return their expected HTTP 302 sign-in redirects.
- Both gateway PIDs are unchanged: Ritchie 109557, Cheryl 134991. API listeners
  8642/8643 remain absent. No gateway restart was needed.

The template regression test was observed failing before implementation (missing
rule), then passing after it. It uses system Python's existing YAML/Jinja packages:

```sh
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -m unittest discover -s ansible/roles/hermes-family/tests -p 'test_account_lan_allow.py' -v
```

The live verification helper is
`ansible/roles/hermes-family/scripts/verify-account-lan-allow.py`. It makes no
credentialed requests and reads/sends no messages. Ansible ad-hoc `script` may
label its read-only execution CHANGED; the playbook overrides that label.

nftables was active and enabled, and the persistent file was updated. Reboot
survival has not been exercised; no reboot is authorized by this change.

## Recovery and remaining acceptance

Original pre-change firewall snapshots are root-only on assistants:
`/var/lib/hermes-family/firewall-backups/cheryl-bluebubbles-20261207T052404Z/`.
They contain `nftables.conf` and `nftables-live.json`, not BlueBubbles credentials.

For a separately approved rollback, first check for subsequent firewall changes.
Remove only this managed allowlist block via Ansible, validate with `nft -c -f`,
then reload the persistent rules. Revert the corresponding host/account map and
template configuration so a later deployment cannot restore the exception. The
original snapshot can restore baseline only if there is no unrelated later drift.
Do not delete data or snapshots, broaden LAN access, or change credentials as repair.

Next functional acceptance: have Gertie retry a read-only BlueBubbles operation.
If it fails, distinguish credential/configuration errors from network failures;
never ask for a password in chat or assume HTTP 401 proves authenticated access.
Repository changes have not been committed/pushed.
