# TrueOS VPS Migration Handover

> Snapshot migration for future agents. This document intentionally contains **no SSH password/token**. The SSH identity was supplied out-of-band by the user and must never be committed to a public repository.

## 1. Project and migration target

- Local workspace:
  `C:\Users\RealTrueHieu\.gemini\antigravity\scratch\trueedu-os`
- Project: TrueOS v1.0, Deepin OS 23.1 Community base, DDE.
- Intended VPS destination:
  - Workspace: `/home/daytona/trueos-migration/workspace/trueedu-os`
  - Build artifacts: `/home/daytona/trueos-migration/artifacts`
- VPS facts verified before migration:
  - Host: `ssh.app.daytona.io`
  - User: the SSH user supplied by the user; do not copy it into source files.
  - OS: Linux x86_64, kernel 6.8.
  - Home filesystem: about 10 GB total, approximately 10 GB free at inspection time.
- The workspace is a Git repository. Current source includes the complete `.git` history and Rust `target/` directory.

## 2. Current Git state

Latest committed history before migration:

```text
f515145 fix(iso): make the TrueOS wallpaper actually become the desktop background
85f35f4 fix(iso): match the webkit typelib ABI and add its missing dependencies
 a59f71d fix(iso): autologin, wallpaper default, and the correct webkit typelib version
63aeddc fix(iso): remove the apostrophe that actually broke the build
7c2fc04 fix(iso): repair the chroot quoting that broke the last build
708afb8 fix(iso): make the wallpaper and study tools actually appear on the live desktop
```

At the time of this handover, the working tree intentionally contains additional, not-yet-committed changes in `iso-builder/build_deepin_iso.sh` and this handover documentation. Always run:

```bash
git status --short
git diff --stat
git log --oneline -8
```

Do not assume that the most recent released ISO contains the latest working-tree fixes.

### Current local working-tree delta at migration time

The local workspace currently has an uncommitted `iso-builder/build_deepin_iso.sh` change. It contains the latest DDE investigation and is **newer than commit `f515145`**. In particular it attempts to:

- seed the authoritative Deepin dconfig JSON (`/usr/share/dsg/configs/org.deepin.dde.appearance/org.deepin.dde.appearance.json`);
- compile a late `99_trueos-wallpaper.gschema.override`;
- install the missing WebKit2/Soup/JavaScriptCore typelibs directly from the Debian pool;
- copy the bundled `iso-builder/assets/trueos-browser.py` into the image;
- synchronize desktop icons into `/home/hocsinh/Desktop` and `/home/giaovien/Desktop`;
- set LightDM `autologin-user=hocsinh`.

This delta has not yet been represented by a successful CI ISO at the time of migration. Preserve it and inspect it before committing.

## 3. What was verified successfully

### Web Store / desktop preview

- `python3 edu-store-web/server.py --check` passes with HTTP 200 on all self-check endpoints.
- Inline desktop-shell JavaScript parses with `node --check`.
- Rust workspace tests passed: 21 tests, 0 failures.
- The web preview was tested at 1280x720 and 1024x600.
- Store iframe/window layout was fixed:
  - `.window` has a definite responsive height.
  - `.win-body` has `min-height: 0`.
  - Store cart footer wraps and remains horizontal instead of collapsing into a blob.
- The web preview now has a working scientific calculator:
  - tokenizer + shunting-yard evaluator, no JavaScript `eval()`;
  - DEG/RAD, `sin`, `cos`, `tan`, `log`, `ln`, `sqrt`, powers, memory and history;
  - live browser checks: `2+3*4=14`, `sin(30 DEG)=0.5`, `2^10=1024`.

### QEMU/noVNC path

- Windows QEMU and noVNC launcher were hardened and syntax-checked.
- Required ports:
  - VNC: `5900`
  - noVNC: `6080`
  - guest TrueOS Store forward: `8091 -> guest:8090`
- QEMU was successfully started with `-vga vmware` and noVNC connected.
- The running guest Store returned:
  - `/api/catalog`: HTTP 200, 16 apps;
  - `/`: HTTP 200;
  - `/desktop`: HTTP 200;
  - `/trueos-wallpaper.jpg`: HTTP 200;
  - `/styles/store.css`: HTTP 200.

## 4. Important discovery: the previous ISO was not final

A real VM probe was run through the guest's `/api/ide/run` endpoint. It found:

- `/usr/share/backgrounds/deepin/desktop.jpg` exists and is the correct TrueOS JPEG (MD5 `63321af4964cf6c2df788f94e046a9c7`, 243,681 bytes).
- `/etc/skel/Desktop` contains the TrueOS icons, but the live user's `/home/hocsinh/Desktop` originally contained only `deepin-installer.desktop`. The build now synchronizes skel icons into every created home after user creation.
- `deepin-calculator` exists at `/usr/bin/deepin-calculator`.
- LibreOffice exists at `/usr/bin/libreoffice`.
- Python 3.12 and GTK3/PyGObject exist.
- No browser executable existed in the previous ISO.
- `libwebkit2gtk-4.1.so.0.16.5` existed, but the WebKit2 GI typelib and its Soup/JavaScriptCore typelibs were missing.
- Deepin's `lastore` hook breaks `apt-get update` inside a chroot. Therefore the package-manager installation block cannot be the primary browser solution.
- DDE 23 does not use only GSettings for wallpaper. `dde-shell` invokes `org.deepin.dde.Appearance1`, and the authoritative DDE config is dconfig JSON:
  `/usr/share/dsg/configs/org.deepin.dde.appearance/org.deepin.dde.appearance.json`.
- The authoritative dconfig key is `Background_Uris`; the real DDE schema also has `Wallpaper_Uris`.
- The Deepin schema override file `90_deepin_base.gschema.override` can overwrite earlier overrides. A TrueOS override must use a late prefix such as `99_trueos-wallpaper.gschema.override`.
- The relocatable GNOME wrapper schema is not overridden by a path section in the same way as Deepin's own override; match the schema ID used by Deepin's override when necessary.

## 5. Current intended fix direction

The robust strategy is **not** to rely on apt inside the Deepin rootfs.

### Browser

The base image already has GTK3/PyGObject and WebKit shared libraries. The project now ships:

```text
iso-builder/assets/trueos-browser.py
```

The build copies it to:

```text
/opt/trueos/bin/trueos-browser.py
```

`/usr/local/bin/trueos-browser` must prefer that bundled browser before probing package-installed browsers.

The bundled script requires these runtime files:

```text
/usr/lib/x86_64-linux-gnu/libwebkit2gtk-4.1.so.0
/usr/lib/x86_64-linux-gnu/girepository-1.0/WebKit2-4.1.typelib
/usr/lib/x86_64-linux-gnu/girepository-1.0/Soup-3.0.typelib
/usr/lib/x86_64-linux-gnu/girepository-1.0/JavaScriptCore-4.1.typelib
```

The image's WebKit ABI is 2.46.x (`libwebkit2gtk-4.1-0 2.46.3-1`), so typelibs must come from the matching 2.46 Debian pool build, not 2.50/2.52. The package names are:

```text
gir1.2-webkit2-4.1
gir1.2-soup-3.0
gir1.2-javascriptcoregtk-4.1
```

The build script should fetch/extract those `.typelib` files directly if they are absent. Do not silently claim the browser is installed if the import fails.

### Wallpaper

The DDE source of truth should be seeded before any user session starts:

```text
/usr/share/dsg/configs/org.deepin.dde.appearance/org.deepin.dde.appearance.json
```

Set:

```json
"Background_Uris": { "value": ["file:///usr/share/backgrounds/deepin/desktop.jpg"] }
"Wallpaper_Uris":  { "value": "file:///usr/share/backgrounds/deepin/desktop.jpg" }
```

Also keep the TrueOS JPEG at all fallback paths:

```text
/usr/share/backgrounds/deepin/desktop.jpg
/usr/share/backgrounds/default_background.jpg
/usr/share/wallpapers/deepin/desktop.jpg
```

When copying over Deepin targets, always unlink a symlink first. `cp` otherwise fails with `not writing through dangling symlink`, or follows a live symlink and overwrites an unintended target.

For schema fallback, use a late filename:

```text
/usr/share/glib-2.0/schemas/99_trueos-wallpaper.gschema.override
```

Then run:

```bash
glib-compile-schemas /usr/share/glib-2.0/schemas
```

Do not rely on `gsettings set` inside a chroot: there is no user D-Bus session there. At runtime, the user autostart hook may set the session value, but dconfig/schema defaults must already be correct.

### Desktop icons

DDE renders the logged-in user's home Desktop, not `/etc/skel/Desktop`. The build must:

1. create/copy all TrueOS `.desktop` files into `/etc/skel/Desktop`;
2. create users only after the skeleton is populated; and/or
3. explicitly synchronize `/etc/skel/Desktop/*` into `/home/hocsinh/Desktop` and `/home/giaovien/Desktop` after user creation;
4. preserve ownership with `chown`.

Expected icons include:

```text
TrueOS-Store.desktop
TrueCode-IDE.desktop
Focus-Guard.desktop
Trinh_Duyet_Web.desktop
May_Tinh_Khoa_Hoc.desktop
LibreOffice-Writer.desktop
LibreOffice-Math.desktop
Geany.desktop or equivalent
Gperiodic.desktop when installed
```

## 6. Build failure history and lessons

1. **Dangling wallpaper symlink:**
   `default_background.jpg` was a symlink; plain `cp` aborted under `set -e`.
   Fix: `rm -f` the destination symlink before copying.

2. **Locale symlink loop:**
   `/etc/default/locale` and `/etc/locale.conf` were linked in the Deepin image. Copying one over the other either reported “are the same file” or left a dangling link.
   Fix: remove both targets and write both as real files.

3. **HTTP/2 download reset:**
   The 5.5GB base ISO download failed with curl exit 92 at 37%.
   Fix: force HTTP/1.1, `--continue-at -`, retry-all-errors, outer retry loop, and size check.

4. **Apostrophe inside a chroot single-quoted string:**
   A comment containing `Deepin's` was inside `chroot /bin/sh -c '...'`, which closed the outer string and caused `unexpected EOF while looking for matching \`\'\``.
   Rule: no literal apostrophes anywhere inside a `chroot ... -c '...'` body, including comments.

5. **DDE wallpaper misconception:**
   Setting `background-uris`/`picture-uri` with GSettings was not sufficient. DDE 23 uses dconfig and `dde-shell`/Appearance1. Inspect the dconfig JSON and shell log before changing another key.

## 7. Recommended VPS continuation

After migration:

```bash
export PATH="$HOME/.local/bin:/usr/local/share/nvm/current/bin:$PATH"
cd /home/daytona/trueos-migration/workspace/trueedu-os

# Basic checks
python3 edu-store-web/server.py --check
node --check edu-store-web/public/store.js
cargo test --workspace
bash -n iso-builder/build_deepin_iso.sh

# Inspect uncommitted work before touching it
git status --short
git diff -- iso-builder/build_deepin_iso.sh
```

Remote tool versions verified during migration:

```text
gh      2.46.0
claude  2.1.341
agy     1.5.27
git    2.47.3
python  3.14.10
node    v24.22.1 (under /usr/local/share/nvm/current/bin)
npm     11.19.1 (under /usr/local/share/nvm/current/bin)
```

`cargo`, Docker/Podman, xorriso, mksquashfs and QEMU were not installed/verified on the VPS during migration. Do not claim a Linux ISO rebuild is ready until those prerequisites are checked.

For Linux build work, prefer the existing GitHub Actions workflow or a privileged Debian/Ubuntu build container. The Windows launcher `iso-builder/scripts/start_novnc_vm.ps1` is host-specific and should not be used verbatim on the Linux VPS.

For a new build, do not download the release parts until GitHub Actions reports all of these steps successful:

```text
Remaster Deepin OS 23.1 into TrueOS v1.0 Live ISO
Verify ISO output, split parts, and SHA-256
Publish TrueOS v1.0 ISO parts to GitHub Release v1.0.0-trueos
```

## 8. Artifacts and verification

The latest locally verified intermediate ISO before the final dconfig/browser work was:

```text
D:\TrueEdu-ISO\TrueOS-v4.iso
```

Its SHA256 was verified locally as:

```text
8110a6deb926276fd5ce1fdb2c95cc3fd3fdc1c4d6aab83a520b78a6da703f1d
```

It booted under QEMU/noVNC and served the Store from inside the guest. It is **not the final wallpaper/browser build**; do not treat it as release-final.

The public release is re-uploaded by each successful workflow run under the same tag. Always download the `.sha256` file and compare the assembled ISO hash before booting.

At migration time, the most recent successful release run was `48068226711` and its ISO was the v4 snapshot above. Later working-tree fixes are intentionally not yet represented by that ISO.

## 8.1 Antigravity CLI on the Linux Sandbox

The local Windows CLI was verified as:

```text
agy 1.5.27
```

The official Linux distribution path was verified from `https://antigravity.google/cli/install.sh` and its SHA-512 manifest. It was installed on the VPS manually from the official Linux amd64 tarball after the VPS installer endpoint reset the connection:

```text
/home/daytona/.local/bin/agy 1.5.27
```

The installer was verified with the official manifest SHA-512 before transfer. Do **not** install an unrelated third-party npm package named `antigravity` and call it the official CLI.

Safe remote usage after SSH:

```bash
export PATH="$HOME/.local/bin:/usr/local/share/nvm/current/bin:$PATH"
cd /home/daytona/trueos-migration/workspace/trueedu-os
agy --version
agy --print --mode plan --sandbox "Inspect only; do not modify files."
```

Avoid a bare interactive `agy --resume`; use an explicit conversation ID plus `--print --mode plan --sandbox` when resuming.

## 8.2 Migration execution status

The migration target is:

```text
/home/daytona/trueos-migration/workspace/trueedu-os
/home/daytona/trueos-migration/artifacts/TrueOS-v4.iso
```

Verified before the final tool installation pass:

- Remote workspace source + `.git` + `target/`: approximately 629 MiB.
- Remote ISO snapshot: `5,549,064,192` bytes.
- Local ISO v4 SHA256: `8110a6deb926276fd5ce1fdb2c95cc3fd3fdc1c4d6aab83a520b78a6da703f1d`.
- Remote artifact storage has a 10 GiB quota; do not keep multiple full ISO copies or duplicate build trees.
- The local working tree contains an uncommitted `iso-builder/build_deepin_iso.sh` dconfig/browser fix newer than the v4 ISO. The remote workspace preserves that uncommitted source state; rebuild it before treating the migration as final.

### Official tools to install on the VPS

The VPS is Debian 13 with passwordless sudo. Install only official sources:

```bash
sudo apt-get update
sudo apt-get install -y gh

# Claude Code official native installer; do not use a lookalike npm package.
curl -fsSL https://claude.ai/install.sh | bash

# Antigravity official Linux installer; supports Linux amd64/arm64 and verifies SHA-512 manifests.
curl -fsSL https://antigravity.google/cli/install.sh | bash

hash -r
gh --version
claude --version
agy --version
```

Do not place tokens, API keys, OAuth refresh tokens, or SSH private keys in this workspace or in this document. Authenticate each CLI interactively or through the approved environment secret store after installation.

Parts are zero-padded and currently split into three files:

```text
TrueOS-v1.0-amd64.iso.part.00
TrueOS-v1.0-amd64.iso.part.01
TrueOS-v1.0-amd64.iso.part.02
```

On Windows, binary concatenation must run through `cmd.exe`, not PowerShell's `Copy-Item` alias:

```cmd
copy /b part.00+part.01+part.02 TrueOS-v1.0-amd64.iso
```

## 9. Build-path distinction

There are two Linux/ISO build paths in this repository:

1. **Canonical Deepin remaster path:** `iso-builder/build_deepin_iso.sh`
   - This is the workflow path used by `.github/workflows/build-trueedu-iso.yml`.
   - It copies `iso-builder/assets/trueos-browser.py` to `/opt/trueos/bin/trueos-browser.py`.
   - It carries the current symlink-safe wallpaper, dconfig, autologin, icon-sync, WebKit typelib and chroot cleanup logic.
2. **Separate legacy/container path:** `iso-builder/build_in_container.sh`
   - This is not the same implementation.
   - It does not copy the bundled Python WebKit browser in the same way; it relies on its own package/live-build logic.
   - Do not use it as evidence that the canonical Deepin remaster includes the browser.

Future agents must identify which path they are changing before running a build or interpreting an ISO result. The release workflow calls `build_deepin_iso.sh` inside a privileged Debian container.

## 10. Antigravity and Copilot coordination

Antigravity CLI conversation used for frontend work:

```text
agy --resume c2b3b23a-ec48-4117-92ae-97eeb932d9a8
```

Antigravity successfully implemented and independently tested the scientific calculator and Store/frontend behavior. GitHub Copilot CLI was attempted but blocked by organization policy (`Access denied by policy settings`); do not waste time retrying unless policy changes.

## 10. Migration safety notes

- Never copy SSH credentials or tokens into this repository or this Markdown file.
- The local `HANDOVER.md`, `PLAN-3AI.md`, and this file are operator notes; inspect before committing.
- The current working tree may contain uncommitted build fixes newer than the last public release.
- Before deleting any ISO or workspace data, verify the remote copy and SHA256 first.
- A live-session change disappears after reboot unless it is baked into SquashFS or persisted on a real installed disk.
