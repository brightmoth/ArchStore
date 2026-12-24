# Security Policy

## Reporting vulnerabilities

Do not publish a security vulnerability before it has been assessed and a fix
is available. Report vulnerabilities privately to the project maintainer
through the security contact listed on the ArchStore repository.

Include:

- Affected version and platform.
- Reproduction steps.
- Expected and actual behavior.
- Relevant logs without credentials or sensitive system data.

## Security requirements

- ArchStore must never run as root.
- Package operations use Polkit or a visible terminal for AUR commands.
- Subprocess calls use argument lists and never execute a shell string.
- Package names and command arguments are validated.
- Every privileged or destructive operation requires confirmation.
- Pacman database locks are reported and never deleted.
- Partial system upgrades are not offered.
- AUR packages are community-maintained and remain user-controlled.
- External links are limited to HTTP/HTTPS URLs.
- Logs must not record passwords or authentication secrets.

## Privileged code

Before implementing or changing a privileged helper, it must be reviewed as
security-sensitive code. A helper should be root-owned, system-wide and accept
only allow-listed actions. A normal user must not be able to replace or modify
the executed helper.
