# TODO

## maintenance.yml: `--tags <service>` silently skips most updates

Most entries in `ansible/maintenance.yml` use a plain `include_tasks:`. With a dynamic
include, a play's `tags:` apply only to the include itself, not to the tasks inside it.
So `maintenance.yml --tags <service>` includes the service's `update.yml`, skips every
task in it, and still reports success. Only full, untagged runs update those services.

Fix each entry the way `nextcloud`, `pihole-exporter` and (since 2026-12-18) `azuracast`
already do:

```yaml
- name: "Update <Service>"
  include_tasks:
    file: roles/<service>/tasks/update.yml
    apply:
      tags:
        - <service>
  tags:
    - <service>
```

(`import_tasks:` would also work, as `teslamate` does, but it doesn't mix well with
`when:` on the include, so prefer `apply:`.)

Find the remaining entries with:

```bash
grep -n -A1 'include_tasks: roles/' ansible/maintenance.yml
```

Check afterwards: `./bin/ansible-playbook.sh maintenance.yml --tags <service> --list-tasks`
should list the tasks from the service's `update.yml`, not just the include.

Also worth reconsidering: `ignore_errors: true` in the `update.yml` files makes a failed
pull look like a green run with only a "Skipped ... update" debug message.

## Write `sop/break-glass-wireguard.md` (Tailscale migration)

Added 2026-12-20. Ritchie writes it with Beatrice and Matty. It isn't needed yet, but it
**must exist before the cutover**: it's written during Phase 7 of
[docs/tailscale-migration-plan.md](docs/tailscale-migration-plan.md), and Phase 8's entry
criteria require it.

Once Tailscale replaces wg-easy, the router's `51820/udp` forward stays off. wg-easy stays
on edge as Ritchie's break-glass. When Tailscale can't connect from outside, Ritchie asks
Beatrice (or Matty) over Matrix to switch the forward on, and later off again. The router
login comes from Beatrice's Vaultwarden.

What the SOP must cover is listed in the plan, Phase 9, step 5:
- only `@ritchie` can trigger it, and requests that arrive any other way are refused;
- only that one forward may be changed;
- where the router credential lives;
- the forward closes automatically after a set time unless Ritchie extends it;
- proof that it's closed;
- a log of each use;
- it doesn't cover a pve1 outage.

Before writing it, answer Q1 in the plan: how the router's forwards can be changed (web
admin, API or command line), and whether a limited account is possible.

Done when the SOP exists, the router credential is in Vaultwarden, and Beatrice has done
one close-and-reopen dry run of the forward from the LAN.
