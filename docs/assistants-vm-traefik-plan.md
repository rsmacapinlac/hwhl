# Assistants VM: Traefik front door and firewall rewrite (December 2026)

| | |
|---|---|
| **Status** | Phases 1–8 done 2026-12-22 (except Phase 1 step 10, the GwenBot route): Matty on ishigo, UFW inbound only, everyone on Hermes v1.0.8, both assistants at `https://<person>.assistants.macapinlac.network`, web apps on loopback, UFW 22/80/443. Left: Phase 7 step 4 (Ritchie: Tailscale policy) |
| **Goal** | Each person's assistant is reached at `https://<person>.assistants.macapinlac.network` (browser, Hermes Desktop and the official iOS app), and the VM's firewall is a short UFW inbound list in the inventory; assistants may reach any internal address |
| **Host** | VM 308 `assistants` (pve1, 10.1.0.43), `roles/hermes-family` |
| **Related** | [family-assistants-plan.md](family-assistants-plan.md), [tailscale-migration-plan.md](tailscale-migration-plan.md) (parked this work in its "Out of scope"), [hermes-ios-connection-plan.md](hermes-ios-connection-plan.md) (superseded by this plan, Phase 8), [ansible-role-patterns.md](ansible-role-patterns.md) |

Objectives:

| Objective | Done when | Phases |
|---|---|---|
| Assistants by name over HTTPS | `https://ritchie.assistants.macapinlac.network` and `https://cheryl.assistants.macapinlac.network` load with a valid certificate from the LAN and over Tailscale, and each one's sign-in works from a browser, Hermes Desktop and the official iOS app | 3–6 |
| No homelab credentials on the VM | Matty runs on ishigo; the VM holds no Proxmox, Ansible or Terraform keys, no `hwhl` checkout, no Terraform state and no `homelab_config`, and its Proxmox key and deploy key are revoked | 1 |
| Manageable firewall | Every firewall rule on the VM comes from one inventory list applied by UFW; no nftables ruleset, patch playbook or per-rule script remains | 2 |
| Nothing left open that isn't used | The VM accepts only SSH and 80/443 from the LAN; 9119, 9120 and 8642 are closed; the web apps listen on loopback | 7 |

## Decisions (2026-12-22)

| Topic | Decision | Why |
|---|---|---|
| Where Hermes runs | **Stays a native install** under each person's Linux account (`ritchie`, `cheryl`). Traefik is added in front; nothing is containerised | The Docker image is non-root and read-only outside `/opt/data`, so extra tools would need a custom image; separate OS users are a boundary the Hermes docs list (option "A") |
| Hostnames | `<person>.assistants.macapinlac.network`, matching `<service>.<host>.macapinlac.network`. The `traefik` role's wildcard certificate `*.assistants.macapinlac.network` covers them | Same pattern as every other host |
| Exposure | **LAN and Tailscale only.** No edge route, no Cloudflare record, **no Authelia** | Not exposed externally |
| Sign-in | Each web app's own Hermes sign-in (username/password, `HERMES_DASHBOARD_BASIC_AUTH_*`, already set up). Nous Portal OAuth is optional later | Hermes requires a sign-in on any non-loopback URL anyway |
| iOS | The **official** app, "Hermes Agent by Nous Research", connects to the gateway web app over `https://` with no port. **The API server (8642) is not used** and is removed | [Hermes mobile docs](https://hermesagent.com/docs/user-guide/mobile) |
| Matty | **Moves to ishigo** (the Mac mini, `ritchie@10.1.0.231`) as Hermes profile `hwhl`, alongside Gwen. **First phase.** The VM then holds no homelab credentials | Ritchie, 2026-12-22. With outbound open and agents holding shells, the Proxmox root key and Terraform state shouldn't sit in Beatrice's account. Reverses the 2026-12-06 move |
| Traefik | Docker container from the `traefik` role, **host networking, file provider only, no Docker socket** | It routes to native processes on the host, so it needs no labels; the socket would be root-equivalent on a VM where agents have shells |
| Firewall | **UFW, inbound only. Outbound is open: assistants may reach any internal address** (every account, Gertie's included) | Ritchie's decision; see "Firewall design" for the accepted risk |

## Firewall design

### Policy (decided 2026-12-22)

**Assistants may reach any internal address.** The outbound LAN block, the per-account allowlists and `lan_open` are removed for every account, Gertie's included. The firewall's only job is inbound.

Ritchie accepted the risk: a prompt-injected assistant can reach every LAN service, including SSH on every host, the Proxmox web UIs and the router. Only those services' own logins protect them. Before this decision the IPv4 block already had an IPv6 gap: on 2026-12-22, over link-local `fe80::`, Gertie's account could open SSH on all 17 containers, the Proxmox UI (8006) on the nodes, and SSH on the router and the Mac mini.

### What's wrong today

- Outbound rules are declared in five places: `hermes_family_lan_allow`, each assistant's `lan_allow`, `hermes_family_account_lan_allow` (role defaults, keyed by hostname), `lan_open`, `hermes_family_litellm_addr`.
- `templates/nftables.conf.j2` renders the whole file, but `tasks/account-lan-allow.yml`, `hermes-bluebubbles-access.yml` and `hermes-actual-access.yml` patch it line by line, with hard-coded asserts, snapshots and per-rule verify scripts.
- `flush ruleset` deletes every other table, so Docker can't coexist with it.
- UFW is installed but inactive.

### New design: UFW, inbound only

- `default deny incoming`, `default allow outgoing`, IPv6 on (`IPV6=yes`, Ubuntu's default), so inbound IPv6 is denied as well.
- Rules come from one inventory list, applied with `community.general.ufw`. `ufw status numbered` is the readable view.
- **nftables is removed from the role:** `nftables.conf.j2` and the service go away. UFW (iptables-nft) and Docker each keep their own tables, and nothing flushes the other's.

```yaml
# homelab_config/ansible/inventory/proxmox-lxc-config.yml, assistants host vars
hermes_family_firewall_inbound:
  - { port: 22,   from: 10.1.0.0/24, comment: "SSH from control machines" }
  - { port: 80,   from: 10.1.0.0/24, comment: "Traefik (redirects to 443)" }
  - { port: 443,  from: 10.1.0.0/24, comment: "Traefik; Tailscale arrives SNATed as 10.1.0.10" }
  - { port: 9119, from: 10.1.0.0/24, comment: "Beatrice's web app; removed in Phase 7" }
  - { port: 9120, from: 10.1.0.0/24, comment: "Gertie's web app; removed in Phase 7" }
```

**Removed from the role and inventory:** `templates/nftables.conf.j2`, `tasks/account-lan-allow.yml`, `scripts/verify-account-lan-allow.py`, `scripts/verify-actual-access.py`, `ansible/hermes-bluebubbles-access.yml`, `ansible/hermes-actual-access.yml`, and the variables `hermes_family_lan_cidrs`, `hermes_family_dns_servers`, `hermes_family_lan_allow`, `hermes_family_account_lan_allow`, `hermes_family_litellm_addr`, `hermes_family_ssh_from`, `hermes_family_webapp_from`, plus each assistant's `lan_allow` and `lan_open` (used only by the firewall), and `tests/test_account_lan_allow.py`.

**Change process from now on:** edit the inventory list, run the role with `--tags firewall --check --diff`, review, run it for real. Sync the control machines first (the `sync-control-machines` skill).

## Traefik and web app design

```
browser / Desktop / iOS ──https──► ritchie.assistants.macapinlac.network (Pi-hole CNAME → assistants.int)
                                       │ 10.1.0.43:443, Traefik (host network, wildcard cert)
                                       ├─► 127.0.0.1:9119  Beatrice's web app (ritchie account)
                                       └─► 127.0.0.1:9120  Gertie's web app (cheryl account)
```

- **A dedicated play** for `assistants` runs only `traefik` (which pulls in `docker` and `cname` as dependencies). The VM is **not** added to `containers`, which would also deploy Portainer and Diun with the Docker socket.
- **New `traefik` role variables** (defaults keep every other host as it is): `traefik_network_mode` (`host` here), `traefik_docker_provider` (`false` here, so no socket mount), and `traefik_file_routes` (rendered into `config.d/`). Routes use the `secured` middleware (LAN allowlist and headers).
- **Web app settings per assistant** (role, from `webapp:` in the inventory):
  - `webapp.public_url: https://<name>.assistants.macapinlac.network`
  - `webapp.host`: `ansible_host` during the cut-over, `127.0.0.1` at the end (Phase 7)
  - `dashboard.trusted_proxies`: `10.1.0.43` during the cut-over (Traefik connects from the host's own address); loopback is trusted automatically at the end
- **DNS:** two Pi-hole CNAMEs, `ritchie.assistants.macapinlac.network` and `cheryl.assistants.macapinlac.network` → `assistants.int.macapinlac.network`. Write on dns0 only, then `docker restart nebula-sync` on dns0. Check with `resolvectl query --cache=no <name>`.
- **Certificate:** Traefik's Cloudflare DNS challenge. The VM already reaches the internet, including 1.1.1.1:53, which the challenge's propagation check uses.

## 1. How to run this process

Each phase lists **Objective, Downtime, Entry criteria, Steps, Exit gate, If it goes wrong**. **[Ritchie]** marks steps that need Ritchie (a phone, Cheryl, the Tailscale admin console). Record each step in the progress log (§11). Facts collected along the way go in `reports/state/` (see [documenting-cluster-state.md](../sop/documenting-cluster-state.md)), not here.

### 1.1 Rules for every phase

1. **Sync the control machines before and after** any phase that changes the inventory or `homelab_config/` (the `sync-control-machines` skill). One machine edits at a time.
2. **Run Ansible from the laptop** throughout this plan, not from Matty.
3. **Keep an SSH session open** during firewall changes, and test a second login before closing it.
4. **Matrix is the assistants' lifeline.** After every phase, an encrypted DM to Beatrice and to Gertie must get a reply.
5. **Secrets stay in `homelab_config/`.** Web app passwords, the Cloudflare token and anything from the iOS app never go in docs, commits or chat.
6. **Stop at the first surprise.** Log it, then decide.

## 2. Phase 0: Prepare

**Objective:** all. **Downtime:** none. **Entry criteria:** this plan is approved.

**Steps:**

1. Health check ([SOP](../sop/proxmox-cluster-health-check.md)); keep the report as the "before".
2. **Record the current state** in `reports/state/2026-12-xx-assistants-vm.md`: `nft list ruleset`, `ss -tlnp` (what listens on 9119, 9120, 8642), `ufw status`, and each account's Hermes version. The 2026-12-22 audit found: UFW inactive; 8642 (API server) live on Beatrice's gateway and open to the LAN; the IPv6 link-local gap described under "Firewall design".
3. **Check the Cloudflare token's scope.** **[Ritchie]** Traefik on the VM will hold it. If it's a global API key, create a token limited to `Zone:DNS:Edit` on `macapinlac.network` for this host.
4. **Take a vzdump of VM 308** before Phase 1.

**Exit gate:** the state notes exist; the token question is answered; the backup exists.

## 3. Phase 1: Move Matty to ishigo

**Objective:** no homelab credentials on the VM. **Downtime:** Matty is unavailable during the move; Beatrice, Gertie and the homelab are unaffected.

**Entry criteria:** Phase 0's exit gate is passed. Laptop, VM and ishigo are reachable. No Terraform or Ansible run is in progress on the VM.

Ishigo is macOS, runs GwenBot's Hermes as `ritchie`, and isn't in the Ansible inventory. Matty becomes a second profile of that Hermes, so **Gwen's tools can read Matty's keys**: the same trade-off as on the VM, and as before 2026-12-06. The 2026-12-06 archive (`~/hermes-hwhl-matt-retired-20261206.tar.gz` on ishigo) is for reference only; Matty's current memory and sessions are on the VM.

**Steps:**

1. **Freeze the VM copy.** Run the `sync-control-machines` skill laptop ↔ VM one last time (both clean at the same commit; record the Terraform serial). From then on, Matty doesn't run Ansible or Terraform on the VM.
2. **Export Matty:** as `ritchie` on the VM, `hermes profile export hwhl` (it strips keys), and copy the archive to ishigo. Note anything Matty keeps outside the profile (`~/.local/bin` wrappers, `known_hosts`, `~/.ssh/config` entries).
3. **Tooling on ishigo** (written down as a procedure; see the open questions): Ansible at `hermes_family_ansible_core_version` with the same collections, Terraform at `hermes_family_terraform_version`, `gh`, and strict-host-key SSH wrappers as on the VM. Run `terraform init` in the checkout (providers are per platform).
4. **Checkout and keys on ishigo:**
   - clone `rsmacapinlac/hwhl` to `~/workspace/hwhl` with a new write deploy key ("ishigo ritchie (write)");
   - copy the Ansible and Terraform keys from the laptop (mode 600);
   - create a new Proxmox root key and authorize it in `/etc/pve/priv/authorized_keys` with `from="10.1.0.231",no-agent-forwarding,no-port-forwarding,no-X11-forwarding`;
   - seed `known_hosts` from a verified source (the VM's, or each host's `ssh_host_*_key.pub`);
   - authorize the laptop's key in `~/.ssh/authorized_keys`, for the sync skill.
5. **Import the profile** (`hermes profile import`), then set `terminal.cwd ~/workspace/hwhl`, `skills.external_dirs ["~/workspace/hwhl/skills"]` and the timezone. Install `operations/hermes/SOUL.md` per `operations/hermes/README.md`, and put the `LITELLM_API_KEY_HWHL` value in the profile's `.env` as before. If this Hermes isn't already signed in to ChatGPT, sign in with a device code; never copy `auth.json`.
6. **First sync laptop ↔ ishigo:** `hwhl_sync.py status ritchie@10.1.0.231`, then `apply`. A first run without a manifest copies one-sided files and flags differing ones as conflicts. Keep `hwhl_sync.py` Python 3.9-compatible (macOS).
7. **Update the sync skill** (`skills/sync-control-machines/SKILL.md`: description and examples) to peer `ritchie@10.1.0.231`, and delete `~/.local/state/hwhl-sync/ritchie@10.1.0.43.json` on the laptop.
8. **Test on ishigo, as Matty:** `ansible -m ping all`; `./bin/terraform.sh plan` shows no changes; a commit and push to `hwhl` works.
9. **Clean the VM** (only after step 8 passes):
   - inventory: remove `ritchie`'s `workspace_repos`, `homelab_control` and `ssh_authorized_keys`, then run the role;
   - as `ritchie` on the VM, delete the `hwhl` profile, `~/workspace/hwhl` (state, `homelab_config`, `.proxmox-token`), the homelab and Proxmox keys and the `~/.local/bin` wrappers. Then check that no `terraform.tfstate*`, `id_rsa_homelab_*` or `group_vars/all.yml` remains anywhere on the VM;
   - revoke the `ritchie-proxmox-root@assistants` line in `/etc/pve/priv/authorized_keys` and the GitHub deploy key "assistants ritchie (write)";
   - if a new LiteLLM key was made for ishigo, revoke `hermes-family-ritchie-hwhl`.
10. **GwenBot's route:** the untracked docs in ishigo's gwenbot checkout that send homelab work to `hermes -p hwhl` work again. Decide with Ritchie whether to commit them.

**Exit gate:** step 8 passes on ishigo; the search in step 9 finds nothing; the old keys are revoked; Terraform state lives on the laptop and ishigo only, in sync.

**If it goes wrong:** before step 9 the VM copy is untouched, so Matty can keep running there. After step 9, restore from the laptop's synced copy and the Phase 0 vzdump.

## 4. Phase 2: Rewrite the firewall

**Objective:** manageable firewall. **Downtime:** none expected; established Matrix connections survive the reload.

**Entry criteria:** Phase 1 is done (Matty is off the VM). Docker is **not** installed on the VM yet.

**Steps:**

1. **Role changes (in one commit):**
   - add `hermes_family_firewall_inbound`;
   - UFW tasks (`community.general.ufw`), tagged `firewall`: rules first, then `default deny incoming` / `default allow outgoing`, then `state: enabled`;
   - stop and disable the `nftables` service, and reset `/etc/nftables.conf` to an empty ruleset, so a reboot can't bring the old rules back;
   - delete everything listed under "Removed from the role and inventory".
2. **Inventory changes:** remove `lan_allow` and `lan_open`; remove `api_server` from `ritchie`, and `API_SERVER_*` from `hermes-family/ritchie.env` and from `/home/ritchie/.hermes/.env` (the role must remove them, not just stop adding them).
3. `./bin/ansible-playbook.sh site.yml --limit assistants.int.macapinlac.network --tags firewall --check --diff`. Review the diff with Ritchie.
4. Run it for real. Open a second SSH session before closing the first.
5. **Test:**
   - `ufw status numbered` shows exactly 22, 80, 443, 9119 and 9120, all from 10.1.0.0/24;
   - `nft list ruleset` contains only UFW's tables;
   - nothing listens on 8642;
   - as `cheryl`, LAN addresses that were blocked before (for example `10.1.0.1:443`) now connect;
   - Beatrice and Gertie reply to an encrypted DM; Gertie's BlueBubbles and Actual skills work; Matty (on ishigo) can still run `ansible -m ping all`.
6. Remove `/var/lib/hermes-family/firewall-backups/` on the VM once this phase has run for a week.

**Exit gate:** all tests pass, and a second role run reports no changes.

**If it goes wrong:** no SSH → Proxmox console on pve1, `ufw disable`, then fix.

## 5. Phase 3: Docker, Traefik and DNS

**Objective:** assistants by name. **Downtime:** none; the web apps aren't routed yet.

**Entry criteria:** Phase 2 is done.

**Steps:**

1. Add the three `traefik` role variables (defaults unchanged for other hosts) and the dedicated `assistants` play in `site.yml`.
2. Add `traefik_file_routes` for both people, pointing at `http://10.1.0.43:9119` and `:9120` for now.
3. Run the play. Check: `docker inspect traefik` shows `NetworkMode: host` and no `docker.sock` mount; `ufw status` is unchanged.
4. Add the two CNAMEs on dns0 and restart nebula-sync. Check that both names resolve from the laptop.
5. Check that `curl -vI https://ritchie.assistants.macapinlac.network` shows a valid `*.assistants.macapinlac.network` certificate. The page itself may refuse to load until Phase 5 sets `public_url`; that's expected.

**Exit gate:** a valid certificate on both names; Matrix replies still work.

**If it goes wrong:** certificate not issued → check the Traefik log for the DNS challenge, and that the token has DNS edit on the zone. Stop the container until it's fixed; nothing depends on it yet.

## 6. Phase 4: Upgrade Hermes to the current release

**Objective:** assistants by name (the iOS app's connector plugin). **Downtime:** each assistant restarts for a few minutes.

**Entry criteria:** Phase 3 is done. A vzdump of VM 308 taken the same day. `hermes backup` run as each account.

**Steps:**

1. Read the release notes from v1.0.0 to the current release (v1.0.8 on 2026-12-22) for breaking changes to `webapp.*`, `dashboard.*`, Matrix and profiles.
2. Bump `hermes_family_version` and run the role.
3. Check `hermes plugins list` (or equivalent) as each account for `hermes-mobile-app-connector`. Install it through the role if `hermes update` doesn't add it.
4. Encrypted DMs to both assistants get replies.

**Exit gate:** both assistants reply; the connector plugin is present.

**If it goes wrong:** Matrix breaks → don't touch `crypto.db`; roll the version back in the role; if that fails, restore the vzdump.

## 7. Phase 5: Cut over Beatrice (ritchie)

**Objective:** assistants by name. **Downtime:** Beatrice's web app restarts. Matrix is unaffected.

**Entry criteria:** Phase 4 is done.

**Steps:**

1. Set `public_url` to `https://ritchie.assistants.macapinlac.network` and `trusted_proxies` to `10.1.0.43`; run the role.
2. **[Ritchie]** Browser on the LAN: sign in and chat.
3. **[Ritchie]** Hermes Desktop: change the server to the new URL.
4. **[Ritchie]** Official iOS app: "Connect to a Self-Hosted Server" → `https://ritchie.assistants.macapinlac.network`, no port. **Find out whether the app accepts the web app's username/password or requires a Nous account.** Record the answer in the state notes.
5. **[Ritchie]** The same from cellular over Tailscale.
6. **[Ritchie]** Push notifications: in the app, Settings → Notifications → "Set up notifications".

**Exit gate:** browser, Desktop and iOS all work from the LAN and over Tailscale.

**If it goes wrong:** the app insists on Nous Portal OAuth → decide whether to add Nous sign-in (`webapp-auth` docs) before Cheryl's cut-over. The old URL `http://10.1.0.43:9119` still works if `public_url` is set back.

## 8. Phase 6: Cut over Gertie (cheryl)

**Objective:** assistants by name. **Downtime:** Gertie's web app restarts.

**Entry criteria:** Phase 5 passed, including the iOS sign-in answer.

**Steps:** as Phase 5, steps 1–6, with `cheryl.assistants.macapinlac.network` and port 9120. **[Ritchie]** with Cheryl, on her devices.

**Exit gate:** Cheryl uses Gertie from her phone over Tailscale.

## 9. Phase 7: Close the old ports and tidy up

**Objective:** nothing left open. **Downtime:** none.

**Entry criteria:** Phases 5 and 6 are done, and nobody has used the old IP:port URLs for a week.

**Steps:**

1. Set `webapp.host: 127.0.0.1` for both assistants; Traefik routes go to `127.0.0.1:9119` and `:9120`; drop `10.1.0.43` from `trusted_proxies`.
2. Remove 9119 and 9120 from `hermes_family_firewall_inbound`.
3. Check from the laptop: 9119, 9120 and 8642 refuse connections; both names still work.
4. **[Ritchie]** Tailscale policy: remove Cheryl's `10.1.0.43:9120` grant. Her `tcp:443` grant on `10.1.0.0/24` already covers the new name. Run the policy's tests.

**Exit gate:** the "nothing left open" objective is met.

## 10. Phase 8: Documentation

1. Mark `docs/hermes-ios-connection-plan.md` as superseded (it was about the third-party vburojevic app).
2. Update `docs/family-assistants-plan.md`: URLs, firewall model, no API server.
3. Update the Tailscale plan's "Out of scope" note to point here.
4. `docs/family-assistants-plan.md`: Matty is on ishigo again; the VM is not a control machine.
5. Update memory: the assistants-VM firewall model and URLs, and the control machines (laptop and ishigo).

## 11. Progress log

| Date | Phase | Step | Notes |
|---|---|---|---|
| 2026-12-22 | 0 | audit | Firewall audit of the VM: UFW inactive; nftables only; 8642 (API server) live on Beatrice's gateway and open to the LAN; IPv6 link-local gap (Gertie's account reached SSH on all 17 CTs and the Proxmox UIs). Led to the "outbound open" decision |
| 2026-12-22 | 1 | 1 | Laptop ↔ VM synced (pulled `reports/state/break-glass-log.md`); git `ae108f2`, Terraform serial 583 |
| 2026-12-22 | 1 | 2 | Backup in `~/backups/matty-20261222` on the VM and on ishigo (raw profile with secrets, `hermes profile export`, state.db snapshot, SSH keys and wrappers; SHA-256 checked). Both run Hermes v1.0.7 |
| 2026-12-22 | 1 | 3 | ishigo: Homebrew `python@3.14` and `gh`; ansible-core 2.22.1 + pinned collections in `~/.local/share/hwhl-control/venv` with the strict-SSH wrapper; Terraform 1.15.9 darwin_arm64 (SHA256SUMS checked) |
| 2026-12-22 | 1 | 4 | Checkout copied from the VM with its ignored files. Ansible and Terraform keys copied; **the `hwhl` deploy key was reused** (rotate later). New Proxmox key `ritchie-proxmox-root@ishigo`, `from="10.1.0.231"` (backup `/root/authorized_keys.bak-20261222-ishigo` on pve1). `known_hosts` merged from the VM |
| 2026-12-22 | 1 | 5 | Import refused the export (Linux venvs in `environments/`, `lsp/` with escaping symlinks); imported a copy without them and without caches. `terminal.cwd` → `/Users/ritchie/workspace/hwhl`. Only `LITELLM_API_KEY` copied: the VM profile's `.env` also held Beatrice's Nextcloud, Vikunja, BlueBubbles and web app secrets. Import added an `hwhl` alias wrapper. ishigo's default profile is `ishigo` (ishigobot), not Gwen |
| 2026-12-22 | 1 | 6–7 | `terraform init` on ishigo modified the lock file; committed `linux_amd64` + `darwin_arm64` hashes (`3ca2f50`). First laptop ↔ ishigo sync: 317 files, serial 583. Skill repointed to `ritchie@10.1.0.231` |
| 2026-12-22 | 1 | 8 | From ishigo: `ansible all -m ping` OK (16 guests), `ansible proxmox_control_node_by_ip -u root -m ping` OK, `terraform plan` no changes, GitHub fetch OK, Matty answered a test prompt. Steps 9–10 not started at that point |
| 2026-12-22 | 1 | 9 | ishigo got its own deploy key "ishigo ritchie (write)"; the VM's "assistants ritchie (write)" deleted. Inventory: `workspace_repos`, `homelab_control`, `ssh_authorized_keys` removed from `ritchie` (`lan_open` kept until Phase 2); synced to ishigo. VM: `hwhl` profile deleted (gateway reconciled, Beatrice unaffected), checkout, `hwhl-control` venv, wrappers, `~/.ansible`, sync state, keys and their SSH config blocks removed; the laptop key removed from `ritchie`'s `authorized_keys`. VM-wide search found no state, keys, tfvars, token or `all.yml`. `ritchie-proxmox-root@assistants` revoked (backup `/root/authorized_keys.bak-20261222-assistants-revoke` on pve1). The role wasn't run: with these keys removed it has nothing to undo. Kept on the VM: `~/backups/matty-20261222` minus the SSH-keys tarball (profile and session data only) |
| 2026-12-22 | 2 | 0 | Phase 0 skipped except the backup: vzdump of VM 308 to ProxmoxBackups (6.50 GB, "before Phase 2 (UFW)"). Health check, state notes and the Cloudflare token check not done |
| 2026-12-22 | 2 | 1–2 | Role: UFW tasks (`hermes_family_firewall_inbound`, check that UFW holds only listed rules); nftables template, `account-lan-allow` task, its test, both verify scripts and both one-off playbooks deleted; `API_SERVER_*` removed from `.env` when `api_server` is unset. Inventory: `lan_allow`, `lan_open`, `api_server`, `hermes_family_litellm_addr` removed; inbound 22, 9119, 9120. **Order matters:** `nftables.service`'s `ExecStop` is `nft flush ruleset`, so it's stopped before UFW is enabled, not after. A check-mode diff of the new `.env` task printed Beatrice's `.env` (Monica, Home Assistant, Todoist, LiteLLM tokens) to the session; the task now has `diff: false` and `no_log` |
| 2026-12-22 | 2 | 4 | First apply stopped at the new rule check (a regex escaping bug; firewall already switched and correct). Fixed, re-applied: API settings removed, both gateways restarted, Matrix reconnected within ~30 s. Second run: 0 changes |
| 2026-12-22 | 2 | 5 | UFW active: 22, 9119, 9120 from 10.1.0.0/24, deny incoming, allow outgoing; nft tables only `ip filter`/`ip6 filter`; nftables disabled; nothing on 8642 (laptop: closed). As `cheryl`: 10.1.0.1:443, 10.1.0.36:22, 10.1.0.140:8006, 10.1.0.42:443, 10.1.0.234:1234 all connect. Still to check by Ritchie: Gertie's BlueBubbles and Actual skills |
| 2026-12-22 | 3 | 1–3 | Cloudflare: Ritchie chose to reuse the existing API key (Phase 0 step 3 closed). `traefik` role: `traefik_network_mode` (`host`) and `traefik_docker_provider` (`false`: no socket, no labels; the dashboard router and wildcard request go to `config.d/traefik-self.yml`). Routes are the role's existing per-host files, `homelab_config/hosts/assistants/traefik/assistants.yml`, not a new variable. Dedicated `hermes_family` play runs only `traefik`. Check run on `ritchie.int` showed no template changes. Applied: Docker CE installed, Traefik `NetworkMode=host`, mounts only config, `acme.json`, localtime. 80/443 needed a `--tags firewall` run (the inbound list belongs to `hermes-family`) |
| 2026-12-22 | 3 | 4–5 | CNAMEs `ritchie.assistants` and `cheryl.assistants` → `assistants.int` on dns0 (backup `/root/pihole.toml.bak-20261222-assistants`), nebula-sync restarted; dns0–2 all resolve. Certificate: Let's Encrypt `*.assistants.macapinlac.network`, until 2027-03-22. Both names reach the web apps (302 to `/login`); port 80 redirects to 443. UFW still active, gateways untouched, no errors |
| 2026-12-22 | 4 | 1–4 | Before: Beatrice v1.0.7, Gertie v1.0.4, ishigo v1.0.7; `hermes-mobile-app-connector` 2.0.4 already enabled for both assistants (Beatrice also has the third-party app's `hermes-app-push` and `hermes-app-widgets`). `hermes update` can't pick a version (it takes the channel's newest), so Ritchie chose v1.0.8 for everyone; its notes defer detail to v1.1.0. Updated with `hermes update --yes --backup`, Gertie first: pre-update zips in each `~/.hermes/backups/` (`pre-update-2026-12-22-*`). All three on v1.0.8 (`a6a70598`); both assistants' Matrix E2EE re-enabled with cross-signing verified; Matty answered on ishigo. Role pin now v1.0.8 (`a6a705983d77…`). Gertie rejects a standing room invite from `@ritchie` at every start (since 12-11): expected, only `@cheryl` is allowed |
| 2026-12-22 | 5 | 1 | Role: `webapp.public_url` and new `webapp.trusted_proxies` (→ `dashboard.trusted_proxies`) per assistant; Beatrice set to `https://ritchie.assistants.macapinlac.network`, proxy `10.1.0.43`. Check mode can't preview `hermes config` changes (the reader is a `shell` task, skipped in check mode, and `display_skipped_hosts` hides it). Applied: both gateways restarted, Matrix reconnected. `/login` 200 and `/api/status` through the name; `/api/sessions` 401 (sign-in), not the Host-header 400; `http://10.1.0.43:9119` still works. Steps 2–6 are Ritchie's |
| 2026-12-22 | 5 | 2–6 | Ritchie: "it looks good" |
| 2026-12-22 | 6 | 1 | Gertie: `public_url` `https://cheryl.assistants.macapinlac.network`, proxy `10.1.0.43`. Gertie restarted 16:23:42, Matrix E2EE back. `/login` 200, `/api/status` OK, `/api/sessions` 401 through the name; `http://10.1.0.43:9120` still works. The handler's restart of Beatrice failed: v1.0.8's `hermes gateway restart` refuses to interrupt a busy agent without `-y` (she was mid-task); she needed no restart. Steps 2–6 are Ritchie's, with Cheryl |
| 2026-12-22 | 6 | 2–6 | Ritchie: Cheryl reaches Gertie over Tailscale. Exit gate met |
| 2026-12-22 | 7 | 1–3 | Ritchie waived the week: every device already uses the names. Role: `webapp.host` per assistant (default the LAN address). Both web apps bound to `127.0.0.1`, `trusted_proxies` `127.0.0.1`, Traefik routes to `127.0.0.1:9119`/`:9120`. 9119/9120 dropped from the inbound list and deleted from UFW by hand (the role never deletes; its assert passed after). UFW now 22, 80, 443 from 10.1.0.0/24. From the laptop 9119, 9120 and 8642 refuse; both names 200; both gateways back on Matrix. Step 4 (Tailscale policy) is Ritchie's |
| 2026-12-22 | — | Handler | `restart hermes gateways` now restarts only the assistants whose tasks changed (`_hermes_restart`, queued at the end of `assistant.yml` from `_hr_1`…`_hr_8`) and retries 10 × 30 s instead of interrupting a busy agent (no `-y`). Logic tested in a throwaway playbook; a VM run changed nothing and restarted nobody |
| 2026-12-22 | 8 | 1–5 | Superseded note on `hermes-ios-connection-plan.md`; `family-assistants-plan.md` (firewall row, Gertie URL, web app URLs, iOS app, hwhl retired); Tailscale plan (Cheryl's 9120 grant removed from the policy text, tests now accept `10.1.0.43:443` and deny `:9120`, out-of-scope note points here); memory updated |

### 10.1 Open questions

- Does the official iOS app accept username/password sign-in, or does it need a Nous account? (Phase 5)
- Is ishigo set up by hand (a written procedure, as Matt was before 2026-12-06) or brought under Ansible? It's macOS and not in the inventory. (Phase 1)
- How does Ritchie talk to Matty on ishigo: Hermes Desktop on the mini, GwenBot's `hermes -p hwhl` route, or both? (Phase 1)
