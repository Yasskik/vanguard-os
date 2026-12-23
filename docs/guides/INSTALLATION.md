# Installation, maintenance and recovery

[Documentation home](../../README.md) · [Release status](RELEASE_STATUS.md)

## 1. Supported candidate and requirements

VANGUARD OS 0.10.0rc1 is an owner-review build for x86-64 desktop Linux, targeting Omarchy/Arch. Its preflight checks CPython 3.11–3.15, x86-64 and glibc >= 2.34. Debian 13 / CPython 3.13 is the historical verification platform. A working graphical session and Qt's native library prerequisites are required. No Android, Windows or ARM build is supplied. Reserve at least 1,500 MiB free before install, plus space for retained versions, research documents and backups. Actual laptop memory/performance and real Wayland behavior remain separate checks.

The original privately delivered archive is about 265 MB (decimal); its expected hash is stored in [archive.sha256](../../packaging/offline-candidate/archive.sha256). Source Git checkout alone does not include that complete archive, the third-party wheels or their extracted notices.

## 2. First installation

1. Obtain the archive and checksum through the trusted owner delivery channel. Do not fetch a similarly named third-party archive.
2. In the directory containing both files, run:

   ```bash
   sha256sum -c VANGUARD-OS-0.10.0rc1-linux-x86_64.sha256
   ```

   If the checksum file is named differently, run `sha256sum VANGUARD-OS-0.10.0rc1-linux-x86_64.tar.gz` and manually compare against the expected 64-character hash. Stop on any mismatch.
3. Extract into a fresh user-owned directory.

   ```bash
   tar -xzf VANGUARD-OS-0.10.0rc1-linux-x86_64.tar.gz
   cd VANGUARD-OS-0.10.0rc1-linux-x86_64
   bash preflight.sh
   bash verify.sh
   bash install.sh
   ```

4. Install uses the local wheelhouse, hashes and bootstrap wheel, creating an isolated per-version virtual environment without system package changes. It activates the candidate only after disposable synthetic smoke succeeds.
5. Launch `~/.local/bin/vanguard-os` or select VANGUARD OS in the application launcher. Do not use sudo. In the app, choose Demo first to establish that the workstation is responsive.

The verifier rejects incomplete, extra or changed files, symlinks, malformed manifests and mismatched versions. Do not edit the extracted package if verification is required. Hashes detect differences from the trusted artifact; they are not digital signatures.

## 3. Local file locations

| Location | Role |
| --- | --- |
| `~/.local/bin/vanguard-os` | Managed launcher |
| `~/.local/opt/vanguard-os/` | Installer state and retained releases |
| `~/.local/opt/vanguard-os/releases/` | Isolated app files and environments |
| `$XDG_DATA_HOME/vanguard-os` or `~/.local/share/vanguard-os` | Data root |
| `$XDG_CONFIG_HOME/vanguard-os` or `~/.config/vanguard-os` | Settings |
| `workspaces/demo/` under data root | Fictional demonstration database and attachments |
| `workspaces/real/` under data root | Actual research |
| `backups/` under data root | Local snapshots |
| `workspace.sqlite`, `documents/`, `reports/` inside each workspace | Database and managed local assets |

Use `--data-dir /absolute/path` or `VANGUARD_DATA_DIR` to open a separate data root. A different root is not the same as moving the active database. Keep install and data directories separate. SQLite, attachments and backups are not encrypted by the app; protect them at device/storage level.

## 4. Routine maintenance

In **Settings & Data** select the active workspace, check health and create a local backup. Use **Back up to folder / USB** to place a second copy on independently protected storage. Automatic daily backups are opt-in and run at startup; there is no auto-pruning. Monitor disk usage manually. Keep the original archive and checksum in a separate location so the software can be reinstalled offline.

The candidate scripts are managed separately from the older developer `packaging/install.sh` (which copies an already installed local venv). Avoid mixing these installation layouts.

## 5. Backup and restore

- Close unrelated writers, create the backup from the app and check completion. Do not rely on copying only a live SQLite file; managed evidence may be separate.
- Keep the entire backup folder, including its manifest and database/attachments.
- For recovery, choose **Verify backup and recover into new folder**. Select the specific backup folder containing `manifest.json`, then an empty new destination. Review the integrity and recovery summary.
- The app verifies/stages into a standalone root and supplies an invocation for it. Current data is not overwritten. Use that command, inspect the recovered company/portfolio and verify reports before making it your working root.
- A schema mismatch, corrupt manifest or missing attachment is a reason to stop, not bypass checks. Retain the original and the last known good backup.

## 6. Repair, update, rollback and uninstall

After verifying the archive, rerun `bash install.sh` for repair. Reinstallation makes a fresh app copy; data stays in its independent location. If a rolling system Python update breaks the environment, reinstall a verified compatible candidate.

`bash rollback.sh` selects an earlier retained verified app release only when compatible with the same schema; it does not revert research data. **Never open a schema 12 workspace with a source build that only supports schema 10.** Use a verified pre-upgrade backup in a separate root instead.

`bash uninstall.sh` deactivates the installation and removes owned launcher and desktop entry. It retains app files and research data. Only independently confirmed, no-longer-needed application files under the managed install directory may be manually removed after backups. Do not delete the data root as part of uninstall.

If an unrelated launcher already exists, the installer refuses to overwrite it. Inspect the conflicting file and move it only if you know it is safe; don't bypass ownership checks.

## 7. Diagnose without exposing private data

For the owner test, disable networks and use a real Wayland session:

```bash
~/.local/bin/vanguard-os --workspace demo --smoke --report /tmp/vanguard-device-smoke.json
```

Review the report locally before sharing it. The CLI diagnostic command is:

```bash
~/.local/bin/vanguard-os diagnose --workspace demo
```

It may print local workspace paths and identifiers. Prefer the app's metadata-only diagnostic export for support, inspect it first and never upload statements, backup directories or actual portfolio transactions to a public issue.

| Problem | First check |
| --- | --- |
| Preflight failed | Architecture, system Python, glibc; use supported environment |
| Verification mismatch | Freshly extract trusted archive and recheck original SHA-256 |
| Not enough space | Check disk capacity; retain research and backups |
| Qt cannot open display | Use normal graphical Wayland/X11 session; confirm system graphical libs |
| Older DB rejected | Use current app or pre-upgrade backup in a different data root |
| No current quotes | By design: enter sourced market observations manually |
| Empty Actual workspace | Expected; add your own issuer and evidence |
| Missing result | Inspect source linkage, period, denominator and required assumptions |

See the archived [original installer README](../../packaging/offline-candidate/README.md) for precise candidate wording.
