# VANGUARD OS 0.10.0rc1 — private review candidate

For your x86-64 Omarchy/Arch Linux desktop, with system CPython 3.11–3.15 and glibc >= 2.34. Only CPython 3.13 on the Debian build host was exercised here. Real Omarchy Wayland/hardware acceptance remains to be done. Standard Linux graphical library prerequisites must be present. No root, system upgrades, account, internet or installed pip required. The bundle includes the exact pinned wheels and a separately pinned pip bootstrap.

## First install (disconnected)
1. Compare SHA-256 of archive with the independently supplied value: `sha256sum VANGUARD-OS-0.10.0rc1-linux-x86_64.tar.gz`.
2. Extract into a fresh user-owned directory (not over any existing files). Open a terminal in the extracted VANGUARD folder. Run `bash preflight.sh`, then `bash verify.sh`, then `bash install.sh`. With a normal Linux user home and system Python, the installer stages the complete app, runs a disposable headless synthetic smoke, and activates only after it succeeds.
3. Launch with `~/.local/bin/vanguard-os`, or search applications for VANGUARD OS. No need to install Python packages manually. Launch in a real Wayland session for target validation. Do not use sudo.
4. Choose Demo to try every module. Actual mode starts empty. No market data is fetched; sources/prices/access/taxes/FX are entered manually.

The installed app lives under ~/.local/opt/vanguard-os/releases; financial data defaults to ~/.local/share/vanguard-os (or XDG_DATA_HOME), settings ~/.config/vanguard-os (or XDG_CONFIG_HOME). Keep at least 1,500 MiB free before install, plus space for your own data/backups and retained copies. A rolling Python/system update may require reinstall from the bundle. Installer refuses unrelated pre-existing launcher files; inspect/move them yourself if appropriate, do not delete research data.

## Repair, rollback, uninstall
Run the verified install script again to install a fresh copy; the previous same-schema release is retained and current data is untouched. `bash rollback.sh` selects the preceding verified same-schema install. Do not attempt to open a newer database with older incompatible source. `bash uninstall.sh` deactivates the app and removes its owned launcher and desktop entry, retaining application files and all research data for safety. It does NOT free the full installed size; after separately backing up and confirming you no longer need retained app versions, you may manually remove only ~/.local/opt/vanguard-os. Never remove the XDG research directory to uninstall. Re-run the installer if system Python changes.

## Recover
Settings & Data → create local snapshot or select a removable-drive destination. Choose the specific backup folder containing manifest.json when recovering; the app verifies database/attachments into a fresh data root and gives a command to open it. Active data is never overwritten. The copied command launches the separate recovered root. Automatic daily backup is opt-in and runs at app startup; retention/pruning is manual (monitor space). Plain SQLite and backup files are not encrypted; use your device storage protections and a safe external drive.

## Owner target acceptance
With networks disabled, run `~/.local/bin/vanguard-os --workspace demo --smoke --report /tmp/vanguard-device-smoke.json` in your ordinary Wayland session (not offscreen). Review the generated report before sharing. Open a normal demo session, verify keyboard navigation at laptop resolution, charts, corporate/bank/credit, macro, portfolio, research, Academy, Formula Inspector, Opportunity Desk, Settings and backup/recover. Test a real DSE document locally only after checking release limitations. Do not send private statements or portfolio databases. Confirm actual device performance separately.

## Scope / limitations
Private review only; not a certified investment system, no automated recommendations, no public redistribution authorized, no live feeds, no remote access. Inspector coverage is broad but not every legacy calculation; historical opportunity backtesting and advanced risk analytics are not implemented. English UI; full Arabic glossary/RTL/new XLSX exports deferred. Independent financial/security review, full target hardware benchmarks and release acceptance remain open. See SECURITY_AND_LICENSES.md. AI-assisted development, with synthetic fixtures and automated regression; not independently certified.
