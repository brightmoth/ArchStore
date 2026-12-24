# ArchStore Privileged-Code Review

## Scope

Review the following files before each release:

- `archstore-helper`
- `50-org.archstore.rules`
- `archstore-policy.polkit`
- `src/system/privileges.py`
- `src/core/application.py`
- `install.sh`

## Required review findings

### Helper execution

- The helper must run only as root.
- The helper accepts only `install`, `remove`, `upgrade`, `clean-cache`
  and `refresh`.
- Package names must match the package-name expression and must not begin
  with `-`.
- `--` must precede package names where supported.
- Critical package removal must remain denied.
- No free-form command or shell string is accepted.
- The helper must never delete `/var/lib/pacman/db.lck`.
- Pacman timeouts must not be used to kill an active transaction.

### Installation

- Official package operations require preview and confirmation.
- Conflicts and provider choices must not be silently confirmed.
- Full upgrade actions must use `pacman -Syu`.
- Database refresh must not be represented as a system upgrade.
- The helper must remain root-owned and installed outside the user's home.
- The Polkit rule must not accept modified helper paths or arbitrary programs.

### AUR builds

- AUR package names must be validated before cloning.
- The clone URL must use a package base from the AUR RPC or package data.
- The PKGBUILD must be displayed before `makepkg`.
- Cancelling PKGBUILD review must remove the temporary build directory.
- Build processes must run as the normal user, never as root.
- `makepkg --noconfirm` must not bypass package decisions.
- Build output and package-manager conflicts remain visible to the user.

### Logging

- Logs must redact passwords, tokens and credentials.
- Pacman and build output must not store authentication prompts or secrets.
- Database history must remain limited to operation metadata and safe output.

## Verification checklist

- [ ] Independent review by a Linux/Arch package-management reviewer.
- [ ] Clean Arch VM install.
- [ ] Authentication accepted.
- [ ] Authentication cancelled.
- [ ] Invalid package name rejected.
- [ ] Critical package removal denied.
- [ ] Pacman lock detected and preserved.
- [ ] Install preview and confirmation.
- [ ] Removal preview and confirmation.
- [ ] Full system upgrade only.
- [ ] AUR clone, PKGBUILD review and cancellation.
- [ ] AUR build accepted and rejected.
- [ ] Cache cleanup without touching the whole cache silently.

## Limitations

Reviewing source here is not equivalent to an independent security audit.
Privileged behavior requires testing in a disposable Arch environment.
