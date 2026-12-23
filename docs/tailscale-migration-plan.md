# Tailscale Migration Plan: decommission wg-easy (December 2026)

| | |
|---|---|
| **Status** | Proposed 2026-12-20. Nothing changed yet |
| **Goal** | Remote access to the homelab moves from wg-easy (WireGuard on edge, `51820/udp` open on the router) to Tailscale. No inbound VPN port is left open; wg-easy stays on edge only as Ritchie's break-glass, reachable after re-enabling the router forward remotely (decided 2026-12-20) |
| **Users** | Ritchie (admin), Cheryl, Chyler, Mack. All sign in with Google |
| **Starting state** | `reports/state/2026-12-20-wg-easy-tailscale.md` ("state notes" below) |
| **Related** | [ansible-role-patterns.md](ansible-role-patterns.md), [documenting-cluster-state.md](../sop/documenting-cluster-state.md), [proxmox-cluster-health-check.md](../sop/proxmox-cluster-health-check.md) |

Objectives:

| Objective | Done when | Phases |
|---|---|---|
| Family reach services by name over Tailscale | From cellular, each family member's devices load `https://<service>.<host>.macapinlac.network` (for example `tubearchivist.ritchie.macapinlac.network`), and Cheryl reaches Gertie | 1–6 |
| Family reach only what they should | The tailnet policy's tests pass, and a family device can't reach Proxmox (`:8006`), SSH or another person's assistant | 1, 6 |
| No open VPN port; WireGuard is break-glass only | The `51820/udp` forward is off, an external handshake fails, only Ritchie's break-glass peer remains, and a remote open-use-close test of break-glass has passed | 8, 9 |

## Design (decided 2026-12-20)

```
phone (cellular) ──Tailscale──► edge (10.1.0.10, subnet router, SNAT) ──► 10.1.0.0/24
   │                                                                     ├─ Traefik on each host :443
   └─ DNS for *.macapinlac.network ─(split DNS)─► Pi-holes 10.1.0.2/.3/.4 ┘
```

- **Subnet router on edge**, in Docker like the other edge services, advertising `10.1.0.0/24`. Kernel networking (`/dev/net/tun`), not userspace.
- **No exit node.** Only homelab traffic and `macapinlac.network` lookups use the tunnel. Everything else goes out directly from wherever the device is. There's no Pi-hole ad-blocking away from home (Ritchie's choice).
- **Split DNS:** `macapinlac.network` → the three Pi-holes. MagicDNS stays on.
- **SNAT stays on** (Tailscale's default). Remote clients arrive as 10.1.0.10, so the Traefik `default-whitelist`, the hermes-family firewall and Pi-hole work unchanged (state notes §3). The cost is that LAN services can't tell tailnet users apart, so per-person limits live only in the tailnet policy.
- **Access:**
  - Ritchie gets all of `10.1.0.0/24`.
  - Family get `tcp:80,443` on `10.1.0.0/24` plus DNS on the Pi-holes.
  - Cheryl also got `10.1.0.43:9120` (Gertie's web app, plain HTTP) until 2026-12-22. The assistants are now behind Traefik on 443 (`<person>.assistants.macapinlac.network`), which the family grant covers; their own logins keep people apart.
- **No inbound port.** Tailscale uses NAT traversal and falls back to its DERP relays. Forwarding `41641/udp` is not planned. Revisit only if Phase 5 shows relayed connections and streaming suffers.
- **Done elsewhere (2026-12-22):** routing the Hermes web apps through Traefik, in `docs/assistants-vm-traefik-plan.md`. A second subnet router for failover is optional (Phase 10).

## 1. How to run this process

Each phase has the same parts:

- **Objective:** which objective it moves forward.
- **Downtime:** what goes down, so the right people can be warned.
- **Entry criteria:** don't start until all of them are true.
- **Steps:** in order. **[Ritchie]** marks steps that need Ritchie: the Tailscale admin console, the router, a phone, or talking to family. Everything else can be run from a control machine.
- **Exit gate:** what must be true before the next phase.
- **If it goes wrong:** what to do instead of carrying on.

Record each step in the progress log (§12) with the date and anything unexpected. Facts collected along the way go in the state notes (add a dated line; don't overwrite), not in this document.

### 1.1 Rules for every phase

1. **wg-easy is left alone until Phase 8.** It's the fallback for every earlier phase. Don't touch it, the router forward or Ritchie's WireGuard profile before then. After Phase 8 it stays on edge as break-glass, with the forward off.
2. **Quiet windows.** Phases 3 and 8 cause outages or change remote access, so avoid 00:30–02:30 (nightly vzdump, Downbeat restic). Do them when Ritchie is at home on the LAN, never remotely over WireGuard.
3. **Warn people first.** Phase 3 reboots edge, so every public `*.macapinlac.network` site goes down for about a minute.
4. **One Terraform machine at a time.** Run the `sync-control-machines` skill before and after Phase 3.
5. **Secrets stay in `homelab_config/`.** That covers the Tailscale auth key and anything copied from the admin console. Never paste them into docs, commits or chat.
6. **Stop at the first surprise.** If a result doesn't match this document, stop, log it, and decide before going on.

## 2. Phase 0: Prepare

**Objective:** all.

**Downtime:** none.

**Entry criteria:** this plan is approved.

**Steps:**

1. **Commit or stash unrelated work.** As of 2026-12-20, `ansible/site.yml` and `ansible/maintenance.yml` have uncommitted Actual Budget changes, and `ansible/roles/actualbudget/` is untracked. Commit those separately so this migration's commits contain only this migration.
2. **Health check and snapshot.** Run the [health check SOP](../sop/proxmox-cluster-health-check.md). Keep the report as the "before".
3. **Confirm the router facts.** **[Ritchie]**
   - Log in to the router (10.1.0.1).
   - Record in the state notes: its model, every port forward that points at 10.1.0.10, and whether `51821/tcp` is also forwarded.
   - Confirm you can edit forwards. Don't change anything yet.
   - **Find out how Beatrice/Matty can toggle a forward from the LAN** (web admin, API or CLI), and whether the router supports a limited account. The break-glass SOP (Phase 9, step 5) depends on this.
4. **Check whether a Pi-hole CNAME for wg-easy exists:**
   ```bash
   resolvectl query --cache=no wg-easy.edge.macapinlac.network
   ```
   Record the result in the state notes. It stays, since wg-easy stays as break-glass.
5. **Collect the Google addresses** Cheryl, Chyler and Mack sign in with. **[Ritchie]** Record them in `homelab_config/` (for example a comment in the tailscale env file once it exists), not here.

**Exit gate:**
- The health check report is saved.
- The router forwards are recorded.
- The three Google addresses are known.
- The working tree contains no unrelated changes.

**If it goes wrong:** the health check shows new problems → fix or log them before starting. They'd muddy every later check.

## 3. Phase 1: Set up the tailnet

**Objective:** family reach services; family reach only what they should.

**Downtime:** none. Nothing on the LAN changes.

**Entry criteria:** Phase 0's exit gate is passed.

**Steps (all [Ritchie], in the Tailscale admin console):**

1. **Create the tailnet** by signing in as `ritchie@macapinlac.com`, the primary owner. All four users are `@macapinlac.com` (decided 2026-12-21).
   - A Workspace sign-in creates a **domain tailnet** for `macapinlac.com`, which works differently from a Gmail one. **Any** `@macapinlac.com` Google account that signs in to Tailscale joins it, with no invite. That includes service accounts like `homelab@` and `family@`.
   - Check that the plan offered is the free **Personal** plan before going on.
   - Record which account owns the tailnet, the plan offered, and the tailnet name in the state notes.
2. **Require approval for new users** (Settings → User management → "Manually approve new users": **on**). Approve only Ritchie, Cheryl, Chyler and Mackenzee. The policy below also grants nothing to anyone outside `autogroup:admin` and `group:family`. Even so, an approved stranger could still see the tailnet's device list, which is why approval is the first line.
3. **DNS** (Admin console → DNS):
   - MagicDNS: **on**.
   - Add nameserver → Custom → `10.1.0.2`, restricted to domain `macapinlac.network` (split DNS). Repeat for `10.1.0.3` and `10.1.0.4`.
   - **Don't** turn on "Override local DNS", and don't add a global nameserver.
4. **Access policy** (Admin console → Access controls). Replace the default with the policy below. Fill in the real addresses, and keep a copy at `homelab_config/ansible/files/config/tailscale/policy.hujson` (gitignored, synced by `sync-control-machines`), because the tailnet policy isn't otherwise backed up anywhere.
   ```jsonc
   {
     "groups": {
       "group:family": ["cheryl@macapinlac.com", "chyler@macapinlac.com", "mackenzee@macapinlac.com"]
     },
     "hosts": {
       "homelan":    "10.1.0.0/24",
       "pihole0":    "10.1.0.2",
       "pihole1":    "10.1.0.3",
       "pihole2":    "10.1.0.4",
       "assistants": "10.1.0.43"
     },
     "tagOwners": {
       "tag:subnet-router": ["autogroup:admin"]
     },
     "autoApprovers": {
       "routes": { "10.1.0.0/24": ["tag:subnet-router"] }
     },
     "grants": [
       // Ritchie: the whole LAN and every tailnet device
       { "src": ["autogroup:admin"], "dst": ["homelan", "*"], "ip": ["*"] },
       // Family: Traefik-served services
       { "src": ["group:family"], "dst": ["homelan"], "ip": ["tcp:80", "tcp:443"] },
       // Family: DNS on the Pi-holes (needed for split DNS)
       { "src": ["group:family"], "dst": ["pihole0", "pihole1", "pihole2"], "ip": ["tcp:53", "udp:53"] }
       // The assistants' web apps are on 443 through Traefik since 2026-12-22 (no per-person grant)
     ],
     "tests": [
       {
         "src": "cheryl@macapinlac.com",
         "accept": ["10.1.0.36:443", "10.1.0.42:443", "10.1.0.43:443", "10.1.0.2:53"],
         "deny":   ["10.1.0.43:9120", "10.1.0.43:9119", "10.1.0.140:8006", "10.1.0.36:22"]
       },
       {
         "src": "mackenzee@macapinlac.com",
         "accept": ["10.1.0.36:443"],
         "deny":   ["10.1.0.43:9120", "10.1.0.140:8006"]
       }
     ]
   }
   ```
   The console refuses to save the policy if a test fails. That's the first check that the rules do what's intended.
5. **Auth key for edge** (Settings → Keys → Generate auth key):
   - Reusable: **no**. Ephemeral: **no**. Pre-approved: **yes**. Tags: `tag:subnet-router`. Expiry: 1 day. It's only needed for the first login.
   - Put it in the env file created in Phase 2, step 3. Tagged devices don't expire, so edge stays logged in.
6. **No invites needed.** With a domain tailnet, family join by signing in with their `@macapinlac.com` account, and new-user approval (step 2) holds them until Ritchie approves. Tell them nothing until Phase 6.

**Exit gate:**
- The policy is saved and its tests pass.
- Split DNS shows three `macapinlac.network` nameservers.
- An unused, tagged auth key exists.

**If it goes wrong:** policy tests fail → fix the policy. Nothing on the LAN depends on the tailnet yet.

## 4. Phase 2: Write the `tailscale` role (repo only)

**Objective:** family reach services.

**Downtime:** none. Nothing is deployed.

**Entry criteria:** Phase 1's exit gate is passed. That isn't strictly needed for writing code, but the auth key must exist before the setup task's file is filled in.

**Steps:**

1. **Create `ansible/roles/tailscale/`**, following [ansible-role-patterns.md](ansible-role-patterns.md) and the wg-easy role's layout:

   | File | Content |
   |---|---|
   | `defaults/main.yml` | `tailscale_image: tailscale/tailscale:stable`, `tailscale_hostname: edge`, `tailscale_routes: 10.1.0.0/24`, `tailscale_tags: tag:subnet-router`, `tailscale_state_dir: /data/containers/tailscale`, `tailscale_service_dir: /data/services/tailscale` |
   | `tasks/setup.yml` | Like wg-easy's: create `homelab_config/ansible/files/config/tailscale/environment` locally from a template if it's missing, then print instructions. The file holds only `TS_AUTHKEY=` |
   | `tasks/main.yml` | Fail early if the env file is missing, **or if `/dev/net/tun` is missing on the host** (`stat`, with a message pointing at Phase 3). Create the service and state dirs (state `0700`). Copy the env file to `.env` (`0600`). Template the compose file. Bring the service up. Then wait until `docker exec tailscale tailscale status --json` reports `BackendState == "Running"` |
   | `tasks/update.yml` | Like wg-easy's: pull and recreate, wait for running, prune dangling images |
   | `handlers/main.yml` | `restart tailscale`: compose `state: restarted`. Env changes need a recreate (see the transmission memory), so `main.yml` should notify a recreate when `.env` changes |
   | `templates/docker-compose.j2` | Below |
   | `templates/environment.j2` | `TS_AUTHKEY={{ tailscale_authkey \| default('') }}` plus a comment that it's single-use and can be blanked after the first login |

   `templates/docker-compose.j2`:
   ```yaml
   services:
     tailscale:
       image: {{ tailscale_image }}
       container_name: tailscale
       hostname: {{ tailscale_hostname }}
       network_mode: host
       env_file:
         - .env
       environment:
         TS_HOSTNAME: "{{ tailscale_hostname }}"
         TS_STATE_DIR: /var/lib/tailscale
         TS_USERSPACE: "false"
         TS_AUTH_ONCE: "true"
         TS_ACCEPT_DNS: "false"
         TS_ROUTES: "{{ tailscale_routes }}"
         TS_EXTRA_ARGS: "--advertise-tags={{ tailscale_tags }}"
       volumes:
         - {{ tailscale_state_dir }}:/var/lib/tailscale
       devices:
         - /dev/net/tun:/dev/net/tun
       cap_add:
         - NET_ADMIN
         - NET_RAW
       restart: unless-stopped
   ```
   Why some of these are set:
   - `TS_ACCEPT_DNS: "false"` keeps Tailscale from rewriting edge's own `/etc/resolv.conf`. With `network_mode: host`, the container shares edge's network stack.
   - `TS_AUTH_ONCE: "true"` means a restart never tries the spent auth key again.
   - There are no Traefik labels and no published ports, because nothing on the LAN connects to it.
2. **Wire it in:**
   - `ansible/site.yml`: add `- role: tailscale` (tags `tailscale`, `edge`) to the edge play. Put it **before** wg-easy, so both run during the overlap.
   - `ansible/maintenance.yml`: add `Update Tailscale` using the `include_tasks: file: … apply: tags: [tailscale, edge]` form. The bare form skips the tasks on tagged runs (see TODO.md and the AzuraCast entry).
   - `ansible/site-setup.yml`: add a `Setup Tailscale` play for `edge`, the same shape as `Setup WireGuard Easy`.
3. **Create the env file:**
   ```bash
   ./bin/ansible-playbook.sh site-setup.yml --tags tailscale   # or the play directly
   ```
   Then put the Phase 1 auth key into `homelab_config/ansible/files/config/tailscale/environment`.
4. **Check:**
   ```bash
   ./bin/ansible-playbook.sh site.yml --syntax-check
   ./bin/ansible-playbook.sh maintenance.yml --syntax-check
   ```
5. **Commit** the role and the playbook changes (not `homelab_config/`, which is gitignored). Then run `sync-control-machines` so the assistants VM has the env file.

**Exit gate:** both syntax checks pass, and the commit is made.

**If it goes wrong:** this phase touches nothing live. Fix and retry.

## 5. Phase 3: Give edge a tun device (Terraform; reboots edge)

**Objective:** family reach services.

**Downtime:** **edge reboots, about 1 minute.** During it:
- every public `*.macapinlac.network` site (Cloudflare → edge Traefik) is down;
- Authelia is down;
- wg-easy is down, so remote WireGuard users drop.

LAN services on other hosts aren't affected.

**Entry criteria:**
- Phase 2's exit gate is passed.
- Ritchie is at home on the LAN (not over WireGuard).
- The household has been warned.
- It's outside 00:30–02:30.
- `sync-control-machines` has been run, and this machine is the only Terraform machine in use.

**Steps:**

1. **Edit `homelab_config/terraform.tfvars`:** in the `"edge"` block add
   ```hcl
   tun_device     = true  # Tailscale subnet router (kernel mode)
   ```
   Also update the block's comment from "WireGuard" to "Tailscale".
2. **Plan, targeted at edge:**
   ```bash
   ssh-add ~/.ssh/id_rsa
   ./bin/terraform.sh plan -target='module.services_containers["edge"]'
   ```
   **Expect exactly one change:** `module.services_containers["edge"].terraform_data.enable_tun_device[0] will be created`.
   - If the plan also shows `proxmox_virtual_environment_container.container will be updated` (drift), it will still be a single reboot of edge, but read what's drifting and decide before applying.
   - If it shows **any other container**, stop. A targeted apply must not touch them (see the terraform-lxc-resize-reboots memory).
3. **Apply the same target:**
   ```bash
   ./bin/terraform.sh apply -target='module.services_containers["edge"]'
   ```
   The provisioner appends `lxc.cdev.allow: c 10:200 rwm` and `lxc.mount.entry: /dev/net dev/net none bind,create=dir` to `/etc/pve/lxc/210.conf` on pve1, then runs `pct reboot 210`.
4. **Check edge after the reboot:**
   ```bash
   cd ansible && ansible edge -b -m shell -a 'true; ls -l /dev/net/tun; docker ps --format "table {% raw %}{{.Names}}\t{{.Status}}{% endraw %}"'
   ```
   - `/dev/net/tun` must exist.
   - traefik, authelia, cloudflare-ddns and wg-easy must all be `Up`.
5. **Check ingress:** one public site loads (for example `vault.macapinlac.network`). Ritchie's WireGuard reconnects from the phone on cellular. **[Ritchie]**
6. **Full `terraform plan`** (untargeted), to confirm the state is clean. Expect no changes for edge. Any other drift was there before; log it and don't apply it here.
7. Run `sync-control-machines` (Terraform state changed).

**Exit gate:**
- `/dev/net/tun` exists on edge.
- All edge containers are up.
- Public sites load.
- WireGuard still works.

**If it goes wrong:**
- edge doesn't come back: `pct status 210` / `pct start 210` on pve1, then read `journalctl` on pve1 for the start error. If the two lines broke the start, remove them from `/etc/pve/lxc/210.conf`, start edge, set `tun_device = false`, and log it.
- Containers are up but public sites fail: check Traefik's log on edge. The reboot alone shouldn't change routing.

## 6. Phase 4: Deploy Tailscale on edge (alongside wg-easy)

**Objective:** family reach services.

**Downtime:** none. Tailscale adds a `tailscale0` interface and firewall chains on edge, and nothing on the LAN depends on them yet.

**Entry criteria:** Phase 3's exit gate is passed.

**Steps:**

1. **Dry run, then deploy:**
   ```bash
   ./bin/ansible-playbook.sh site.yml --limit edge --tags tailscale --check
   ./bin/ansible-playbook.sh site.yml --limit edge --tags tailscale
   ```
2. **Check the node:**
   ```bash
   cd ansible
   ansible edge -b -m shell -a 'true; docker exec tailscale tailscale status; docker exec tailscale tailscale debug prefs | grep -E "AdvertiseRoutes|AdvertiseTags|CorpDNS"'
   ```
   Expect:
   - Logged in as `tag:subnet-router`.
   - `AdvertiseRoutes: ["10.1.0.0/24"]`.
   - `CorpDNS: false` (`TS_ACCEPT_DNS=false`).
3. **[Ritchie] Admin console → Machines → edge:**
   - The subnet route `10.1.0.0/24` is **approved**. It should be automatic through `autoApprovers`; if it isn't, approve it by hand and fix the policy.
   - Key expiry shows "disabled". Tagged nodes don't expire.
4. **Check forwarding and the firewall on edge.** Docker set `FORWARD` to `DROP` (state notes §2), and Tailscale must insert its own chains ahead of that:
   ```bash
   ansible edge -b -m shell -a 'true; sysctl net.ipv4.ip_forward; iptables -S FORWARD; iptables -S ts-forward; iptables -t nat -S ts-postrouting'
   ```
   Expect:
   - `ip_forward = 1`.
   - `-j ts-forward` in `FORWARD`.
   - A `ts-forward` rule accepting traffic in from `tailscale0`.
   - A MASQUERADE rule in `ts-postrouting` (that's the SNAT).

   On edge, Tailscale must run in nftables mode (`TS_DEBUG_FIREWALL_MODE=nftables`, set in the role since 2026-12-21). Left to detect, it wrote legacy iptables rules, which Docker's nft `FORWARD` drop policy overrides. Check with `nft list chain ip filter FORWARD`: `jump ts-forward` must be the first rule. `iptables -S ts-forward` can't display nft-native chains, so use `nft`.
5. **Make the forwarding sysctl explicit.** Docker turns `ip_forward` on today, but don't rely on Docker for it. Add a task to the role that writes `/etc/sysctl.d/99-tailscale.conf` with `net.ipv4.ip_forward = 1`. Re-run the role, and check the sysctl applies inside the unprivileged CT. If it can't be set in there, log it and rely on Docker's.
6. **Check the state is backed up.** borgbackup on edge should cover `/data/containers`. Confirm `/data/containers/tailscale` is in the next archive.
   - The state holds the node key, so treat the archive as sensitive (it already holds wg-easy's private keys).
   - Restoring it brings back the same node identity. Without it, edge just needs a new auth key.
7. **Optional:** blank `TS_AUTHKEY` in the env file now that edge has logged in. It's single-use and spent, and `TS_AUTH_ONCE` means it's never re-read. Then `sync-control-machines`.

**Exit gate:**
- edge appears in the tailnet as `tag:subnet-router` with `10.1.0.0/24` approved.
- The forwarding chains are present.
- wg-easy is still up.

**If it goes wrong:**
- The container restarts in a loop: `docker logs tailscale`. The usual causes are a missing tun device (go back to Phase 3) or a bad or used auth key (generate a new one, put it in the env file, recreate the container).
- edge's own DNS breaks (`getent hosts dns0.int.macapinlac.network` fails on edge): `TS_ACCEPT_DNS` isn't being honoured. Stop the container (`docker compose -f /data/services/tailscale/compose.yml down`) and fix the role before going on.
- Anything on edge misbehaves: `docker compose … down` stops Tailscale completely and removes its chains. wg-easy is unaffected.

## 7. Phase 5: Pilot on Ritchie's devices

**Objective:** family reach services.

**Downtime:** none.

**Entry criteria:** Phase 4's exit gate is passed.

**Steps ([Ritchie]):**

1. **Phone:** install Tailscale, sign in with the tailnet owner account, and keep WireGuard installed but **off**.
2. **On cellular (Wi-Fi off), check:**

   | # | Test | Expect |
   |---|---|---|
   | P1 | `https://tubearchivist.ritchie.macapinlac.network` | Loads, with the same certificate as at home |
   | P2 | One service on each other Traefik host (`family`, `media`, `vcr`, `drive`, `edge`) | Loads |
   | P3 | `https://vault.macapinlac.network` (public, via Cloudflare) | Loads. It doesn't use the tunnel |
   | P4 | A non-homelab site, plus an IP-check site | Loads; shows the **cellular** IP, not home's (no exit node) |
   | P5 | `http://10.1.0.43:9119` (Beatrice) | Sign-in page loads (admin grant). Use the IP: the Hermes web app only accepts the host in its `public_url` (`http://10.1.0.43:<port>`), so the `assistants.int` name gets `400 Invalid Host header`, on the LAN too |
   | P6 | Jellyfin or Plex: play something for 5+ minutes | Smooth |
   | P7 | Tailscale app → edge → connection | **Direct**, not "relay". Or from a laptop: `tailscale ping edge` says `via <ip>:<port>`, not `via DERP` |

3. **Laptop (onoda, Arch):** install and sign in. Then check routing **at home**:
   ```bash
   sudo tailscale up                # first without --accept-routes
   ip route get 10.1.0.10           # must still be "dev wlp61s0"
   ```
   - Ansible and Terraform must keep using the direct LAN path at home. Otherwise every run depends on edge, and Phase 3-style edge reboots would cut a run off mid-way.
   - Away from home, use `sudo tailscale set --accept-routes=true`, and turn it off again (`=false`) once back on the home Wi-Fi.
   - Record what the route check showed in the state notes.
4. **The assistants VM gets no Tailscale.** It's always on the LAN.
5. Record P1–P7 in the progress log. If P7 shows a relay, record the NAT type and whether P6 was smooth. That decides whether `41641/udp` is worth forwarding. **Default: no.**

**Exit gate:**
- P1–P6 pass from cellular.
- The laptop keeps direct LAN routing at home.
- Ritchie has used Tailscale instead of WireGuard for at least 2 days without needing WireGuard.

**If it goes wrong:**
- Names don't resolve (P1 fails with "server not found"): split DNS isn't reaching the Pi-holes.
  - Check the app's DNS settings show `macapinlac.network` → 10.1.0.x.
  - Check from a laptop: `dig @10.1.0.2 tubearchivist.ritchie.macapinlac.network` (over Tailscale). That needs the DNS grant, and Ritchie's admin grant covers it.
- Names resolve but pages time out: forwarding on edge. Go back to Phase 4, step 4.
- A Traefik page returns **403**: the request didn't arrive from 10.1.0.10, so SNAT is off. Check `ts-postrouting`, and that `TS_EXTRA_ARGS` doesn't contain `--snat-subnet-routes=false`.
- Anything else: turn Tailscale off and WireGuard on. Nothing has been removed.

## 8. Phase 6: Onboard the family

**Objective:** family reach services; family reach only what they should.

**Downtime:** none.

**Entry criteria:** Phase 5's exit gate is passed.

**Steps, once per person ([Ritchie] with them, ideally in person; Cheryl first, since she's the one with a WireGuard peer and an assistant):**

1. Tell them to sign in to Tailscale with their `@macapinlac.com` Google account. There's no invite (Phase 1, step 6).
2. On each of their devices:
   - Install Tailscale.
   - Sign in with **their `@macapinlac.com` Google account**, not a personal Gmail.
   - **[Ritchie]** Approve them in the admin console (Users → pending), then they're connected.
3. Admin console:
   - The device shows under their user.
   - They're in `group:family`. That comes from the policy, since the group lists their email.
4. **Android only:** Settings → Network → Private DNS must be **Off** or **Automatic**, not a named provider like `dns.google`. A named provider bypasses split DNS.
4a. **Per-app cellular data:** on iPhone, Settings → Cellular, and on Android, the app's mobile-data setting. Check that it's **on** for every app they'll use away from home (Jellyfin, Immich, Audiobookshelf…) **and for Tailscale**. If it's off, the app says "server offline" or "could not connect" on cellular while Safari works, which looks like a Tailscale fault but isn't (found 2026-12-21).
5. **On cellular, check:**

   | # | Test | Expect |
   |---|---|---|
   | F1 | `https://tubearchivist.ritchie.macapinlac.network` | Loads |
   | F2 | Their everyday services (Immich, Jellyfin, Audiobookshelf…) in the apps they use | Work. Apps with a saved server URL must use the `https://…macapinlac.network` name, not a bare IP and port, because family only get 80/443 |
   | F3 | **Cheryl only:** `http://10.1.0.43:9120`; then the Hermes app or Conduit set to the same URL | Gertie's login page; the app connects. Use the IP, not the `assistants.int` name (see P5) |
   | F4 | `https://10.1.0.140:8006` (Proxmox) | **Fails**, by design |
   | F5 | **Cheryl:** `http://10.1.0.43:9119`. **Chyler/Mack:** `http://10.1.0.43:9120` | **Fails** (times out), by design |
   | F6 | A non-homelab site | Loads normally; their IP isn't home's |

6. Tell them:
   - Leave Tailscale **on**. It only carries homelab traffic.
   - If a homelab service doesn't load away from home, check Tailscale is on before anything else.
   - If they see problems at home, turning Tailscale off at home is harmless.
7. Record F1–F6 per person in the progress log.

**Exit gate:**
- Cheryl, Chyler and Mack each pass F1–F6 on every device they'll use away from home.
- The F4/F5 failures are recorded, as proof the policy works.

**If it goes wrong:**
- A test that should pass fails for family but works for Ritchie: it's the policy. Compare against the Phase 1 grants, and add a `tests` entry reproducing it before changing a grant.
- An app needs a port other than 80/443 (for example a media app pointed at `:8096`): decide per case. Either point the app at its Traefik name, or add a narrow grant to `<ip>:<port>` for `group:family`. Log the decision.

## 9. Phase 7: Soak

**Objective:** no open VPN port (proves nobody still needs WireGuard day to day).

**Downtime:** none.

**Entry criteria:** Phase 6's exit gate is passed.

**Steps:**

1. Leave both running for **7 days**. Nobody should use WireGuard.
2. Each day or two, check the WireGuard peers:
   ```bash
   cd ansible && ansible edge -b -m shell -a 'true; docker exec wg-easy wg show wg0 latest-handshakes'
   ```
   - A handshake newer than Phase 5 means something still uses WireGuard. Find out what, likely a phone with "on demand" set, and move it to Tailscale.
3. Watch edge's load during streaming. It has **1 core**. If `tailscaled` CPU is regularly near 100% while someone streams, record it and decide whether to give edge a second core. That's a Terraform change that reboots edge, so treat it like Phase 3.
4. Collect any complaints from the family.
5. **[Ritchie] Write `sop/break-glass-wireguard.md`** with Beatrice and Matty (Phase 9, step 5 lists what it must cover). Store the router credential in Beatrice's Vaultwarden. Have Beatrice close and reopen the forward once from the LAN, as a dry run, while the port is still in use.

**Exit gate:**
- 7 days with no WireGuard handshakes after Phase 5.
- The break-glass SOP is written, and Beatrice's dry run worked.
- No open family issues.
- edge CPU is acceptable.

**If it goes wrong:** a family member can't work with Tailscale → keep wg-easy running and fix their case first. The cutover waits.

## 10. Phase 8: Cut over (close the port; wg-easy becomes break-glass)

**Objective:** no open VPN port; WireGuard kept as break-glass.

**Downtime:** WireGuard stops working from outside. Nothing else is affected.

**Entry criteria:**
- Phase 7's exit gate is passed.
- Ritchie is at home on the LAN.
- It's outside 00:30–02:30.
- **The break-glass SOP exists** (`sop/break-glass-wireguard.md`, step 5 of Phase 9 says what it must cover), and Beatrice or Matty has switched the router forward off and on again by following it, at Ritchie's request over Matrix. That is how the forward is switched on from outside the home (decided 2026-12-20). If they can't, break-glass can't work. Stop and decide instead: accept no backup, or choose another option (for example Cloudflare Tunnel + Access).

**Steps:**

1. **[Ritchie] Router: switch off the `51820/udp` forward to 10.1.0.10.**
   - Prefer **disabling** the rule over deleting it, if the router allows that, so break-glass is one toggle.
   - Delete `51821/tcp` if Phase 0 found it forwarded; the web UI never needs to be reachable from outside.
   - Re-read the forward list and record it in the state notes.
2. **Check from outside. [Ritchie]** On cellular, turn WireGuard on on the phone. It must **fail** to handshake. Turn it off.
3. **Leave wg-easy running on edge.** With the forward off, it isn't reachable from the internet, and keeping it up means break-glass needs only the router toggle.
4. **Check nothing else broke:**
   - Public sites load.
   - Tailscale tests P1 (Ritchie) and F1 (one family member) still pass.

**Exit gate:**
- The router forward is off, and an external WireGuard handshake fails.
- wg-easy is running.
- Tailscale and public sites work.

**If it goes wrong (rollback):** switch the router forward back on. Nothing on edge changed.

## 11. Phase 9: Reduce wg-easy to break-glass

**Objective:** WireGuard kept as break-glass; nothing extra left behind.

**Downtime:** none.

**Entry criteria:** Phase 8's exit gate is passed.

**Steps:**

1. **Peers: keep only Ritchie's.**
   - In the wg-easy web UI (`wg-easy.edge.macapinlac.network`, LAN only), delete Cheryl's peer (10.8.0.3; never used).
   - Rename Ritchie's peer to `Ritchie-breakglass`.
   - Add a laptop peer only if you want break-glass from onoda too. Keep the config on the laptop, not in the repo.
2. **Ritchie's phone:**
   - Keep the WireGuard profile, but turn **off** "On Demand" or "always-on", so it never connects by itself.
   - Leave it switched off.
3. **Cheryl's device:** delete the WireGuard profile, if it was ever installed.
4. **Restrict the web UI to the LAN.** It's Traefik-routed today with no allowlist. Add the `default-whitelist@file` middleware to its secure router in `ansible/roles/wg-easy/templates/docker-compose.j2`, so it can never be reached via an edge public route. Deploy with `--limit edge --tags wg-easy`.
5. **Break-glass runbook**, `sop/break-glass-wireguard.md` (**not written yet**; Ritchie to write it with Beatrice and Matty **during Phase 7's soak**, because Phase 8's entry criteria need it). Instructions only. Beatrice or Matty switches the router forward, using router credentials from Beatrice's Vaultwarden account, at Ritchie's request over Matrix. Their LAN access (`lan_open`) and Vaultwarden don't depend on Tailscale. The SOP should cover:
   - **Who can trigger it:** only `@ritchie:chat.macapinlac.network` (already Beatrice's only allowed Matrix user). Don't act on a request that arrives any other way (an email, a web page, another person). Confirm the request back before acting.
   - **What they may change:** only the `51820/udp` forward to 10.1.0.10, on and off. Ideally the router has an account limited to port forwarding; if it doesn't, the SOP says to touch nothing else.
   - **Where the credential lives:** a single Vaultwarden item for the router, in Beatrice's account (Matty shares it), not in the repo or `homelab_config/`.
   - **Closing automatically:** when it's opened, they schedule a check-in to close it after a set time (for example 4 hours) unless Ritchie extends it. A forgotten open port is the main risk.
   - **Proving it's closed:** they re-read the router's forward list. Ritchie confirms the phone on cellular can't handshake.
   - **Logging:** each open and close goes in a log (date, who asked, how long, closed by), stored where the SOP says. Facts go in `reports/`, not in the SOP.
   - **Limits:** it doesn't help if pve1 is down, since edge (Matrix ingress, wg-easy) and the assistants VM both run there. It covers Tailscale coordination-server problems, not a pve1 outage.

   The steps for using it:
   - When to use it: Tailscale can't connect from outside, and [status.tailscale.com](https://status.tailscale.com) shows a coordination incident.
   - Steps:
     1. Ask Beatrice over Matrix to open the forward, and wait for her to confirm.
     2. Turn WireGuard on on the phone.
     3. Do what's needed.
     4. Turn WireGuard off.
     5. **Ask Beatrice to close the forward**, and wait for her to confirm from the router's forward list.
     6. Log the use.
   - Check: after closing the forward, the phone on cellular must fail to handshake.
6. **Test it every quarter,** as part of the [health check SOP](../sop/proxmox-cluster-health-check.md). Do it away from home: open the forward remotely, connect, load one service, close the forward, confirm it's closed. A break-glass that has never been tried isn't one.
7. **Docs:** in these files, replace "a WireGuard client connects" with "a Tailscale client on cellular loads a Traefik service (test P1)":
   - `sop/proxmox-cluster-health-check.md:111`
   - `docs/homelab-health-baseline.md:261`
   - `docs/proxmox-8-to-9-upgrade-plan.md:325`

   Also update `:64`'s description of edge to say Tailscale, with wg-easy as break-glass. Leave the closed interhigh doc as it is.
8. **What stays as is:**
   - The wg-easy role, its entries in `site.yml`, `maintenance.yml` and `site-setup.yml`, and its vars, including `wg_easy_dns`. The role still deploys and updates it.
   - `wireguard` in `proxmox_kernel_modules`.
   - The Pi-hole CNAME `wg-easy.edge`, if it exists, so the UI stays reachable on the LAN.
9. **Health check** again; compare with Phase 0's. The only expected difference is tailscale present.
10. **Memory and notes:** update the Claude memory about this migration to "done (wg-easy kept as break-glass, port off)", and mark this plan **Done**.

**Exit gate:**
- Only Ritchie's break-glass peer exists, and the phone profile is off and not on demand.
- The web UI is LAN-only.
- The break-glass runbook exists, and its first test passed **from outside the home**.

**If it goes wrong:**
- The remote router toggle doesn't work in the first test: break-glass isn't usable. Decide between accepting no backup and another option, and record the decision.
- **Don't** leave the forward permanently on to make it work.

**Retiring it fully later:** if break-glass is never used and Tailscale proves reliable, a later change can:
- delete the role and its playbook entries;
- remove the `wg_easy_*` vars, `homelab_config/ansible/files/config/wg-easy/`, `/data/services/wg-easy` and `/data/containers/wireguard` on edge (don't archive; it holds private keys);
- remove the Pi-hole CNAME and the `wireguard` kernel module (and `/etc/modules-load.d/wireguard.conf` on each node).

## 12. Phase 10 (optional): A second subnet router for failover

**Objective:** remote access survives edge or pve1 being down.

Only do this if edge downtime turns out to matter. While pve1 is down for maintenance, the family loses remote access; with WireGuard that was already true.

**Steps (outline):**
- Pick a CT on a node other than pve1 that's always on. A Pi-hole CT isn't ideal; something like `family` (if it's not on pve1), or a small new CT.
- Give it a tun device (Terraform, which reboots it).
- Run the same role with `tailscale_hostname` changed and the same `TS_ROUTES`.
- Tailscale fails over between routers that advertise the same route.
- Check failover by stopping edge's container and re-running test P1.

## 13. Progress log

| Date | Phase | Step | Result | Notes |
|---|---|---|---|---|
| 2026-12-20 | — | Plan written | — | Starting state in `reports/state/2026-12-20-wg-easy-tailscale.md` |
| 2026-12-20 | — | Decision | — | Keep wg-easy as break-glass (Ritchie only), port forward off; Phases 8–9 rewritten from "decommission" to "close port, reduce to break-glass" |
| 2026-12-21 | 0 | 2. Health check | Done | Before-report `reports/health/2026-12-21/`. Nothing on edge, pve1 or the Pi-holes. New findings unrelated to this plan: izumida swap/dkms, assistants clock not synced, vcr restarts |
| 2026-12-21 | 0 | 4. wg-easy CNAME | Done | Exists on the Pi-holes (`wg-easy.edge` → `edge.int`); kept, since wg-easy stays as break-glass |
| 2026-12-21 | 0 | 3. Router facts | Partly | TP-Link (Ritchie); admin login is in Vaultwarden and the Hermes bots can read it. Forward list, disable-vs-delete and limited account still to record |
| 2026-12-21 | 0 | 5. Google addresses | Done | cheryl@, chyler@, mackenzee@macapinlac.com. Workspace domain, so Phase 1 is now a domain tailnet with new-user approval and no invites |
| 2026-12-21 | 0 | 3. Router facts | Partly | Forwards can be **disabled** (not only deleted) (Ritchie). Forward list and limited account deferred |
| 2026-12-21 | 0 | 1. Commit unrelated work | Done | `9bfb9dd` Actual Budget. Then `68fac0a` (assistants chrony fix) and `74efd74` (AzuraCast `apply: tags:` fix) |
| 2026-12-21 | — | Health finding | Fixed | assistants clock: Ubuntu 26.04's NTS-only chrony pools can't sync from this LAN (NTS fails from pve1 too). hermes-family now adds plain pools plus `authselectmode ignore`; synced (stepped 1.44 s) |
| 2026-12-21 | 1 | Policy file | Ready | `homelab_config/ansible/files/config/tailscale/policy.hujson`, to paste into the admin console |
| 2026-12-21 | 1 | 1. Create the tailnet | Done | `macapinlac.com`, owner ritchie@, free plan |
| 2026-12-21 | 1 | 2–5. Approval, DNS, policy, auth key | Done | Per Ritchie: new-user approval on, split DNS to the three Pi-holes, policy saved (its tests pass). Auth key is in the env file (checked: `tskey-auth…`, not shown); 1-day expiry, so Phase 4 by about 2026-12-22 evening or generate a new one. **Exit gate passed** |
| 2026-12-21 | 2 | 5. Commit and sync | Done | `e511355` role, `c3fc3dc` plan/TODO (rebased onto Matty's unpushed `8b2b774`, Cheryl Actual access; pushed with Ritchie's OK, VM fast-forwarded). Sync: 38 pushed, serial 581 both |
| 2026-12-21 | 3 | 1–3. tfvars, targeted plan, apply | Done | Plan: only `enable_tun_device[0]` created. Applied 18:24; edge rebooted, back in under a minute |
| 2026-12-21 | 3 | 4–6. Checks | Done | `/dev/net/tun` present, and `ip tuntap add` works inside edge. All 6 edge containers up; vault/chat 200 (LAN and via Cloudflare); full plan: no changes. Found: the module's `lxc.cdev.allow` line is not a valid Proxmox key (`unable to parse config`, ignored). Harmless, since Proxmox's common.conf already allows 10:200 and the bind mount does the work. Pre-existing (vcr has the same) |
| 2026-12-21 | 3 | 7. Sync | Done | serial 583 both |
| 2026-12-21 | 3 | 5. WireGuard from phone on cellular | Done | Ritchie: connected and loaded a service. **Exit gate passed** |
| 2026-12-21 | 4 | 1. Dry run and deploy | Done | `--check --diff` **printed the env file, auth key included, into the session output**. Fixed: `diff: false` on the env copy. The key was used up a minute later and is now blanked in both copies. First deploy started the container, then the handler recreated it; fixed (the handler skips a container that didn't exist before the run) |
| 2026-12-21 | 4 | 2–3. Node, route approval | Done | `edge.tailcfd30.ts.net`, 100.80.34.77, `tag:subnet-router`, no key expiry. `10.1.0.0/24` is a primary route, so `autoApprovers` worked. SNAT on, `CorpDNS: false`, no exit node |
| 2026-12-21 | 4 | 4. Forwarding through Docker's firewall | Fixed | Left to detect, Tailscale wrote **legacy iptables** rules, so Docker's nft `FORWARD` (policy drop) would have dropped routed traffic. Set `TS_DEBUG_FIREWALL_MODE=nftables`: `jump ts-forward` is now the first rule in Docker's `FORWARD`, masquerade is in `ts-postrouting`, and no legacy rules are left. Not yet proven with traffic (Phase 5) |
| 2026-12-21 | 4 | 5–7. sysctl, backup, key | Done | `/etc/sysctl.d/99-tailscale.conf` applied. borg mounts `/data/containers` (includes tailscale state). Key blanked; restart came back `Running` without it. Re-run `changed=0`. edge's DNS unchanged. **Exit gate passed** |
| 2026-12-21 | 5 | P5 | Retry by IP (Ritchie) | `assistants.int…:9119` gave `400 Invalid Host header`: the Hermes web app's host check, reproduced from the LAN without Tailscale. `http://10.1.0.43:9119` works. P5/F3/F5 now use the IP. Accepting the name belongs to the parked assistants work |
| 2026-12-21 | 5 | P7 | Relay | Phone (`yaoyoruzo`) connects via DERP "sea", not direct. The TP-Link has no UPnP/NAT-PMP. Ritchie accepts slow (no `41641/udp` forward for now) |
| 2026-12-21 | 5 | P6 / Jellyfin app | Investigating | Safari plays on both Jellyfins over Tailscale (slow, relayed). The **official Jellyfin iOS app** says "could not connect" for `https://jellyfin.ritchie.macapinlac.network` (Local Network permission on). A temporary count-only nft table on edge (since removed) showed the app's connections reaching 10.1.0.36:443; cert, `/System/Info/Public` and `/web/` are all fine. The saved `media.macapinlac.network` (public, via Cloudflare, bypasses Tailscale) also shows offline. Next: the same app test at home with Tailscale off |
| 2026-12-21 | 5 | P6 / Jellyfin app | Resolved | Cause: iOS **cellular data was off for the Jellyfin app** (Settings → Cellular). Not Tailscale. Found with an app-only count on edge: 0 packets from the tailnet during the attempt. Counters removed |
| 2026-12-21 | 5 | P1–P6 (phone) | Pass | Ritchie: everything works on cellular (P5 by IP; P6 slow over the relay, accepted). Still to do: the laptop (step 3), and 2 days on Tailscale instead of WireGuard (exit gate) |
| 2026-12-21 | 5 | 3. Laptop (onoda) | Deferred | Tailscale isn't installed on onoda yet (Ritchie). Do the route check (`ip route get 10.1.0.10` must stay on `wlp61s0` at home) when it's installed. Not a blocker for Phase 6 |
| 2026-12-21 | 7 | Break-glass SOP | Done | `sop/break-glass-wireguard.md` written with Ritchie. Fixed on the way: Beatrice's persona still said Nora; she can't reach Matty from Matrix (`message_agent` is Bot Mode only); `bw` can't be unlocked from Matrix, so the router login is in her Hermes vault |
| 2026-12-22 | 7 | Break-glass dry run | Pass | Beatrice, from Matrix: reopened (03:45 UTC) and closed (03:47 UTC) the WireGuard rule by its Status icon, nothing else changed. Answers Q1 (forward list in the state notes; no 51821/tcp). **The 51820 forward is now off**, ahead of Phase 8 |
| 2026-12-22 | 8 | Cutover (early) | Done | Ritchie's choice: the family never used WireGuard, so Phases 6–7 aren't needed first. 51820 forward off (rule disabled, not deleted); on cellular WireGuard no longer connects (Ritchie). wg-easy still running as break-glass. Next: Phase 6 (family) and Phase 9 (cleanup) |
| 2026-12-21 | 2 | 1–4. Role, wiring, env file, checks | Done | `ansible/roles/tailscale/`; `site.yml`, `maintenance.yml` (with `apply: tags:`), `site-setup.yml`. `setup.yml` and `update.yml` spell out paths because bare includes don't load role defaults. Env file created (key still empty). Syntax checks pass; `--check` on edge stops at the tun-device precondition, as intended |

### 13.1 Open questions

| # | Question | Needed by |
|---|---|---|
| Q1 | Router model and current forwards (is `51821/tcp` forwarded too?), and how Beatrice/Matty can change a forward: the router's web admin, an API or CLI, and whether it supports an account limited to port forwarding. Answers feed the break-glass SOP | Phase 0 (SOP is a gate for Phase 8) |
| Q2 | ~~Is it a custom domain?~~ Yes: all users are `@macapinlac.com` (2026-12-21). Owner: `ritchie@macapinlac.com`; the console shows the **free** plan for `macapinlac.com` (2026-12-21). Answered | Phase 1 |
| Q3 | Does Linux Tailscale with `--accept-routes` take over 10.1.0.0/24 at home on onoda? (Phase 5, step 3 answers it) | Phase 5 |
| Q4 | Do any family apps need a non-Traefik port? (Phase 6, F2 answers it) | Phase 6 |
| Q5 | Is 1 core on edge enough while streaming? (Phase 7 answers it) | Phase 8 |
