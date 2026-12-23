# Hermes native iOS connection: reset and implementation plan

> **Superseded 2026-12-22** by `docs/assistants-vm-traefik-plan.md`. This plan was about the third-party app and the API server (8642), which is gone. The official Hermes Agent iOS app connects to each assistant's web app at `https://<person>.assistants.macapinlac.network` (self-hosted server, web app username and password) through the `hermes-mobile-app-connector` plugin.

Status: **Planning only. API rollout reverted; ordinary new-chat schema incompatibility reproduced; existing Bot Chats reported working before rollback.**

## Goal and authority

Connect the native Hermes iOS beta to the existing gateways on VM 308,
`assistants.int.macapinlac.network` (`10.1.0.43`), covering the existing
`ritchie/default`, `ritchie/hwhl` and `cheryl/default` profiles. Preserve existing
Conduit/Desktop access, account/profile boundaries, sign-in credentials and chat data.

Ritchie authorized reverting the mistaken API rollout, then planning the correct
implementation. This document does not authorize new network exposure, account
creation, credential rotation, Hermes upgrades, direct core patches or broad
family-role redeployment. Do not implement a replacement until the client/build,
connection contract and any required live changes are explicit and reviewed.
No commit/push is included in this task's authority.

## What was wrong with the first attempt

We provisioned the API before verifying this particular client's complete
connection contract. Its API auth and a minimal chat worked, but those probes
did not exercise the native app's Bot Mode new-chat workflow. The app DOES
require an API server as well as a separate Bot Mode connection; the later
suggestion to replace its API URL with 9119 was also incorrect. The confirmed
problem is an incompatible new-chat parameter shape, not evidence that enabling
the API corrupted existing settings. The exact phone request was not captured;
the request assembled by its release source was reproduced against the installed
Ritchie server's actual validator without creating a session or running inference.

The supplied video demonstrates the native app signing into the same gateway
Webapp URL as a browser, with existing dashboard username/password credentials:
https://www.youtube.com/watch?v=6oRKoHsyxnE&t=650s (10:50–11:47).
That is a different connection walkthrough, not the contract of this installed
third-party build. Do not substitute it for the verified source below.

## Exact client and reproduced incompatibility

- Client: Caffeinated Code's independent `vburojevic/hermes`, not the previously
  inspected `uzairansaruzi/hermex` repository and not a Nous-owned mobile app.
- Phone screenshot: version `1.0 (2612031310)` Beta; primary API URL
  `http://10.1.0.43:8642`; Bot Mode enabled with backend `10.1.0.43:9119`.
  The API credential is concealed. Do not infer its value or request it in chat.
- Matching published tag: `v1.0-2612031310`, resolved to commit
  `4be3fddad2672c9c000709da021315554c97a49a` (not just current main).
- Release docs `docs/connecting-and-voice.md:9–32` explicitly require the API
  bearer connection for chat metadata and REST, plus a separate authenticated
  backend connection for Bot Mode. When Bot Mode is connected, normal chat turns
  use its JSON-RPC socket rather than the API's detached-runs route.
- Release source `App/Model/ConversationModel.swift:5802–5819` assembles
  `session.create` with `source: "desktop"`, `idempotency_key`, optional
  `reasoning_effort`, model/provider and cwd. `BotRoster.swift:1451–1454` forwards
  this unchanged to `GatewaySocket.swift:368–375`; there is no create-schema
  translation in that path. `Inspector/PreviewBridge.swift:12` defines `desktop`.
- Installed Ritchie source `tui_gateway/contracts/canonical_sessions.py:22–34`
  accepts `source: "gui"`, `request_id` and `reasoning` instead. The canonical
  dispatch returns code 4001, message `invalid_params`, with rejected fields
  (`gateway/session_controls.py:374–383`), before a session is created.
- Isolated execution of that installed `canonical_param_problems` validator:
  minimal release shape -> `[source, idempotency_key]`; with Think ->
  `[source, idempotency_key, reasoning_effort]`; canonical-shape control -> `[]`.
  Assertions passed, exit 0. This did not contact a model, mint a chat, read
  credentials or modify Hermes core. This is a concrete compatibility blocker;
  phone acceptance and any later failures still need testing after it is resolved.

Ritchie reports that he could message both Matty and Beatrice through Bot Mode
before rollback. This is user-reported working behavior, not contradicted by the
ordinary-new-chat reproduction. The exact release has separate paths:
`ConversationModel.swift:5311–5325` reuses/resumes the selected Bot Chat, creating
one only if absent with profile/title/hidden/follow_profile_config; it does NOT
send the legacy ordinary-new-chat fields identified above. The incompatible
ordinary new-chat path is `ensureChatRuntime` at lines 5795–5819. Do not describe
all Bot Mode messaging as broken, disable it as the default repair, or require
an upgrade to restore a workflow the user already reports worked.

Pinned evidence:
- https://github.com/vburojevic/hermes/releases/tag/v1.0-2612031310
- https://github.com/vburojevic/hermes/blob/4be3fddad2672c9c000709da021315554c97a49a/docs/connecting-and-voice.md#1-two-transports
- https://github.com/vburojevic/hermes/blob/4be3fddad2672c9c000709da021315554c97a49a/App/Model/ConversationModel.swift#L5802-L5819

A bounded repository issue-page query was checked for compatibility reports;
that search is not proof no matching issue exists. Issue #201 concerns
an older build's missing `submission_id`, not this confirmed create mismatch.
Do not claim that fix covers new-chat creation or recommend a blind upgrade.

Official documentation says the gateway Webapp is the supported backend for
Desktop, Webapp and mobile clients; standalone dashboard/serve are deprecated:
https://hermes-agent.nousresearch.com/docs/user-guide/features/web-dashboard
API server documentation, for contrast:
https://hermes-agent.nousresearch.com/docs/user-guide/features/api-server
For a client using SSH rather than URL sign-in:
https://hermes-agent.nousresearch.com/docs/developer-guide/gateway-ssh-clients

## Confirmed baseline

| Item | Observed state |
|---|---|
| Ritchie account gateway | Existing user `hermes-gateway.service`; multiplexing enabled |
| Cheryl account gateway | Existing user `hermes-gateway.service`; multiplexing enabled |
| Matty (`hwhl`) | Named profile served by Ritchie's gateway, not a separate process |
| Installed source commits | Ritchie: `a6d60eda2aa6d0bf59189a79647ca8e35600a141`; Cheryl: `a428f5344f777ccafe389c79d5b09384abef1437` (different; do not assume role defaults describe both) |
| Ritchie Webapp | `http://10.1.0.43:9119` (LAN plus local loopback listener) |
| Cheryl Webapp | `http://10.1.0.43:9120` (LAN plus local loopback listener) |
| Firewall | Existing LAN source `10.1.0.0/24`; default input drop |
| Profile workdirs | `ritchie/default` and `cheryl/default`: `.`; `hwhl`: `/home/ritchie/workspace/hwhl` |
| Local inventory drift | The control checkout's family assistant list omits live Cheryl; full-role rendering is unsafe until reconciled |

Baseline comparison showed the API rollout had changed only the three API
listener settings per account, each profile's API key, and the API firewall block.
Model, workdir, multiplexing and Webapp settings were unchanged. Unchanged settings
do not prove absence of behavioral interactions between listeners.

The relative workdir `.` is pre-existing. Upstream issue #160864 describes a
native-client `invalid_params` caused by invalid/nonexistent workspace paths:
https://github.com/NousResearch/hermes-agent/issues/160864
It is only a hypothesis here: no matching refusal was found in the bounded
redacted log inspection, and the selected phone workspace is not fully visible.
Do not "fix" workdirs or create arbitrary directories without a reproduced
failing request and explicit target agreement.

## Phase 0 — rollback (executed)

- Drift-checked all three profiles and firewall before restoration; refused any
  unrelated change rather than overwriting it.
- Saved forward-recovery files in the root-only directory
  `/var/lib/hermes-family/api-backups/pre-rollback-20261206T230706Z`.
- Through a host-limited Ansible rollback playbook, restored config/environment
  backups and `/etc/nftables.conf` from the original baseline
  `/var/lib/hermes-family/api-backups/20261206T222813Z`.
- Validated nftables before applying. The LAN API listeners stopped through reload,
  but an all-interface socket check found Cheryl's cached API key had left an API
  listener on loopback 8642. Restarted only Cheryl's gateway gracefully through
  Ansible (PID 125295 -> 134991, exit 0); Ritchie's PID remained 109557.
  Final `ss` verification found no listener on 8642/8643 on any interface.
  Existing 9119/9120 LAN and loopback listeners remained present and their LAN
  roots returned HTTP 302 as before. Both gateway services were active.
- Rollback playbook exit 0: `ok=12 changed=6 failed=0 unreachable=0 skipped=1`.
- Final read-back verified exact byte equality of config/environment files against
  baseline for all three profiles, no active `API_SERVER_KEY` entries, exact
  persisted firewall equality, and live firewall equality excluding packet counters.
  The verification script exited 0. Checking only the original LAN addresses would
  have missed the residual loopback listener.
- Reverted the uncommitted role defaults/firewall template to Git HEAD and moved
  the new rollout/recovery source out of the checkout. The published identity
  commit `be825f5c4c229d70722077b2f487fa02aac4a30f` remains untouched.

Generated key copies and sensitive recovery snapshots remain root-only on the
VM, **not configured as active profile credentials**. No chat/session data was
deleted, including the synthetic diagnostic API session. Do not reactivate these
keys in the replacement. Cleanup/retention is separate, explicitly scoped work.
The local scratch archive is temporary, not a durable recovery mechanism.

Rollback restored server baseline; it does not establish whether the phone's
`invalid_params` is resolved. Ask the user to retry only after confirming its URL.

## Phase 1 — identify and reproduce (read-only server work)

1. Obtain the exact iOS app name, TestFlight version/build, configured URL,
   authentication type, chosen profile, model/provider and selected folder.
   Screenshots/diagnostics must hide credentials. Never ask for passwords in chat.
2. Confirm installed gateway release/commit and compare compatibility against the
   matching mobile build, not just current public source or a video.
3. Verify existing Webapp public status/auth-provider metadata and private
   reachability on 9119/9120. Confirm these are gateway Webapp listeners, not a
   second standalone dashboard. Do not run migration/setup/install merely to inspect.
4. Keep the two connection fields distinct: API bearer URL/key versus Bot Mode
   backend URL/sign-in. Do not put 9119 into this build's primary API field.
   Preserve existing Conduit/Desktop connections and use the user's device UI
   or approved vault integration for any needed sign-in.
5. Retry one new chat on an existing valid workspace. Correlate the retry with
   bounded server diagnostics: RPC/route, status, error code, rejected field/detail
   and build. Do not dump headers, full bodies, unrelated chats or secrets.
6. Build a red-capable reproduction for the exact rejection. Determine whether it
   occurs at session.create, model/reasoning selection, workspace assignment or
   prompt submission. A successful unrelated REST probe is not a reproduction.

Gate: **Do not re-enable the API as though that fixes ordinary new-chat creation.**
The exact-build rejection is reproduced above. Preserve reported-working Bot
Chats as the regression baseline; test those separately from ordinary New Chat.
The API prerequisite may be restored only through the reviewed deployment scope,
without claiming the distinct new-chat bug is resolved.

## Phase 2 — review the smallest implementation

For this build the design has TWO planes: native app -> private API listener
(metadata and API-only turns), and native app -> existing authenticated Webapp
backend (Bot Mode turns/RPC). Preserve 9119 for Ritchie and 9120 for Cheryl.
After an approved implementation, separate API gateway entries can address
Ritchie/default, `/p/hwhl`, and Cheryl/default using distinct keys; the client
explicitly recognizes API `/p/<profile>` URLs. That is not the Webapp's profile
routing contract, and account isolation still needs verification.

Decision before deployment:
1. **Recommended: preserve working Bot Chats first.** Review the minimal private
   API prerequisite rollout, retaining existing Bot Mode backend/sign-in. Verify
   messages and continuation with Matty and Beatrice before changing their
   workflow. This does not fix ordinary New Chat or justify changing working
   backend credentials, upgrading, or disabling Bot Mode.
2. **Fix ordinary New Chat separately.** Obtain/test a compatible client build or
   prepare an upstream client fix covering create fields AND returned canonical
   snapshot shape. Regression-test resume, prompt, reasoning, stop and existing
   Bot Chats. A simple field rename is not proof of complete compatibility.
   No Hermes core patch, server downgrade, legacy backend launch or auth bypass
   is proposed.
3. **Optional diagnostic only:** a separate API-only connection with Bot Mode off
   can isolate the REST path, but loses features and is not the default repair
   or a replacement for reported-working Bot Chats.

Do not start standalone `hermes serve` merely because this client's older docs
recommend it; preserve the existing gateway-served backend and confirm its
compatible request shape. No plugins, push services or widget installations are
part of this connection repair.

Keep transport and application authentication separate:
- For LAN-only functional testing, preserve existing LAN exposure; HTTP is not
  encrypted, even with a password. Do not widen access or claim TLS.
- For routine encrypted/away-from-home use, review an existing supported private
  VPN/tunnel/TLS path first. Tailscale Serve is one possible design, not an
  assumption that this VM is enrolled or permission to install/enroll/configure it.
- Ask Ritchie to choose the private access scope and approve exact VPN/TLS,
  bind/public_url, DNS or firewall changes if any are needed. Never use Funnel,
  public port forwarding or an internet-facing listener implicitly.

If a server fix is necessary, prepare a narrowly scoped Ansible task/tag/playbook
only after identifying its real target. Preserve the existing shared account and
profile IDs. Avoid a full `site.yml`/family-role run. Reconcile stale control
inventory through the documented laptop-owned sync route before any implementation
that depends on rendering the account list. This VM must not improvise a sync or
rewrite another assistant's configuration as preparation.

Before deployment, record: exact files/settings/services, diff, syntax/tests,
expected disruption, recoverable snapshots, rollback commands and client acceptance
steps. Obtain approval for exact additional live changes. Respect live-session
restart guards; only interrupt if that blast radius is explicitly approved.

## Phase 3 — acceptance and rollout

Prove the complete workflow separately for each existing account/profile:

| Test | Required evidence |
|---|---|
| Sign-in | Correct server identity; unauthenticated access rejected; no credential changes |
| Discovery | Expected profiles visible, with account boundaries maintained |
| New chat | Session creation succeeds with the intended valid workspace |
| Message | Submit a harmless no-tools diagnostic and receive a real reply |
| Selection | Intended model/provider and reasoning option accepted, without silent fallback |
| Continuation | Send a second message, reconnect, and continue the same conversation |
| Multi-device | The corresponding browser/Desktop surface sees the same session/reply |
| Isolation | A credential/account cannot access a different account's private profile |
| Existing connections | Conduit and Desktop still sign in and exchange a message on 9119/9120 |
| Privacy | Only approved private path is reachable; encryption verified if selected |
| API exposure | Until deployment approval, 8642/8643 remain closed; after an approved API trial, only its explicitly scoped private listeners/keys exist and all-interface closure is verified on rollback |

Start with Ritchie's default profile, then Matty/hwhl, then Cheryl with the
appropriate user-controlled sign-in. If any gate fails, stop that rollout and
record the exact failure instead of expanding scope. Phone acceptance needs
Ritchie's device; server-only results cannot close it.

Reboot testing is not implicit authorization for a reboot. If not performed,
label reboot survival untested rather than claiming persistence was proven.
Publish final Ansible/runbook changes only with commit/push approval.

## Next decision needed

The build, repository, two connection addresses and prior working Bot Chat
behavior are now known; no further credentials are needed from Ritchie in chat.
Review the private API prerequisite rollout with Bot Mode preserved, test the
reported-working Matty/Beatrice chats first, and keep ordinary-new-chat repair
as a separate client compatibility item. No replacement server deployment has
started; the socket check after source inspection confirmed only 9119/9120,
not 8642/8643.
