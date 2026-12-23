# Family assistants (Hermes on Matrix) — plan

Status: **Phase 2 pilot live** (2026-12-04): `@ritchie-assistant` runs on VM 308 `assistants` (pve1) and answers Ritchie in an encrypted DM. Next: Phase 3 (spouse, then teens).

## Goal

Every family member gets a private AI assistant they reach by an encrypted DM on
`chat.macapinlac.network`, and the family group chat gets one shared assistant.
GwenBot stays on the Mac mini: its tools are Mac-only and its Hermes cannot run the
Matrix adapter, which is Linux-only. Ritchie's assistant on the new VM may reach
GwenBot as a Hermes peer later; that is optional and not part of the first phases.

## Decisions

| Topic | Decision |
|---|---|
| Host | New **VM** (not an LXC) on **pve1**. Agents run shell, browser and sandbox tools, so they get their own kernel. |
| OS | Ubuntu LTS cloud image, provisioned with cloud-init |
| Isolation | One Linux account per assistant, each with its own Hermes install and owner-only `~/.hermes` (mode 0700). Family members get **no** SSH or shell login. |
| Assistants | `ritchie`, `<spouse>`, `<teen1>`, `<teen2>` (private, one each) and `family` (shared) |
| Matrix | One bot account per assistant with a **role-based, permanent ID** (`@ritchie-assistant`, `@family-assistant`, ...), because Matrix can't rename accounts. Each assistant's **name** is its display name plus its persona in `~/.hermes/SOUL.md`, and both can change any time. E2EE `required`; python-olm builds from source on Linux. |
| Models | All assistants use **Ritchie's subscriptions**, at Ritchie's choice. ChatGPT (`openai-codex`) for everyone. The Claude subscription plugin only on Ritchie's own assistant, because consumer Claude plans are 18+. |
| Family bot | Answers Ritchie, spouse and both teens, only in the family room, only when mentioned. Memory is shared by design; sessions stay per user (`group_sessions_per_user: true`). |

Known trade-off: one ChatGPT subscription serves five agents, so they share its
rate limits, and LiteLLM spend caps do not apply to subscription OAuth.

## VM sizing and placement

| Setting | Value | Why |
|---|---|---|
| Node | pve1 (6 cores, 31 GB, about 7 GB in use) | Chosen by Ritchie |
| vCPU | 4 | Hermes mostly waits on the model |
| Memory | 12 GB, balloon minimum 4 GB | pve1 already has 26 GB allocated to CTs and hosts **edge and dns0**; the host must be able to reclaim memory |
| Disk | 100 GB on `local-mx500` (183 GB free) | One Hermes install plus a browser per account |
| VMID / IP | 308 / 10.1.0.43 (proposed; the IP did not answer ping 2026-12-04, so check the router's DHCP range) | Next free values |
| Firewall | **Superseded 2026-12-22:** UFW, inbound only (SSH, 80, 443 from 10.1.0.0/24), outbound open to the LAN and internet for every account; see `docs/assistants-vm-traefik-plan.md`. Original design: **nftables inside the VM** (managed by Ansible). Outbound: internet, DNS, SearXNG; `chat.macapinlac.network` is reached through Cloudflare. **Deny** the rest of 10.1.0.0/24 (Proxmox, SSH, admin UIs). Inbound: SSH only. The datacenter-level Proxmox firewall is off, and turning it on would change every node's policies. | Agents act on prompts that can carry prompt injection |

## Tool scope per assistant (`platform_toolsets.matrix`)

| Assistant | Toolsets | Notes |
|---|---|---|
| ritchie | web, terminal, file, browser, vision, todo, skills, cronjob | Runs inside the VM only; the firewall still applies |
| spouse | web, vision, todo, cronjob | Widen later on request |
| teens (15, 16) | search, vision, todo | No terminal, file, browser or code execution at first |
| family | search, todo, cronjob | Reminders go to the family room (home room) |

## Phases

### Phase 1 — VM infrastructure

1. Add a Terraform VM module (`terraform/modules/vm`, bpg `proxmox_virtual_environment_vm`,
   provider `~> 0.66`). Cover the Ubuntu cloud image, cloud-init user and keys (the
   same terraform/ansible keys as the CTs), static IP, ballooning and firewall rules.
   Keep it separate from `services_containers`.
2. Generate the inventory group `hermes_family`. Before any apply, read `plan` for
   `module.services_containers[...] will be updated` lines (see the CT reboot
   caveat). Sync control machines before and after.
3. Run `host-setup.yml` against the VM and add it to `managed_hosts` for borgbackup
   over an **NFS mount**, because a VM has no bind mounts.

Done 2026-12-04. Notes for the next VM:
- Ubuntu cloud images block root SSH. Copy the cloud-init `ubuntu` user's key to
  root first: `sudo install -m 600 /home/ubuntu/.ssh/authorized_keys /root/.ssh/`.
  Then run `host-setup.yml --private-key ~/.ssh/id_rsa_homelab_terraform` as usual.
- Install `qemu-guest-agent`, then set `agent_enabled = true` in tfvars. The apply
  reboots the VM to add the agent channel.
- Add the `.int` host record on all three Pi-holes (`dns.hosts`).

### Phase 2 — Hermes role (pilot: Ritchie only)

1. Add an Ansible role `hermes-family` that is data-driven by a list of assistants:
   - Create the Linux user (no password, no SSH key) and run `loginctl enable-linger`.
   - Install Hermes with the official installer (`install.sh`) as that user, at a pinned version.
   - Template `config.yaml`: model, `platform_toolsets.matrix`, `matrix:` block
     (require_mention, allowed_users, allowed_rooms, auto_thread, E2EE required).
   - Write `.env` from the Git-ignored `homelab_config/ansible/files/config/hermes-family/<name>.env`.
   - Install the gateway as a systemd user service (`hermes gateway install`) with the
     systemd watchdog.
2. Matrix side: create `@ritchie-assistant` with `register_new_matrix_user` (not admin),
   and exempt bot users from Synapse rate limits with the admin API
   `/_synapse/admin/v1/users/<id>/override_ratelimit`.
3. Model login is **interactive and per assistant**. Ritchie completes the ChatGPT
   device-code login (`hermes auth add openai-codex`) as each user. Never copy one
   `auth.json` between accounts: rotating refresh tokens would log the others out.
4. Set `MATRIX_RECOVERY_KEY_OUTPUT_FILE` so the bot's generated recovery key lands in
   a 0600 file. Store it with the other homelab secrets.
5. Verify: an encrypted DM gets a reply, a non-allowed user is ignored, the firewall
   blocks LAN admin targets, and the assistant survives a VM reboot.

Pilot notes (2026-12-04), now in `roles/hermes-family`:
- Install from the installer **at the pinned commit**
  (`raw.githubusercontent.com/NousResearch/hermes-agent/<commit>/scripts/install.sh`),
  with `--non-interactive --skip-browser --skip-computer-use`. The site's
  `install.sh` is newer than the release.
- `hermes pm install --extra matrix` builds python-olm from source because there is
  no Python 3.14 wheel. It needs `build-essential` and `cmake`.
- The `ansible` user can only sudo to root, so per-user commands use `runuser -l`.
  The gateway is a systemd user unit (`hermes gateway install`) with linger enabled.
- On first start the bot sets up cross-signing and writes a recovery key file. Move
  it into the secrets file as `MATRIX_RECOVERY_KEY`; the role then sets it in `.env`
  and deletes the file.
- Bot account: register it (not admin), log in once with the device name
  "Hermes (assistants VM)", and store the user ID, password, token and device ID in
  `homelab_config/ansible/files/config/hermes-family/<name>.env` (mode 0600).
- No Synapse rate-limit override was needed for a single DM.

### Phase 3 — Spouse, then teens

Repeat Phase 2 per person with their tool scope. Each person creates their own Matrix
account with a registration token, then DMs their assistant.

**Cheryl's assistant: Gertie** (planning, 2026-12-06)

- Repo `rsmacapinlac/gertiebot` (private) created from `norabot`'s structure. `SOUL.md` is
  Cheryl's own definition of Gertie (2026-12-06), kept in her words, plus the fixed boundaries
  (purchases and bookings need Cheryl's confirmation). Gertie's emoji is still Cheryl's to pick.
- Shared skills: `skill_tiers: [core, adult]` loaded from the read-only
  `/opt/macapinlac-assistant-skills` checkout; Gertie maintains them from her own writable clone
  (ADR 0009). `nextcloud` and `vikunja`
  need the `terminal` toolset and Gertie's own credentials in `hermes-family/cheryl.env`.
- Nextcloud: same instance as Nora (`NEXTCLOUD_URL: https://nc.macapinlac.network`), with a
  Nextcloud account of Gertie's own; Cheryl shares the folders Gertie may use.
- Deployed 2026-12-06: account `cheryl`, bot `@cheryl-assistant` (display name Gertie), toolsets
  `web, terminal, file, browser, vision, todo, skills, cronjob`, ChatGPT login done, web app on
  `https://cheryl.assistants.macapinlac.network` (was `http://10.1.0.43:9120` until 2026-12-22), Nextcloud account `gertie` (household group, app password in
  `cheryl.env`). Cheryl's Matrix account `@cheryl` was created with `register_new_matrix_user` and a
  temporary password she changes on first sign-in.
- The first run on a fresh account found a role bug: `hermes config get` exits 1 for unset keys
  (`platform_toolsets.matrix`); the read task now tolerates "Config key not set".
- Open: Gertie's Vaultwarden account and API key (`BW_CLIENTID`/`BW_CLIENTSECRET` in
  `cheryl.env`), Cheryl's Google sign-in (`setup.py --auth-url`), Cheryl sharing Nextcloud folders
  with `gertie`. No Vikunja for now.

### Phase 4 — Family group assistant

Create `@family-assistant`. Ritchie creates the family room with E2EE and invites all
four people and the bot. Set `allowed_rooms` to that room and `allowed_users` to all
four, then `/sethome` in the room for reminders.

### Phase 5 — Operations

- Updates: a `maintenance.yml` play that runs the Hermes updater per user and restarts its service.
  Until then, run `hermes update --yes` from a shell as each account (not through the bot: its
  terminal tool stops after 180 s and leaves the update half-done, as on 2026-12-09), then bump
  `hermes_family_version`/`hermes_family_commit`. The role sets `approvals.deny` so the bots
  cannot run `hermes update` themselves.
- Backups: borg `/home/*/.hermes`. **It includes the Matrix crypto store**; losing
  `platforms/matrix/store/crypto.db` breaks the bot's E2EE identity.
- Health: add the VM and per-user gateway services to the weekly check.

## Repositories: one per assistant, plus shared skills (planned 2026-12-04)

Follows GwenBot's ADR 0006 pattern: canonical content lives in Git, Hermes loads
skills through `skills.external_dirs`, and each profile gets a thin `SOUL.md`
bootstrap that points at the bot repo.

| Repo (private, GitHub `rsmacapinlac/`) | Holds | Assistant access |
|---|---|---|
| `macapinlac-assistant-skills` | Generic skills shared by every assistant, plus its own Hermes-only ADRs (revisited from GwenBot's 0001-0006: Hermes-native credentials and frontmatter, Node runtime, tiered layout, read-only checkout, bot-repo integration) | **Every assistant may commit and push** (its ADR 0009, 2026-12-07, superseding 0006), from its own clone with its own write deploy key. Assistants load the root-owned `/opt` checkout, which follows `main`. |
| `norabot` | Nora's `AGENTS.md`, `SOUL.md`, `IDENTITY.md`, `USER.md` (Ritchie), `MEMORY.md`, `operations/hermes/SOUL.md` bootstrap, Nora-only `skills/` | **Nora may commit and push** with a deploy key for this repo only, like Gwen's standing authorization for `gwenbot`. |
| `<name>bot`, one per later assistant | That assistant's identity and user context | Each deploy key reaches only its own repo, so one assistant can't read another's context or memory. |
| `gwenbot` (existing) | Gwen: Ritchie's personal assistant, agent-agnostic (Claude Code, Pi, Codex, Hermes) | **Unchanged and independent.** Gwen does not depend on Hermes or load the shared repo. |

Skills **copied** from `gwenbot` as starting points (first pass): `searxng`, then
`nextcloud`, `outline`, `freshrss`, `tubearchivist`. Each copy is rewritten to the shared
repo's Hermes-only ADRs (Hermes-native credentials, frontmatter and layout) and loses
Gwen-specific values (for example the Nextcloud skill's `Apps/Hermes - Gwenbot` folder).
Gwen keeps her own copies and ADRs unchanged.

On the VM:
- `/opt/macapinlac-assistant-skills`: one root-owned checkout at a pinned commit, updated by
  Ansible. Hermes can rewrite skills in writable external dirs, so the assistants
  must not be able to write here.
- Group the shared repo into folders (`core/` for everyone, `adult/` for skills like
  Vaultwarden). Each assistant's `skills.external_dirs` lists only its folders.
  Credentials (one set per assistant, ADR 0001) remain the real access control.
- `~/workspace/<name>bot`: each assistant's own clone, writable by that account.
  `skills.external_dirs` adds its `skills/`. The role deploys
  `operations/hermes/SOUL.md` from it as `~/.hermes/SOUL.md`, replacing the
  `homelab_config` persona file.
- Egress: GitHub over HTTPS/SSH is internet traffic, so the firewall already allows it.

The pilot `@ritchie-assistant` is **Nora** (display name and persona from `norabot`).

Order of work: create the empty repos and deploy keys, scaffold `norabot` from
GwenBot's structure (identity and context only, no copied memory), scaffold
`macapinlac-assistant-skills` with Hermes-only ADRs, copy `searxng` first, then point Nora at both.

### Status (2026-12-04)

Done:
- `rsmacapinlac/macapinlac-assistant-skills` (private): Hermes-only ADRs 0001-0008 and
  `core/nextcloud`. Loaded read-only from `/opt/macapinlac-assistant-skills`, which follows `main`
  (`hermes_family_skills_version`). Since 2026-12-07 (Ritchie's decision, its ADR 0009) every
  assistant also has a writable clone at `~/workspace/macapinlac-assistant-skills` with its own
  write deploy key, and pushes changes there; they reach all assistants on the next role run.
  Ritchie accepted that one compromised assistant can change skills the others run.
- `rsmacapinlac/norabot` (private; **renamed `rsmacapinlac/beatricebot` 2026-12-22**, cloned at `~/workspace/beatricebot`, inventory `bot_repo: beatricebot`): Nora's identity, user context, memory, bootstrap, and
  `skills/bluebubbles` (Ritchie's iMessage via the Mac mini's BlueBubbles, read-only helper,
  sends only with approval). Nora pushes with a write deploy key; the role only fast-forwards a
  clean clone.
- Search: Hermes' built-in `web_search` with `web.search_backend: searxng` (ADR 0008). The
  `gwenbot` `searxng` skill was **not** migrated: Hermes reserves `SEARXNG_URL` and won't pass it
  to skills.
- Nextcloud: account `nora` (display name "Nora (assistant)") with an app password in Nora's
  secrets. **Ritchie shares the folders Nora should use with `nora`.**
- Firewall (superseded 2026-12-22: UFW inbound only, no per-account egress rules): per-account `lan_allow` (nftables `meta skuid`). Only Nora's account reaches
  BlueBubbles (10.1.0.231:1234).
- Vikunja: shared `core/vikunja` skill (migrated from `gwenbot`'s `todo`, renamed to avoid Hermes'
  built-in `todo` tool). Nora uses a scoped API token on **Ritchie's own account** (his choice):
  it can't delete projects or labels but **can delete tasks** (accepted 2026-12-04; the skill
  forbids deletes). Family assistants get their own Vikunja accounts.
- Gmail and Google Calendar: Hermes' bundled `google-workspace` skill (ADR 0008; Gwen's `gog`
  skills not migrated). macapinlac.com is Google Workspace. Nora uses **Gwen's existing OAuth
  client** (Ritchie's choice; the two can't be revoked separately). The client file is in
  `homelab_config/.../hermes-family/google_client_secret.json`; the role copies it when
  `google_workspace: true`. Each person signs in their own assistant once with the skill's
  `setup.py --auth-url` / `--auth-code`. In v0.23.5, `setup.py` ignores the documented
  `--services` option and requests Gmail, Calendar, Drive, Docs, Sheets and Contacts; narrow it on
  Google's consent screen if offered. Nora's sign-in granted all of them, and her rules limit her
  to Gmail and Calendar. On demand only; sends and event changes only on approval.
- Web app URLs since 2026-12-22: `https://ritchie.assistants.macapinlac.network` (Beatrice) and `https://cheryl.assistants.macapinlac.network` (Gertie), through Traefik on the VM (Docker, host network, no Docker socket; routes in `homelab_config/hosts/assistants/traefik/assistants.yml`). The web apps listen on `127.0.0.1` only; role options `webapp.host`, `public_url`, `trusted_proxies`. LAN and Tailscale only.
- Conduit (iPhone): Hermes' gateway **web app** (`webapp.enabled`, not the old `hermes
  dashboard`) on `http://10.1.0.43:9119`, LAN only (input firewall `hermes_family_webapp_from`).
  Plain HTTP like Gwen's, so browser features that need HTTPS (microphone, clipboard,
  notifications) are off; Tailscale is the upstream route if needed. The login is username plus a
  scrypt hash set with `bin/hermes-family-webapp-password.py <name>`; the password itself is never
  stored. The role builds the bundle (`hermes webapp --build-only`, `apps/desktop/dist-webapp`).
  The `conduit_push` plugin is pinned to Gwen's commit `0c68ec8c` (0.126.2). **The app pairs
  automatically over the dashboard connection** (no pairing code); notifications go via
  `push.milim.dev`, end-to-end encrypted.
- Conduit removed (2026-12-10, Ritchie's choice): `conduit_push` dropped from Beatrice's and
  Gertie's inventory entries and the plugin uninstalled (`hermes plugins remove conduit_push`)
  from both accounts. The role only installs it when `conduit_push` is set; it never removes it.
- Hermes iOS app (superseded 2026-12-22: the API server is removed; the official app uses the web app URL above): its manual setup asks for the **API server** (port
  8642, Bearer `API_SERVER_KEY`), not the web app. Role option `api_server: {port}` binds it to the
  VM's LAN address with a LAN-only input rule; the random key is `API_SERVER_KEY` in the
  assistant's secrets file. Enabled for Beatrice (`ritchie`, 8642). Hermes warns that it is
  network-reachable with an unsandboxed terminal: the same exposure as the web app.
- Browser: Hermes' built-in `browser_exec` on its packaged headless Chromium (ADR 0008;
  `gwenbot`'s `agent-browser` skill not migrated). The role installs Chromium's Ubuntu libraries
  (`hermes_family_browser_packages`) and runs `hermes pm install chromium` for assistants with the
  `browser` toolset. Chromium runs as the assistant's account, so the VM firewall blocks it from
  the LAN as well.
- Backups: VM 308 is in the cluster's nightly vzdump job (00:30, snapshot, `ProxmoxBackups`,
  **keep-last 1** for every guest). First manual backup 2026-12-04 (2.6 GB).
- hwhl control machine (**retired 2026-12-22**: Matty's `hwhl` profile moved back to ishigo, the Mac mini, and the VM is no longer a control machine; see `docs/assistants-vm-traefik-plan.md` Phase 1). Original, 2026-12-06: Hermes profile `hwhl` (Matty, bot ID `@hwhl`) on the `ritchie` account,
  alongside Nora. It replaced Matt on the Mac mini, retired the same day (profile, checkout,
  tooling and keys removed there; its Proxmox key revoked; archive
  `~/hermes-hwhl-matt-retired-20261206.tar.gz` on the mini). Ritchie chose the same account as Nora and accepted
  that Nora's tools can read its keys and that the account reaches the whole LAN. The role
  (`ritchie`'s `workspace_repos`, `lan_open`, `homelab_control`, `ssh_authorized_keys`)
  clones `rsmacapinlac/hwhl` to `~/workspace/hwhl` (read-only deploy key, alias
  `github.com-hwhl`), opens the LAN for that uid only, installs Ansible and Terraform with
  strict-SSH wrappers in `~/.local/bin`, creates the Proxmox root key, and authorizes the laptop
  key. Post-playbook, by hand:
  1. Copy `~/.ssh/id_rsa_homelab_ansible` and `id_rsa_homelab_terraform` (and `.pub`) from the
     laptop to `ritchie@10.1.0.43:.ssh/` (mode 600).
  2. Authorize `~/.ssh/id_ed25519_homelab_proxmox_ritchie.pub` in
     `/etc/pve/priv/authorized_keys` on any node, prefixed
     `from="10.1.0.43",no-agent-forwarding,no-port-forwarding,no-X11-forwarding`. Revoke by
     deleting the `ritchie-proxmox-root@assistants` line.
  3. Seed `~/.ssh/known_hosts` from a verified source (the Mac mini's was used); the wrappers
     check host keys strictly. The VM's own entry (10.1.0.43) must come from its
     `/etc/ssh/ssh_host_*_key.pub`: the mini had a stale key for that IP.
  4. Copy the Git-ignored working files from the laptop (the sync skill's set: `homelab_config/**`,
     ignored `ansible/roles/*/files/**`, `terraform/terraform.tfstate*`, `terraform/.proxmox-token`,
     `reports/**`) with `tar` over SSH so the `group_vars/all.yml` symlink survives, then make
     them owner-only. 2026-12-06: 269 files, checksums verified. Once both checkouts are clean at
     the same commit, `skills/sync-control-machines` can keep them in step (peer
     `ritchie@10.1.0.43`).
  5. Create the profile as on the mini (`hermes profile create hwhl --no-alias`, model, `terminal.cwd
     ~/workspace/hwhl`, `skills.external_dirs ["~/workspace/hwhl/skills"]`, timezone) and install
     Matty's self-maintained canonical `operations/hermes/SOUL.md` from this repository;
     see `operations/hermes/README.md` for the profile-specific destination, overwrite
     boundaries and rollback. GwenBot is no longer an identity source or maintainer.
     Verify persona reload separately; a file copy does not establish adoption by an active session.
     It shares Nora's ChatGPT login.

- LiteLLM fallback (2026-12-07): the `litellm` role on `family` (10.1.0.42:4000, Postgres
  alongside), with the old Anthropic and OpenRouter keys. **Fallback only**: each assistant keeps
  ChatGPT as its main model and Hermes switches to `kimi-k2.5` through LiteLLM when that fails
  (`fallback_providers`, `providers.litellm`). Each assistant has its own virtual key
  (`LITELLM_API_KEY` in its secrets file; alias `hermes-family-<name>`), limited to `kimi-k2.5`
  with a $10 budget per 30 days; the role sets it up once the key is in the secrets file
  (`hermes_family_litellm_url`), and the firewall lets every account reach the proxy. Matty's
  `hwhl` profile has its own key (`hermes-family-ritchie-hwhl`, stored as `LITELLM_API_KEY_HWHL`
  in `ritchie.env`), set by hand in `~/.hermes/profiles/hwhl/` because the role doesn't manage
  profiles. Assistants use `http://litellm.family.macapinlac.network:4000/v1` (Pi-hole CNAME, UI at
  `https://litellm.family.macapinlac.network/ui/`); the firewall opens only 10.1.0.42:4000
  (`hermes_family_litellm_addr`), not `family`'s Traefik on 443, which would expose every service
  there. Prompts are not stored in LiteLLM's spend logs. New keys: `POST /key/generate` with the
  master key from `homelab_config/ansible/files/config/litellm/environment`.

Hermes lessons:
- Hermes blocks its provider and platform variables (`SEARXNG_URL`, `BLUEBUBBLES_*`, ...) from
  skill passthrough. Skills use their own names (`IMESSAGE_BB_*`).
- Skill variables must be both declared in `required_environment_variables` and present in
  `~/.hermes/.env` (`skill_env` / `skill_secrets` in the inventory).

## Nextcloud: one account per assistant

Each assistant gets **its own Nextcloud account** on `nc.macapinlac.network` (for
example `assistant-<name>`), with an app password in that assistant's secrets file.
People share the folders their assistant may use with that account; an assistant
never holds a person's own credentials. The teens' assistants see only what the
teens share. Nextcloud is reached through its public hostname (Cloudflare and edge),
which the egress firewall already allows.

Every public `*.macapinlac.network` service is reachable from the VM this way. The
LAN firewall does not protect them; their own logins do.

## Moving GwenBot to the VM (dropped, 2026-12-04)

Ritchie is considering decommissioning GwenBot's Hermes on the Mac mini and running
her on this VM. Status: **dropped.** Gwen remains Ritchie's personal assistant, agent-agnostic and not dependent on Hermes, so she is not moving. Notes kept for reference:

- **iMessage stays on the Mac.** The BlueBubbles server needs macOS. Update the
  `bluebubbles` skill to call the Mac mini (`http://10.1.0.231:1234`) instead of
  localhost, and allow that address in Gwen's egress rules. The Mac mini keeps this
  job, so it is not fully decommissioned.
- **Lost on Linux:** computer use, Apple Notes, Reminders and Find My skills, and
  the Mac-side keep-awake and nightly-reboot setup. Check Conduit.
- **Per-account egress rules.** nftables matches the sending account
  (`meta skuid`), so Gwen's account can reach her internal endpoints while the
  family assistants stay blocked from the LAN:
  - BlueBubbles on the Mac mini (10.1.0.231:1234)
  - Marie's peer API (10.1.0.62:8642), if peering continues
  - `*.ritchie.macapinlac.network` through its Traefik (10.1.0.36:443): SearXNG, TubeArchivist
- **Matt (the homelab profile) is undecided.** He administers Proxmox, Ansible and
  Terraform, which the VM firewall exists to block. Options: keep him on the Mac
  mini, give him a separate VM, or add per-account LAN admin rules on a shared kernel.
- **State to move:** memory, sessions, cron jobs, kanban, skills and the
  `~/workspace/gwenbot` repo. Credentials are re-authenticated, not copied. Telegram
  is a switch-over, because one gateway owns the bot token.
- **Process:** follow GwenBot's own `sop/hermes-install.md`, with a dated cut-over
  and a way back (the Mac install stays stopped but intact until Gwen is proven on
  the VM).
- **Sizing:** revisit the 12 GB on pve1 once Gwen's load is known.
- **Effect on the pilot:** if Gwen moves, she takes over `@ritchie-assistant`
  (display name "Gwen"), and the pilot persona is replaced.

Next step: a read-only inventory of Gwen's and Matt's dependencies (platforms,
skills, cron jobs, LAN endpoints, Mac-only tools), then a migration plan.

## Open items

- Ubuntu LTS version and image URL; the router's DHCP range for 10.1.0.43.
- Spouse's and teens' Matrix usernames, and the bot display names.
- Whether Ritchie's assistant should peer with GwenBot (`hermes peer add`), and what
  it may delegate.
