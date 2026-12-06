---
name: palmetto-session-access
description: "Verify and reuse an existing authenticated SSH ControlMaster session for Clemson Palmetto without initiating unattended password or MFA logins."
---

# Palmetto Session Access

## Noninteractive ControlMaster Check

Obtain the SSH host alias (`<host-alias>`) and control-socket path (`<control-socket>`) from explicit user or deployment configuration. Before every remote command or file transfer, verify that an authenticated SSH master is already running:

```sh
# 1. Check preferred control socket (never prompt or open a new login)
ssh -S <control-socket> -o BatchMode=yes -o NumberOfPasswordPrompts=0 -O check <host-alias>

# 2. Read-only health check reusing the verified master (cannot fall through)
ssh -S <control-socket> -o BatchMode=yes -o NumberOfPasswordPrompts=0 \
  -o ControlMaster=no -o ProxyCommand=/usr/bin/false <host-alias> hostname

# 3. Authorized SCP transfer reusing the same verified socket
scp -o BatchMode=yes -o NumberOfPasswordPrompts=0 \
  -o ControlMaster=no -o ProxyCommand=/usr/bin/false \
  -o ControlPath=<control-socket> <local-file> <host-alias>:<remote-dest>
```

If a configured default socket is used instead of an explicit `-S` path, run the same `-O check` and reuse flags without `-S` / `ControlPath`.

## Boundary and Stopping Rules

| Observed condition | Required action |
| --- | --- |
| `Master running` | Proceed only with read-only checks or explicitly authorized actions |
| Missing/inactive socket | Stop and ask the user to run `ssh <host-alias>` locally and complete Duo/MFA |
| Sandbox `Control socket connect: Operation not permitted` | Retry once through the host's approved local-execution path if policy permits |
| Auth, Duo, DNS, permission, or repeated socket failure | Stop immediately and report the exact error; never start a fresh login or ask for credentials |
| Command timeout during submission/write | Do not blindly retry; inspect the remote intent/receipt and scheduler state first |

## Path and Authorization Discipline

- Resolve all remote input/output paths and symlinks against explicitly configured readable and writable roots; read access to a directory never implies write or deletion authority.
- Keep long scientific or server processes inside Slurm allocations rather than tied to a blocking SSH command.
- Keep read-only checks (`squeue`, `sacct`, log inspection) distinct from state-changing actions (`sbatch`, `scancel`, file edits, package installs), which require explicit authorization.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-session-access.md)
