---
name: palmetto-session-access
description: "Apply configurable optional Palmetto access, resource and artifact-readback boundaries for session access."
---

# Palmetto Session Access

## Existing-session access

Obtain the configured SSH host alias and control-socket setting from the user or deployment configuration; this skill supplies neither. Before a remote command or transfer, perform a noninteractive local master check using those settings. Reuse only a verified existing authenticated master; disable password prompts and creation of a new master. If no reusable session exists, stop and ask the user to establish it locally. Never initiate a password or multifactor login from an unattended agent.

A dead socket must not fall through to a fresh connection. Authentication, multifactor, permission, DNS and connection failures are stopping conditions, not invitations to retry repeatedly. Any sandbox-specific retry must reuse the existing session and follow the current host/user authorization policy. Resolve input/output paths and symlinks against explicitly configured roots; a path inside a permitted root grants no additional mutation authority.

## Configurable execution boundary

This optional profile contains site-use instructions only. Supply host, reusable-session settings, account, partition/QOS, executable/container, read roots, output root, caches, thread limits and resources through explicit current configuration. No user/account/host paths, historical results, native wrapper or credentials are bundled. Check the current site documentation and host policy before use.

Stage in a new authorized attempt directory; direct temporary files, package/JIT/plotting caches and container state there. Do not modify shared runtimes, scientific source inputs or a skills release. Run compute only inside an authorized allocation. Record input/output hashes, exact settings and actual warnings/errors. Check process exit, expected native artifacts, keyed identity/values and scientific scope independently. No install, paid service, weight download, new login, job submission or cancellation is authorized merely by reading this profile.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-session-access.md)
