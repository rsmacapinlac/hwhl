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
| Firewall | **nftables inside the VM** (managed by Ansible). Outbound: internet, DNS, SearXNG; `chat.macapinlac.network` is reached through Cloudflare. **Deny** the rest of 10.1.0.0/24 (Proxmox, SSH, admin UIs). Inbound: SSH only. The datacenter-level Proxmox firewall is off, and turning it on would change every node's policies. | Agents act on prompts that can carry prompt injection |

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

### Phase 4 — Family group assistant

Create `@family-assistant`. Ritchie creates the family room with E2EE and invites all
four people and the bot. Set `allowed_rooms` to that room and `allowed_users` to all
four, then `/sethome` in the room for reminders.

### Phase 5 — Operations

- Updates: a `maintenance.yml` play that runs the Hermes updater per user and restarts its service.
- Backups: borg `/home/*/.hermes`. **It includes the Matrix crypto store**; losing
  `platforms/matrix/store/crypto.db` breaks the bot's E2EE identity.
- Health: add the VM and per-user gateway services to the weekly check.

## Open items

- Ubuntu LTS version and image URL; the router's DHCP range for 10.1.0.43.
- Spouse's and teens' Matrix usernames, and the bot display names.
- Whether Ritchie's assistant should peer with GwenBot (`hermes peer add`), and what
  it may delegate.
