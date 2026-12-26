# `scripts/` — 一加 8（`instantnoodle`）UniXNU + iOS 16.7.16 构建 / 打包 / 修补 / 诊断脚本

> 本目录仅保存**自研脚本源码**（纯文本），不包含任何镜像、内核、闭源固件或编译产物。路径均以项目根为基准（`cd "$(dirname "$0")/.."`）或可用环境变量（`PROJECT` / `PYTHON` / `MBOOTIMG` / `XNUDEPS` 等）覆盖。运行前请先在项目根准备 `ios16/xnu` 源码树、donor kernelcache、Xcode SDK 等本地物料。

| 脚本 | 用途 / 一句话说明 | 主要输入 → 输出 |
| --- | --- | --- |
| `build-inst.sh` | **主构建流水线**：编 `xpram`/nvram → 编 xnu（`build-ios16-run.sh`）→ prelink → 补丁 donor kext → 打 FAT32 boot payload → 组 `boot.img`；用法 `BUILD_JOBS=4 sh tools/build-inst.sh <N>` | `ios16/xnu` 源码 + donor kernelcache → `ios16/out/boot-instantnoodle-inst<N>.img` |
| `build-ios16-run.sh` | 单次 `make` 调用（由 `build-inst.sh` 调用）：在 `buildenv` 工具链里执行 xnu 目标编译与链接 | xnu Makefile 目标 → `xnu-build/…` 目标文件 |
| `rebuild-boot.sh` | 只重打 payload + boot 镜像，不重编内核（改 `unixnu.toml` / boot-args / ADT 时用） | `xnu-build` 现有产物 + `unixnu.toml` → `ios16/out/boot-instantnoodle-inst<N>.img` |
| `build-timefix.sh` | 编译+签名 `timefix.dylib`（NTP 对时：注入 `configd`，请求 `time.apple.com` 并 `settimeofday`）→ 生成 `kebab_timefix_image.h` | `tools/timefix_dylib.c`（自备）→ `buildenv/tmp/{timefix.dylib,kebab_timefix_image.h}` |
| `build-torch.sh` | 编译+签名 `torch.dylib`（手电筒：注入 `mediaserverd`，调 PM8150L flash LED）→ 生成 `kebab_torch_image.h` | `tools/torch_dylib.m`（自备）→ `buildenv/tmp/{torch.dylib,kebab_torch_image.h}` |
| `build-wfprobe.sh` | 编译+签名 `wfprobe.dylib`（Wi‑Fi 判定探针 + Metal facade 注入到 Preferences 进程）→ 生成 `kebab_wfprobe_image.h` | `tools/wfprobe_dylib.c`（自备）→ `buildenv/tmp/{wfprobe.dylib,kebab_wfprobe_image.h}` |
| `build-facade.sh` | 重新编译并签名 `libkebabmetal_facade.dylib`（backboardd/SpringBoard 的 Metal 设备来源），`install_name=/usr/lib/libkebabmetal_facade.dylib`、`-Wl,-not_for_dyld_shared_cache` | `tools/metal_facade.m` + `buildenv/tmp/amobjc/*.o` + `work/gpu/kebabmetal` Rust 静态库（自备）→ `buildenv/tmp/libkebabmetal_facade.dylib` |
| `build-hkaudio.sh` | 生成 `HKAudioHAL.bundle`（aarch64 + x86_64 双架构；x86_64 由 iOS 17.0 SDK `AudioServerPlugIn.h` fail-soft 编译） | `userland/hkaudio/{HKAudio.driver,HKAudioHAL.bundle}`（自备）→ `userland/hkaudio/build/HKAudio.driver`、`HKAudioHAL.bundle` |
| `make-payload-fat.py` | 从 `buildenv/xnu-build/DEBUG_ARM64_T8103/*` 生成 FAT32 boot payload（含 `adt.dtb`、`unixnu.toml`、`unixnu.toml.meta`；自动估算 `kalloc_safe`/`wq_safe`） | prelink kernel + DTB + toml → `ios16/out/payload.bin` + `payload.meta` |
| `verify-payload-fat.py` | 独立校验 payload FAT 镜像：分区表、FAT 区间安全、`payload.meta` 元数据、内核/DTB/toml 文件一致性 | `ios16/out/payload.bin` + 源文件 → 退出码 0/1 |
| `patch-donor.py` + `donor-patches.txt` | prelink 后对 donor kernelcache 的 kext/符号/常量做运行期字节补丁（版本门控、逐行注释） | `donor-prelinked-raw.txt` + `donor-patches.txt` + 源 hex |
| `mk_sparse_stream.py` | 将 raw 镜像流式转换为 AOSP sparse 镜像（16KB 块）；用法 `python3 scripts/mk_sparse_stream.py <src.raw> <out.simg> [mount_dir]` | raw `.img` → `.simg`（`fastboot flash userdata`） |
| `mk_sparse_diff.py` | 增量 sparse：只保留新镜像相对旧镜像的差异块，未变/全零块标 `DONT_CARE`；用法 `python3 scripts/mk_sparse_diff.py <old.raw> <new.raw> <out.simg> [mount_dir]` | old/new raw → 差异 `.simg` |
| `adt-set-prop.py` | 编辑 Apple 设备树（ADT）属性：`set/add/delete <node> <prop> [value]` | `adt-instantnoodle.dtb` → 修改后 dtb |
| `serial-stamp.py` | USB 串口带 `[  秒]` 主机时间戳抓包；用法 `python3 scripts/serial-stamp.py <seconds> <logfile>`；**同一设备同一时间只能运行一个实例**（双读会拆分字节流导致时间轴错乱） | USB `usbmodem*` 串口 → 带时间戳日志 |
| `usb-cmd.py` | 向 kebab USB 串口命令接口发送一行命令并收集输出（默认日志 `logs/usb-last.log`）；用法 `python3 scripts/usb-cmd.py '<CMD>' [seconds] [logfile]` | 发送一行 → 输出 + 日志 |
| `../tools/restore-ios-20261221.sh` | 一键还原脚本：A/B/C 三阶段（bootloader 刷 modem/vbmeta/boot → reboot fastboot → fastbootd 刷 17 个关键分区 + boot + userdata）；可传参覆盖默认路径 | 13.1.0 固件目录 + rootfs/镜像 → 实机还原 |

## 说明

- `build-timefix.sh` / `build-torch.sh` / `build-wfprobe.sh` / `build-facade.sh` / `build-hkaudio.sh` 依赖对应的自研用户态源文件（`tools/timefix_dylib.c`、`tools/torch_dylib.m`、`tools/wfprobe_dylib.c`、`tools/metal_facade.m`、`userland/hkaudio/*`、`work/gpu/kebabmetal`），这些源按作者约定不随本仓库分发，需自备；脚本本身只负责编译、签名、打包。
- 签名用 `codesign -s - -f --pagesize 4096`（iOS 16 要求 4KB 页粒度，否则 AMFI 拒载）。
- 所有 shell 脚本用 `sh -n`、Python 脚本用 `python3 -m py_compile` 校验通过后提交。
- 环境变量：`BUILD_JOBS`（并行度，默认 8）、`PROJECT`（项目根）、`PYTHON`（Python 解释器，默认 `python3`）、`MBOOTIMG` / `XNUDEPS`（`build-inst.sh` 里的 mkbootimage 与依赖路径）。
