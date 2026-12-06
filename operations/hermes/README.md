# Matty: self-maintained Hermes identity

## Canonical source and ownership

Matty alone maintains `operations/hermes/SOUL.md` in `rsmacapinlac/hwhl`.
It is the complete identity/bootstrap contract for local Hermes profile `hwhl`,
bot ID `@hwhl`. No GwenBot or Nora repository is an identity source or deployment
prerequisite. Identity ownership is independent of the infrastructure owner:
Ritchie remains the approver, and the Linux account remains `ritchie`.

The initial source was minimally migrated from
`/home/ritchie/.hermes/profiles/hwhl/SOUL.md`. Existing infrastructure access,
approval, privacy, recovery and delegated-reporting boundaries remain in force.
Naming this source does not grant commit, push, deployment or credential authority.

## Deployment and overwrite boundaries

Runtime destination on the assistants VM:
`/home/ritchie/.hermes/profiles/hwhl/SOUL.md`.
Do not install it at `/home/ritchie/.hermes/SOUL.md`: that is Nora's default
profile. Do not modify her identity, configuration or credentials.

Repository inspection found:
- `ansible/roles/hermes-family/tasks/assistant.yml:336–370` installs account-level
  personas/bootstrap files at `{{ _home }}/.hermes/SOUL.md`, not the `hwhl` profile.
  Do not repoint that task or Nora's `bot_repo` at this identity.
- `ansible/roles/hermes-family/tasks/control.yml:2–7` explicitly leaves Hermes
  profile setup to post-playbook steps. No role deployment change is required.
- `docs/family-assistants-plan.md` documents manual profile setup. Its source is
  now this directory; do not reinstall an old copy from GwenBot.
- The control-machine sync helper does not sync the runtime profile directory.
  Git carries this canonical source; the working-file sync is not deployment.

Before any separately authorized runtime sync, inspect the exact destination
for local drift, preserve its previous contents in profile-local scratch, review
the source diff, and copy only this SOUL file. Verify byte equality and preserved
profile/account IDs. Do not restart gateways, change configuration, or create a
startup service implicitly. Confirm how the active session reloads persona text;
a file copy alone does not prove that a running conversation adopted it.
Rollback is restoring that saved runtime file, without touching Nora's profile.

## Current change scope

This migration prepares repository source and documentation only. Runtime SOUL
sync and persona reload are not performed. The deploy key for this checkout is
read-only; hand off a reviewable patch to Ritchie rather than changing credentials
or attempting publication. Matty remains the identity maintainer; an authorized
repository transport/reviewer does not become its identity owner.
