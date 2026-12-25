# scripts/ — 自研构建 / 打包 / 修补脚本

> 参考 [luuu20309/k30pro-ios18-port](https://github.com/luuuu20309/k30pro-ios18-port) 的仓库组织方式。
> 全部为本项目自写脚本，**不包含任何镜像、内核、固件、`.dylib` 或编译产物**；脚本均假定在项目根目录存在如下自备输入：
>
> - `ios16/xnu/`（xnu-8796.141.3 + Kebab 源码树）
> - `donor20H392/kcache.arm64`（从本人设备自提的 donor kernelcache）
> - `ios16/out/{unixnu.toml, adt-instantnoodle.dtb, kernel-shim-fv-inst.bin, instantnoodle-live.dtb}`
> - `work/wifi-build/out/ath11k.o`（Linux ath11k 编译产物）；`buildenv/bin/` 工具链 shim；`UniXNU/Resources/Scripts/mkbootimg.py`

## 脚本清单

| 脚本 | 作用 | 用法 / 关键环境变量 |
| --- | --- | --- |
| `build-inst.sh` | 主构建流水线：编译 QCA6390 固件汇编 + xnu 增量编译 → prelink（合 donor kernelcache）→ donor kext 补丁 → payload FAT32 → 校验 → mkbootimg → `boot-current.img` | `BUILD_JOBS=4 sh scripts/build-inst.sh <N>`；`MBOOTIMG`、`PYTHON` 可覆盖 |
| `build-ios16-run.sh` | 单次 xnu `make` 调用（不写盘，工具/临时目录均在 `buildenv/`） | `BUILD_SDK=iphoneos BUILD_JOBS=6 scripts/build-ios16-run.sh`；`XNUDEPS` 可覆盖 |
| `rebuild-boot.sh` | 只重打 payload FAT 与 boot 镜像（内核沿用 `ios16/out/kernel.macho`，不重编） | `sh scripts/rebuild-boot.sh <N>`；改 `unixnu.toml` boot-args 时用 |
| `make-payload-fat.py` | 纯 Python 生成 64 MiB FAT32 boot payload（`/EFI/UniXNU/unixnu.toml` + `Payloads/kernel.macho[.adt]`，LFN、时间戳固定 1980-01-01 可复现） | `python3 scripts/make-payload-fat.py --out payload.img --toml unixnu.toml --kernel kernel.macho --adt adt.dtb` |
| `verify-payload-fat.py` | 独立 FAT32 读取器：解析 BPB/FAT/LFN，打印每个文件大小与 sha256，并与源文件逐字节比对 | `python3 scripts/verify-payload-fat.py payload.img [kernel.macho unixnu.toml adt.dtb]` |
| `patch-donor.py` | 对 `kernel.macho` 内 `__PLK_TEXT_EXEC` 段的 donor kext 做运行期字节补丁（release 内核无法运行期改内核 text） | `python3 scripts/patch-donor.py kernel.macho scripts/donor-patches.txt` |
| `donor-patches.txt` | 补丁表（`<运行期 VA>:<小端字节>`）；当前一条：`0xfffffe0008c9638c:d503201f`（NOP 掉 donor 空指针调用） | 被 `patch-donor.py` 读取 |
| `mk_sparse_stream.py` | raw 镜像 → AOSP sparse 流式转换（批 4 MiB，不整图入内存） | `python3 scripts/mk_sparse_stream.py <raw.img> <out.simg>` |
| `mk_sparse_diff.py` | 两份 raw 镜像的差异块 → 只含差异段的 sparse（其余 `DONT_CARE`），刷 userdata 时避免整盘重写 | `python3 scripts/mk_sparse_diff.py <pristine.img> <new.img> <out.simg>` |
| `adt-set-prop.py` | 编辑 Apple 设备树（ADT）任意长度属性（用于 `/chosen/root-matching` 等） | `python3 scripts/adt-set-prop.py in.dtb out.dtb chosen root-matching --file root-matching.xml`；`--hex/--string/--list` |
| `build-facade.sh` | 编译并签名 `libkebabmetal_facade.dylib`（backboardd/SpringBoard 的 Metal 设备桥） | `sh scripts/build-facade.sh`；需自备 `buildenv/tmp/amobjc/{frontend,pm4}.o` 与 `work/gpu/kebabmetal` Rust 静态库 |
| `build-hkaudio.sh` | 编译并签名 `HKAudio.driver`（AudioServerPlugIn，写 `/dev/hk-audio`） | `sh scripts/build-hkaudio.sh`；需自备 `userland/hkaudio/{audio_plugin.c,Info.plist}` |

## 运行时依赖（需自备）

- macOS + Xcode iPhoneOS SDK（`build-facade.sh` / `build-hkaudio.sh` 自动选 `/Applications/Xcode.app/.../iPhoneOS*.sdk` 最新版）
- `fastboot` 与一键还原脚本 `tools/restore-ios-20261221.sh`
- `mkbootimg.py`（来自 UniXNU 仓库，默认 `<项目>/UniXNU/Resources/Scripts/mkbootimg.py`）

## 合规提醒

- 脚本仅引用本地镜像/固件路径作为输入，**仓库不存放也永不提交**任何 `.img/.simg/.dylib/.o`、IPSW、rootfs、`dyld_shared_cache`、高通/一加固件。
- `lmi_wifi_fw.S` 会在本机将自备的 QCA6390 固件汇编内嵌进内核，该固件不得提交到仓库。
