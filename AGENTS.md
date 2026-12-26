# Device agent guide — instantnoodle (OnePlus 8)

This repository is a **UniXNU format 2 device repository** for the OnePlus 8
(`instantnoodle` / IN2010, SM8250 kona, Adreno 650, QCA6390, 1080×2400, A/B slots)
running **iOS 16.7.16 (`20H392`, `iPhone10,3` donor)** with the self-built **Kebab**
kernel patch stack.

## Read first

| Task | Required reading |
| --- | --- |
| Current state | `docs/STATUS-2026-12-27.md` (2026-12-27 status, fixes, 900E bisection), `docs/STATUS-2026-12-25.md` |
| Porting record | `porting.toml` (13 required areas + `cellular`, validated by `scripts/porting-record.py check`) |
| Board definition | `board.toml`, `feeds.toml`, `configs/instantnoodle_defconfig`, `dts/instantnoodle.dts` |
| Build scripts | `scripts/README.md`, `scripts/build-inst.sh` (main entry) |
| Guidelines | [Porting](https://unixnu.com/porting/), [device repository](https://unixnu.com/porting/device-repository), [records](https://unixnu.com/porting/records) |

## Current build flow (important)

The working build does **not** use the stock `unixnu` CLI yet — the iOS 16.7.16
donor profile and the Kebab drivers are board-local:

```sh
BUILD_JOBS=4 sh tools/build-inst.sh <N>     # -> ios16/out/boot-instantnoodle-inst<N>.img
fastboot flash boot_a ios16/out/boot-instantnoodle-inst<N>.img
fastboot flash boot_b ios16/out/boot-instantnoodle-inst<N>.img
```

- Check `logs/build/kb_inst<N>.log` for `Undefined symbols|error:` — the script can return 0 on link failure.
- `scripts/package.sh` is the stock UniXNU template copied unchanged; it is not the entry point for this board yet.
- `patches/xnu/series` is a placeholder; the Kebab patch stack lives in the local `ios16/xnu` tree (not distributed).

## Hard rules

- Never commit Apple proprietary images (IPSW, rootfs/APFS images, `dyld_shared_cache`), `boot*.img`, `*.simg`, `.dylib`, kernel images, or Qualcomm/OnePlus firmware blobs. Documentation and self-written scripts/sources only.
- Keep the ADT `chip-id` / `unique-chip-id` all zero; writing a non-zero chip-id breaks CoreAnimation surface creation.
- Run only **one** `scripts/serial-stamp.py` process per device; two readers split the USB stream and corrupt the timeline.
- `fastboot flash` / device resets are performed by the user entering fastboot (power 10–12 s) and replying "好了".
- Update the affected `porting.toml` area (findings or evidence) together with every code/config change.
- Before editing `progress/`, `docs/` or cleaning project files, list the items and paths in a table for user confirmation first.
- Validate before committing:

```sh
python3 scripts/porting-record.py check --device <this repo>   # from a UniXNU checkout
sh -n scripts/*.sh && python3 -m py_compile scripts/*.py
```
