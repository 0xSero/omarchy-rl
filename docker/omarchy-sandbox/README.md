# omarchy-sandbox:4.6

Reproducible, digest-pinned Arch Linux base with Omarchy **4.6.0-1** for `omarchy-rl`.

## Pinned inputs

- Base: `archlinux@sha256:41533ff3bb032b592d715e3b9cb77853bb2135778af096eb618cec6e80eac08c`
- Arch repos: `https://archive.archlinux.org/repos/2026/12/04/$repo/os/$arch`
  (`hyprgraphics 0.7.0-1` matches Omarchy `hyprland 0.57.2-12.1`; override `ARCH_ARCHIVE_DATE`).
- Five SHA-256-pinned Omarchy packages from local cache or `https://pkgs.omarchy.org/stable/x86_64/`;
  the Omarchy repo precedes `[core]`/`[extra]`.
- Assertions: `omarchy 4.6.0-1`, `0 altered files`, vendor hash
  `ddb5a97eaec67a76509f34740ce19ec811a59fe1afc6d6f4f0aa3d69f0a14653`.

## Build and verify

```bash
cd docker/omarchy-sandbox
./build.sh                 # auto: local cache if complete, else pinned download
./build.sh --local-cache   # require exact packages in $OMARCHY_PKG_CACHE
./build.sh --online        # clean pinned download
./build.sh --no-cache      # docker build --no-cache
```

`OMARCHY_PKG_CACHE` defaults to `/var/cache/pacman/pkg`. Packages stage under
`packages/` (bind-mounted, not copied) and are removed on exit; BuildKit cache
mounts keep downloads out of layers.

```bash
id omarchy && pacman -Q omarchy && pacman -Qkk omarchy
LC_ALL=C /usr/bin/tar --sort=name --format=gnu --mtime=@0 --numeric-owner -cf - -C / usr/share/omarchy | sha256sum
```
