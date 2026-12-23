# Gertie / Cheryl: Actual Budget access

> **Superseded 2026-12-22.** The assistants VM no longer filters outbound traffic: every account may reach any internal address, and UFW filters inbound only ([assistants-vm-traefik-plan.md](assistants-vm-traefik-plan.md), Phase 2). The exception, playbook and verify script described below were removed. Kept as a record.

## Scope and canonical source

Ritchie approved the minimum exception after an observed firewall rejection:
only Linux account `cheryl` on assistants (10.1.0.43) to 10.1.0.42 TCP 443.
The approved destination is `https://actual.family.macapinlac.network`.
An IP/port firewall cannot isolate an HTTPS hostname: other virtual hosts at
10.1.0.42:443 are also reachable by Cheryl. No subnet/all-user/all-port allowance
was added. Existing protections and unrelated rules are retained.

Desired state is `roles/hermes-family/defaults/main.yml` (relative to `ansible/`),
`hermes_family_account_lan_allow`; the existing nftables template renders it.
The focused playbook adds just the new rule to the existing managed allowlist
block, validates the candidate with `nft -c -f`, then applies it without service
restarts. Never render the whole template from stale local assistant inventory.
The older BlueBubbles-only deployment asserts its original single-entry scope
and is not the workflow for this expanded allowlist.

Run from `/home/ritchie/workspace/hwhl`, using strict-SSH wrappers on PATH and
explicit inventory (do not load manual inventory or secret group vars):

```sh
ANSIBLE_CONFIG=$PWD/ansible/ansible.cfg ansible-playbook -i '10.1.0.43,' ansible/hermes-actual-access.yml --limit 10.1.0.43 --syntax-check
ANSIBLE_CONFIG=$PWD/ansible/ansible.cfg ansible-playbook -i '10.1.0.43,' ansible/hermes-actual-access.yml --limit 10.1.0.43
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -m unittest discover -s ansible/roles/hermes-family/tests -p test_account_lan_allow.py -v
```

## Observed deployment and acceptance

Deployment 2026-12-14 UTC: exit 0, ok=12 changed=5 unreachable=0 failed=0.
Root-only pre-change persistent/live firewall snapshots:
`/var/lib/hermes-family/firewall-backups/cheryl-actual-20261214T040721Z/`
(`nftables.conf`, `nftables-live.json`). No credentials in those snapshots.

Before: as Cheryl, curl exit 7, HTTP 000; no approved rule existed.
After, exact live output-chain rule:
`meta skuid 1003 ip daddr 10.1.0.42 tcp dport 443 accept # handle 28`
followed by LAN reject handle 29. Handles are runtime-specific, not identifiers
for future unattended deletion.

`verify-actual-access.py` exited 0 and established:
- Exactly one approved rule before LAN rejection.
- All unrelated live rules structurally unchanged, excluding handles/counters.
- Persistent contents unchanged except the single allowance line.
- Persistent nft syntax passes.
- Root to 10.1.0.42:443 remains rejected (errno 113).
- Cheryl to 10.1.0.42:22 remains rejected (errno 113).
- Cheryl HTTPS /info succeeds with default certificate validation.

Independent curl as Cheryl: exit 0, HTTP 200, TLS verify result 0,
remote 10.1.0.42. Unauthenticated /info reports server version `26.12.0`.
The full ruleset application resets packet counters; no broad deployment,
listener change, service restart or reboot was performed.

As Cheryl, with HOME=/home/cheryl, the documented per-user command ran:
`npm install -g --prefix /home/cheryl/.local @actual-app/api@26.12.0`
Exit 0. It installed the requested package and its dependency tree (npm reported
35 packages); no other top-level package was requested. Reading the installed
package.json as Cheryl returned `26.12.0`, exit 0.

Exact skill check, working directory `/opt/macapinlac-assistant-skills/adult/actual-budget`:
`node scripts/actual-budget-cli.js check`
Executed as Cheryl with a clean non-login environment (HOME and PATH only):
exit 2, missing ACTUAL_BUDGET_URL, ACTUAL_BUDGET_PASSWORD, ACTUAL_BUDGET_SYNC_ID.
This is not evidence that those variables are absent in Gertie's normal runtime.
It proves the missing-module blocker is removed, not authenticated success.
No .env/auth/secret files were read, no credentials or financial amounts printed,
and no other assistant profile was edited. No budget cache was created by this
failed check (configuration validation precedes cache initialization).

Remaining functional acceptance: Gertie must run that exact check through her
normal authorized runtime, returning only success/failure and version agreement.
Do not copy secrets, read process environments, or source .env to bypass this
boundary. No authenticated budget retrieval was attempted in this deployment.
Reboot persistence is configured but not reboot-tested.

## Rollback (separately authorized; not executed)

Remove only the Actual allowance from the canonical account map and the matching
line inside `/etc/nftables.conf` using scoped Ansible; validate with `nft -c -f`
before applying. Preserve the existing BlueBubbles entries and all unrelated
rules. Compare against the root-only snapshots first; do not restore a whole old
file over subsequent firewall changes. Existing established connections may
remain accepted by the existing conntrack rule; immediate session revocation
would require separately scoped approval, not broad conntrack flushing.

If package removal is approved, as Cheryl use:
`npm uninstall -g --prefix /home/cheryl/.local @actual-app/api`
Do not delete caches/budget data as rollback. No rollback was executed.
