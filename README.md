# 一加 8（`instantnoodle` / IN2010 / SM8250 kona）— iOS 16.7.16（`20H392` / `iPhone10,3`）移植状态与文档 / Port Status & Docs

[中文说明](#中文说明) | [English](#english) | [状态文档全文](docs/STATUS-2026-12-25.md)

---

## 中文说明

> 在 **一加 8（`instantnoodle` / IN2010，高通骁龙 865 SM8250 / Kona，Adreno 650，QCA6390 Wi‑Fi/BT，A/B 双槽）** 上移植运行 **iOS 16.7.16（`20H392`，`iPhone10,3` donor）** 的自研 UniXNU 内核补丁栈（Kebab）、用户态桥接与实机排障文档。
>
> **合规声明**：本仓库**仅包含开源文档、脚本与自研源码**，不包含任何 Apple 闭源系统镜像（IPSW、rootfs / APFS 卷、`dyld_shared_cache`）、`boot*.img`、`*.simg`、编译后的 `.dylib` 或内核镜像，也不包含高通 / 一加闭源固件（`amss*.bin`、`m3.bin`、`board*.bin`、`regdb.bin`、`modem.img` 等）。使用者需从官方固件与本人设备自行提取。

### 一、实机状态与目前进度（2026-12-25，设备 IN2010 / A+B 双槽）

| 模块 / 功能 | 当前状态 | 实机验证详情 |
| --- | --- | --- |
| **内核启动与进桌面** | ✅ 已实机验证 | UniXNU 经 UEFI 引导进 iOS 16.7.16 桌面；inst1008–inst1019 均能正常进桌面并操作；当前已刷 inst1020，最新构建 inst1021 待刷 |
| **一键还原** | ✅ 可用 | `tools/restore-ios-20261221.sh` A/B/C 三段：bootloader 刷 `modem + vbmeta(关校验) + vbmeta_system + boot` → `reboot fastboot` 进 fastbootd → 刷 17 个 13.1 关键分区 + `boot` + `userdata`；默认已指向 inst1020 + `651f-wififix3.simg`，可传参覆盖 |
| **显示输出（1080×2400 面板）** | ✅ 已实机验证 | 逻辑尺寸 1125×2436@3x（375×812 pt），`kebab_display_method_post` selector 8 覆盖逻辑尺寸、`kebab_swap_present` 缩放至 1080×2400；绿色闪烁 / 上一帧残影已在 inst958 验收 |
| **背光 / 亮度** | ✅ 已实机验证 | DSI0 TPG 发 MIPI DCS `0x51` 11-bit 调光（0..2047，430 nit 面板），metaclass 冒充 `AppleARMBacklight` 接入 CoreBrightness；约束：非锁屏最低亮度不能全黑、锁屏后完全熄黑 |
| **触摸 / 实体按键** | ✅ 可用（遗留体验问题） | `kebab_touch.c` / `kebab_touch_tcm.c`（boot-arg `kebab_touch=2`）；电源键、音量下、音量上（GPIO6 修复）正常；遗留触摸滞后 / 动画掉帧 |
| **外放音频（2×TFA9874 + ADSP）** | ✅ 已实机验证 | `kebab_adsp.c` + `kebab_amp.c` + `kebab_audio.c` + 用户态 HKAudio HAL；启动音频自检已关（inst934） |
| **电量 / 充电** | ✅ 已实机验证（局部 UI 待复测） | inst973 并入上游同机型方案（PM8150B FG + `LMIPowerSource`）；曾出现充电闪电叠在百分比上、需刷新才正常，待复测 |
| **iOS 自带 App / 图标 / 壁纸 / 小组件** | ✅ 大部分完成 | 自带 App 图标补齐；app extension 注册链路打通（AMFI 0x60 查询 err=78 修复 + LaunchServices 加载 `.appex` 成功），小组件渲染恢复；背景壁纸已显示；**遗留：部分 App 打开空白** |
| **系统 UI 细节** | 🔄 遗留 | 状态栏红条返回（`rdar:45025538`）、键盘地球键偏移（偏左被圆角切一半）、设置→墙纸「+」卡死、UI 裁切 |
| **UFS / 根文件系统** | 🔄 读路径可用，写路径未完成 | NativeUfs（LUN0 userdata APFS 读挂载）；NativeUfs 写路径（`/private/var` rw）遗留；运行时 `/usr/lib`、`/Applications` 为 EROFS |
| **GPU（Adreno 650）+ Metal** | 🔄 部分 | 内核 adreno650 驱动栈 + `libkebabmetal_facade.dylib` 注入 backboardd，硬件合成在线（`KEBAB SWAPT` 稳定）；Metal 完整加速 / 900E 冻结待修 |
| **QCA6390 Wi‑Fi** | 🔄 **驱动与数据面 ✅，联网判定 ❌（当前主线）** | 设置→无线局域网页面秒开；开关可开/关；可扫描热点列表；可连接 WPA2（首次需重输密码）；DHCP 拿到 IP / 网关 / DNS，内核拓包见 DNS 解析、TCP 握手、HTTP 200（含 `captive.apple.com/hotspot-detect.html`）。**但 iOS 一直判「无互联网连接」，状态栏图标空心，App 无法联网，Safari 启动即闪退** |
| **系统睡眠 / 息屏** | ⚠️ 不支持 | 锁屏仅灭背光，系统不睡眠 |
| **蓝牙（QCA6390 BT）** | ⬜ 未开始 | 仅有 `kebab_bluetooth.c` 骨架（QUPv3 GENI 板级后端） |
| **相机（IMX686）/ 麦克风 / 振动 / 三段式 / 手电筒** | ⬜ 未开始 | — |
| **系统时钟 / NTP** | ⬜ 待联网后 | 连网判定修好后验 |

### 二、当前主线：Wi‑Fi 联网判定层（摘要）

- **数据通路已通（inst1008 串口拓包）**：关联后 IP `192.168.50.89/24`、网关/DNS `192.168.50.1`；`syn=3038 ack=3048 rst=14`，发出 25834 帧 / 收到 18659 帧、丢 0；`HTTP/1.1 200 OK` 189 条，唯一 captive 探测 `/hotspot-detect.html` 经 `61.241.15.91:80` 返回 200 → 问题在 iOS 判定层，不在驱动 / 路由。
- **上游核对**：同机型的 HakiOS `instantnoodle-xnu`（iOS 16.5）、k30pro26、k60pro-ios26-adaptation **均无判定层补丁**；它们靠 IOKit `IO80211Controller` / `IONetworkInterface` + `IONetworkStack` 让 configd 自建 Wi‑Fi 网络服务并 DHCP，由 `SCNetworkReachability` 自然判为可达。
- **判定逻辑离线还原**：`-[WFHealthManager currentNetworkHasNoInternetConnection]` —— `failNoInternetDiagnosticsTests` 或 `interface.ipv4SelfAssigned` 为真 → 无互联网；否则 `interface.hasNoGatewayIP == NO` → 有互联网；为真时看 `evaluator→path.status`。
- **探针试验（inst1009–1021）**：把 `wfprobe.dylib` 经 `DYLD_INSERT_LIBRARIES` 注入 Preferences，打印判定输入 + configd 动态存储 + `SCNetworkReachability` 标志。已排除 env 截断、`/usr/lib` EROFS、缺 `LC_CODE_SIGNATURE`、linker-signed 签名、chained fixups 等问题；inst1020 实机日志确认 dylib 被 open（err=0）、AMFI 被内核放行，但**构造函数未执行**（无 `KEBAB SAY: WF init loaded`，也无任何 `wfprobe.log` open）；对比运行正常的 `libkebabmetal_facade.dylib` 后确认是 `__DATA_CONST,__mod_init_func` 节格式不被本机 dyld 执行。inst1021 改用与 facade 相同配方（`-Wl,-undefined,dynamic_lookup` + `codesign -s - --pagesize 4096`，产物为 `LC_DYLD_INFO_ONLY` + `__TEXT,__init_offsets` + `__objc_classlist`），已构建待刷。
- 完整过程与物料见 [docs/STATUS-2026-12-25.md](docs/STATUS-2026-12-25.md)。

### 三、驱动来源与上游参考仓库清单

| 驱动 / 模块 | 来源与用途 | 上游仓库地址 |
| --- | --- | --- |
| **一加 8（`instantnoodle`）iOS 16.5 参考线（HakiOS）** | 现实机 Wi‑Fi 完成方案、`IO80211Controller`/`IONetworkStack` 用户态、`userland/src/net_test.m` 诊断工具、显示实现参考 | [Evsio0n/instantnoodle-xnu](https://github.com/Evsio0n/instantnoodle-xnu) |
| **Redmi K30 Pro iOS 26 移植线** | 驱动整合基线（Adreno 650、PM8150 按键/电量、QCA6390 Wi‑Fi、双语文档结构） | [luuu20309/k30pro-ios26-port](https://github.com/luuu20309/k30pro-ios26-port) |
| **Redmi K30 Pro iOS 18 移植线（同 SoC SM8250）** | QCA6390 `redwood_apple80211` Wi‑Fi 驱动、`lmi_wifi`/SMMU/RPMh 实现参考 | [luuu20309/k30pro-ios18-port](https://github.com/luuu20309/k30pro-ios18-port) |
| **Redmi K60 Pro iOS 26 移植线** | 父级框架、configd / `IPConfiguration` / mDNSResponder 用户态说明 | [1527183723/k60pro-ios26-adaptation](https://github.com/1527183723/k60pro-ios26-adaptation) |
| **Linux `ath11k` 无线驱动本体** | QCA6390 `ath11k` 源码（静态链入 XNU） | Linux `drivers/net/wireless/ath/ath11k` |
| **FreeBSD LinuxKPI 头文件** | 仅用于编译 `ath11k.o` 所需的 LinuxKPI 头文件 | FreeBSD `src.txz` |

> 说明：iOS 16.7.16 使用 `iPhone10,3` donor 身份与 kernelcache；设备为 ARMv8.2-A（无硬件 PAC / `FJCVTZS`），内核走自研 UniXNU（`xnu-8796.141.3` + Kebab 补丁栈）。

### 四、当前本地构建产物（不随仓库分发）

| 产物 | 本地文件名 | 大小 | SHA256 |
| --- | --- | --- | --- |
| **当前已刷 boot 镜像（inst1020，探针轮询版）** | `boot-instantnoodle-inst1020.img` | `71,041,024` B | `5873fad5ece3b9021e18038835308593adbf1f25acc9c08715af43b281277779` |
| **最新构建 boot 镜像（inst1021，待刷）** | `boot-instantnoodle-inst1021.img` | `71,041,024` B | `0b040194df39032e6c23d026f6e10ceb996a10c8639d2fe10f629f4cb69c57cb` |
| **当前 userdata（可刷 sparse 镜像）** | `651f-wififix3.simg` | `9,365,917,720` B | — |
| **root 工作镜像（raw APFS，System + Data 两卷）** | `651f-root.img` | `11,999,997,952` B | — |
| **ADT（chip-id / unique-chip-id 全零）** | `adt-instantnoodle.dtb` | `20,232` B | — |

> 以上文件均保留在作者本机工作区，不随仓库分发；`chip-id` 不得写回非零值（会导致 CA surface 黑屏卡控制台）。

### 五、仓库结构

```text
.
├── README.md                              # 本页：实机状态总览（中文 + English 摘要）
├── docs/
│   └── STATUS-2026-12-25.md               # 2026-12-25 设备状态与 Wi‑Fi 判定层过程全记录
├── scripts/                               # 自研构建 / 打包 / 修补脚本（说明见 scripts/README.md）
│   ├── README.md
│   ├── build-inst.sh                      # 主构建流水线（编内核→prelink→补丁→payload→boot.img）
│   ├── build-ios16-run.sh                 # 单次 xnu make 调用（buildenv 工具链）
│   ├── rebuild-boot.sh                    # 只重打 payload + boot 镜像（不重编内核）
│   ├── make-payload-fat.py                # FAT32 boot payload 生成器
│   ├── verify-payload-fat.py              # payload 独立校验器
│   ├── patch-donor.py + donor-patches.txt # prelink donor kext 运行期字节补丁
│   ├── mk_sparse_stream.py                # raw → AOSP sparse 流式转换
│   ├── mk_sparse_diff.py                  # 稀疏增量（只刷差异块）
│   ├── adt-set-prop.py                    # Apple 设备树（ADT）属性编辑
│   ├── build-facade.sh                    # libkebabmetal_facade.dylib
│   └── build-hkaudio.sh                   # HKAudio.driver
└── tools/
    └── restore-ios-20261221.sh            # 一键还原脚本（A/B/C 三阶段）
```

> 脚本内路径均已归一化为相对项目根（或可用 `MBOOTIMG` / `XNUDEPS` / `PYTHON` 等环境变量覆盖）；仓库不含任何镜像、内核、闭源固件或编译产物，运行前需自备 `ios16/xnu` 源码树、donor kernelcache、Xcode SDK 等。

---

## English

> Running **iOS 16.7.16 (`20H392`, `iPhone10,3` donor)** on **OnePlus 8 (`instantnoodle` / IN2010, Snapdragon 865 SM8250 / Kona, Adreno 650, QCA6390 Wi‑Fi/BT, A/B slots)** with a self-built UniXNU kernel patch stack (Kebab), userland bridges and troubleshooting logs.
>
> **Compliance Notice**: This repository contains **open-source documentation, scripts and self-written sources only**. No Apple proprietary images (IPSW, rootfs / APFS volumes, `dyld_shared_cache`), no `boot*.img`, no `*.simg`, no compiled `.dylib` or kernel images, and no Qualcomm / OnePlus firmware blobs (`amss*.bin`, `m3.bin`, `board*.bin`, `regdb.bin`, `modem.img`, etc.) are distributed here. Users must extract those from official firmware and their own device.

### 1. Real-Device Status & Progress (2026-12-25, OnePlus 8 / A+B slots)

| Subsystem / Feature | Status | Verified On-Device Details |
| --- | --- | --- |
| **Kernel Boot & Home Screen** | ✅ Verified | UniXNU boots through UEFI to the iOS 16.7.16 desktop; inst1008–inst1019 boot and operate normally. Currently flashed: inst1020; latest build inst1021 pending flash. |
| **One-Click Restore** | ✅ Available | `tools/restore-ios-20261221.sh`: bootloader flashes `modem + vbmeta(verity/verification off) + vbmeta_system + boot` → `reboot fastboot` → fastbootd flashes 17 critical 13.1 partitions + `boot` + `userdata`. Defaults point to inst1020 + `651f-wififix3.simg`, arguments override. |
| **Display (1080×2400 panel)** | ✅ Verified | Logical size 1125×2436@3x (375×812 pt); `kebab_display_method_post` selector 8 overrides dimensions, `kebab_swap_present` scales to 1080×2400; green flicker / stale frame fixed in inst958. |
| **Backlight / Brightness** | ✅ Verified | DSI0 TPG sends MIPI DCS `0x51` 11-bit dimming (0..2047, 430 nit panel); metaclass masquerades as `AppleARMBacklight` into CoreBrightness. Constraints: min brightness must not go fully black when unlocked; fully off after lock. |
| **Touch / Buttons** | ✅ Usable (lag remains) | `kebab_touch.c` / `kebab_touch_tcm.c` (`kebab_touch=2`); power, volume-down and volume-up (GPIO6 fix) work; touch lag / animation frame drops remain. |
| **Speaker Audio (2×TFA9874 + ADSP)** | ✅ Verified | `kebab_adsp.c` + `kebab_amp.c` + `kebab_audio.c` + userland HKAudio HAL; boot audio self-test disabled (inst934). |
| **Battery / Charging** | ✅ Verified (UI glitch to re-test) | inst973 merged upstream same-device approach (PM8150B FG + `LMIPowerSource`); charging bolt overlapped percentage once, needs refresh — to re-test. |
| **Built-in Apps / Icons / Wallpaper / Widgets** | ✅ Mostly done | Built-in app icons restored; app extension registration chain working (AMFI 0x60 query err=78 fix + LaunchServices loading `.appex`), widgets render again; background wallpaper visible; **some apps still open blank**. |
| **System UI Details** | 🔄 Remaining | Status bar red fallback strip (`rdar:45025538`), keyboard globe key offset, Settings→Wallpaper "+" hang, UI clipping. |
| **UFS / Root Filesystem** | 🔄 Read OK, write path pending | NativeUfs (LUN0 userdata APFS read mount); userland write path (`/private/var` rw) pending; `/usr/lib`, `/Applications` are EROFS at runtime. |
| **GPU (Adreno 650) + Metal** | 🔄 Partial | Kernel adreno650 stack + `libkebabmetal_facade.dylib` injected into backboardd, hardware composition online (`KEBAB SWAPT` stable); full Metal acceleration / 900E freeze still open. |
| **QCA6390 Wi‑Fi** | 🔄 **Driver & data path ✅, OS connectivity verdict ❌ (active)** | Settings→Wi‑Fi opens instantly, toggle works, scans and joins WPA2 (password re-entry on first join); DHCP lease, gateway/DNS, DNS resolution, TCP handshake and HTTP 200 (`captive.apple.com/hotspot-detect.html`) observed in kernel packet trace. **But iOS still reports "No Internet Connection", status bar icon is hollow, apps cannot reach the network, Safari crashes on launch.** |
| **System Sleep / Screen Off** | ⚠️ Not supported | Lock only turns off backlight; system does not sleep. |
| **Bluetooth (QCA6390 BT)** | ⬜ Not started | Only `kebab_bluetooth.c` skeleton (QUPv3 GENI backend). |
| **Camera (IMX686) / Mic / Haptics / Alert Slider / Torch** | ⬜ Not started | — |
| **System Clock / NTP** | ⬜ After networking verdict | To be verified once connectivity verdict is fixed. |

### 2. Driver Origins & Upstream References

| Driver / Module | Role | Upstream Repository |
| --- | --- | --- |
| **OnePlus 8 iOS 16.5 reference line (HakiOS)** | Working Wi‑Fi on the same device, `IO80211Controller`/`IONetworkStack` userland, `userland/src/net_test.m` diagnostics, display reference | [Evsio0n/instantnoodle-xnu](https://github.com/Evsio0n/instantnoodle-xnu) |
| **Redmi K30 Pro iOS 26 port** | Driver integration baseline (Adreno 650, PM8150 buttons/battery, QCA6390 Wi‑Fi, bilingual doc layout) | [luuu20309/k30pro-ios26-port](https://github.com/luuu20309/k30pro-ios26-port) |
| **Redmi K30 Pro iOS 18 port (same SM8250)** | QCA6390 `redwood_apple80211` Wi‑Fi driver, `lmi_wifi`/SMMU/RPMh reference | [luuu20309/k30pro-ios18-port](https://github.com/luuu20309/k30pro-ios18-port) |
| **Redmi K60 Pro iOS 26 port** | Parent framework, configd / `IPConfiguration` / mDNSResponder userland notes | [1527183723/k60pro-ios26-adaptation](https://github.com/1527183723/k60pro-ios26-adaptation) |
| **Linux `ath11k`** | QCA6390 `ath11k` driver linked statically into XNU | Linux `drivers/net/wireless/ath/ath11k` |
| **FreeBSD LinuxKPI headers** | Headers needed to build `ath11k.o` | FreeBSD `src.txz` |

### 3. Local Build Artifacts (Not Distributed)

| Artifact | Local file | Size | SHA256 |
| --- | --- | --- | --- |
| **Currently flashed boot image (inst1020, probe polling)** | `boot-instantnoodle-inst1020.img` | `71,041,024` B | `5873fad5ece3b9021e18038835308593adbf1f25acc9c08715af43b281277779` |
| **Latest built boot image (inst1021, pending flash)** | `boot-instantnoodle-inst1021.img` | `71,041,024` B | `0b040194df39032e6c23d026f6e10ceb996a10c8639d2fe10f629f4cb69c57cb` |
| **Current userdata (flashable sparse image)** | `651f-wififix3.simg` | `9,365,917,720` B | — |
| **Root working image (raw APFS, System + Data)** | `651f-root.img` | `11,999,997,952` B | — |
| **ADT (chip-id / unique-chip-id zeroed)** | `adt-instantnoodle.dtb` | `20,232` B | — |

### 4. Build & Packaging Scripts

Self-written build/packaging/patching scripts (sources only, no binaries or blobs) live in [scripts/](scripts/README.md): `build-inst.sh`, `build-ios16-run.sh`, `rebuild-boot.sh`, `make-payload-fat.py`, `verify-payload-fat.py`, `patch-donor.py` + `donor-patches.txt`, `mk_sparse_stream.py`, `mk_sparse_diff.py`, `adt-set-prop.py`, `build-facade.sh`, `build-hkaudio.sh`. All paths are normalized relative to the project root and can be overridden via `MBOOTIMG` / `XNUDEPS` / `PYTHON`.

> Full Wi‑Fi connectivity-verdict investigation and material list: [docs/STATUS-2026-12-25.md](docs/STATUS-2026-12-25.md) (Chinese).
