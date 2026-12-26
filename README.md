# 一加 8（`instantnoodle` / IN2010 / SM8250 kona）— iOS 16.7.16（`20H392` / `iPhone10,3`）移植状态与文档 / Port Status & Docs

[中文说明](#中文说明) | [English](#english) | [状态文档全文](docs/STATUS-2026-12-27.md) | [历史状态 2026-12-25](docs/STATUS-2026-12-25.md)

---

## 中文说明

> 在 **一加 8（`instantnoodle` / IN2010，高通骁龙 865 SM8250 / Kona，Adreno 650，QCA6390 Wi‑Fi/BT，A/B 双槽）** 上移植运行 **iOS 16.7.16（`20H392`，`iPhone10,3` donor）** 的自研 UniXNU 内核补丁栈（Kebab）、用户态桥接与实机排障文档。
>
> **合规声明**：本仓库**仅包含开源文档、自研脚本与自研源码**，不包含任何 Apple 闭源系统镜像（IPSW、rootfs / APFS 卷、`dyld_shared_cache`）、`boot*.img`、`*.simg`、编译后的 `.dylib` 或内核镜像，也不包含高通 / 一加闭源固件（`amss*.bin`、`m3.bin`、`board*.bin`、`regdb.bin`、`modem.img` 等）。使用者需从官方固件与本人设备自行提取。

### 一、实机状态与目前进度（2026-12-27，设备 IN2010 / A+B 双槽）

> 当前已刷 **inst1057**（sha16 `6e8ddc63694b31b0`，测试后黑屏进 900E）；最新构建 **inst1058**（sha16 `77d27889d3d88cd8`，待刷验证）。完整证据链见 [docs/STATUS-2026-12-27.md](docs/STATUS-2026-12-27.md)。

| 模块 / 功能 | 当前状态 | 实机验证详情 |
| --- | --- | --- |
| **内核启动与进桌面** | ✅ 已实机验证 | UniXNU 经 UEFI 引导进 iOS 16.7.16 桌面；inst1008–inst1057 均可进桌面并操作。重刷 userdata 后首启可能白苹果数分钟（lsd 首次重建 LaunchServices，属正常） |
| **一键还原** | ✅ 可用 | `tools/restore-ios-20261221.sh` A/B/C 三段：bootloader 刷 `modem + vbmeta(关校验) + vbmeta_system + boot` → `reboot fastboot` 进 fastbootd → 刷 17 个 13.1 关键分区 + `boot` + `userdata`；默认路径可传参覆盖 |
| **显示输出（1080×2400 面板）** | ✅ 已实机验证（900E 遗留） | 逻辑尺寸 1125×2436@3x（375×812 pt），`kebab_display_method_post` selector 8 覆盖逻辑尺寸、`kebab_swap_present` 缩放至 1080×2400；绿色闪烁 / 上一帧残影已在 inst958 验收 |
| **背光 / 亮度** | ✅ 已实机验证 | DSI0 TPG 发 MIPI DCS `0x51` 11-bit 调光（0..2047，430 nit 面板），metaclass 冒充 `AppleARMBacklight` 接入 CoreBrightness；约束：非锁屏最低亮度不能全黑、锁屏后完全熄黑 |
| **触摸 / 实体按键** | ✅ 可用（遗留体验问题） | `kebab_touch.c` / `kebab_touch_tcm.c`（boot-arg `kebab_touch=2`）；电源键、音量下、音量上（GPIO6 修复）正常；遗留触摸滞后 / 动画掉帧 |
| **外放音频（2×TFA9874 + ADSP）** | ✅ 已实机验证 | `kebab_adsp.c` + `kebab_amp.c` + `kebab_audio.c` + 用户态 HKAudio HAL；启动音频自检已关（inst934） |
| **电量 / 充电** | ✅ 已实机验证 | inst973 并入上游同机型方案（PM8150B FG + `LMIPowerSource`）；2026-12-27 实测充电时电量 80%→81% 可持续上升；充电闪电图标叠加刷新细节遗留 |
| **壁纸 / 状态栏红条** | ✅ 已修复 | 壁纸可正常更改；状态栏 `rdar:45025538` 红条已消失 |
| **手电筒** | ✅ 实机验证（inst1048） | `torch.dylib` 注入 `mediaserverd`（`KEBAB TORCH: init ... set 850 rc=0`），控制中心可正常开关；内核 MAC 放行注入 dylib 的 `prot=5` mmap |
| **系统时钟 / NTP** | ✅ 实机验证（inst1048） | `timefix.dylib` 注入 `configd`（`KEBAB NTP: helper loaded pid=35`、`time.apple.com unix=... set_rc=0`）；联网后系统时间自动同步 |
| **QCA6390 Wi‑Fi / 联网判定** | ✅ 驱动、数据面、判定均通过 | 设置→无线局域网秒开、开关可用、可扫描并连接 WPA2 热点；此前「无互联网连接 / 状态栏空心 / App 无法联网」根因是**系统日期时间停在固定 `kebab_qsee_utc` 导致 TLS 校验失败与联网判定失败**，NTP 修好后消失 |
| **Safari / WebKit** | ❌ 未修复（900E 之后的主目标） | 页面全黑 / 加载后卡死，有时触发桌面注销。inst1050 快照显示 WebKit.GPU（pid 358）CPU 基本空闲 → 缺可用 `MTLDevice`，渲染链路不推进；inst1036–1039 对 WebKit.GPU 注入 Metal facade 会卡死，inst1040 起 `is_wk_gpu=0`。候选：NativeMetal、精简 facade、定位旧注入卡死 |
| **下拉通知中心 / 锁屏 → 黑屏 900E** | ❌ 当前最高优先（二分中） | 下拉通知中心/锁屏后 0.3–1 s 黑屏，全线程日志骤停无 panic，约 14–15 s 后看门狗复位进 `05C6:900E`；已排除 GPU SPI 300 中断（inst1055）、GPROBE 2 s 心跳（inst1056）、`noteStall` 动作（inst1057）；inst1058 用 `kebab_swap_nocopy=1` + `kebab_gpu_nohangcheck=1` 区分 CPU 拷贝路径与 GPU 提交/等待路径 |
| **iOS 自带 App / 图标 / 壁纸 / 小组件** | ✅ 大部分完成 | 自带 App 图标补齐；app extension 注册链路打通（AMFI 0x60 查询 err=78 修复 + LaunchServices 加载 `.appex` 成功）；小组件渲染恢复；**遗留：部分 App 打开空白** |
| **系统 UI 细节** | 🔄 遗留 | 键盘地球键偏移（偏左被圆角切一半）、设置→墙纸「+」卡死、UI 裁切 |
| **UFS / 根文件系统** | 🔄 读路径可用，写路径未完成 | NativeUfs（LUN0 userdata APFS 读挂载）；NativeUfs 写路径（`/private/var` rw）遗留；运行时 `/usr/lib`、`/Applications` 为 EROFS |
| **GPU（Adreno 650）+ Metal** | 🔄 部分 | 内核 adreno650 驱动栈 + `libkebabmetal_facade.dylib` 注入 backboardd，硬件合成在线（`KEBAB SWAPT` 稳定）；Metal 完整加速 / 900E 冻结待修 |
| **系统睡眠 / 息屏** | ⚠️ 不支持 | 锁屏仅灭背光，系统不睡眠 |
| **蓝牙（QCA6390 BT）** | ⬜ 未开始 | 仅有 `kebab_bluetooth.c` 骨架（QUPv3 GENI 板级后端） |
| **相机（IMX686）/ 麦克风 / 振动 / 三段式** | ⬜ 未开始 | 麦克风（`/dev/hk-mic`、DMIC/TX macro/ASR）排在 Safari 之后 |

### 二、本轮主线：下拉通知中心黑屏 900E 二分（摘要）

- **现象**：下拉通知中心 / 锁屏界面（非电源键熄屏）后 0.3–1 s 黑屏，心跳方块消失，所有线程日志同时停止（含独立 R2 raw ticker），无 panic/SError；约 14–15 s 后看门狗复位，USB 重新枚举为 `05C6:900E`（`QUSB_BULK_SN:52D9D85C`），长按电源 10–12 s 进 fastboot。
- **死亡时机**：均在持续 UI 动画 / 连续呈现期间（swap 帧间隔 30–280 ms），最后日志位置随机（`SWAPT n=286` 后 / `SWAP n=114` 拷贝中 / `KSUB uc exit` 后）。
- **已排除**：
  - inst1055 `kebab_gpu_noirq=1`（跳过 `armcpu_spi_attach(32+300, ...)` 不接 GPU SPI 300 中断）→ 仍冻结；
  - inst1056 `kebab_gpu_noheartbeat=1`（关闭 GPROBE 每 2 s GMU/GPU/SMMU 寄存器心跳）→ 仍冻结；
  - inst1057 `kebab_gpu_nostall=1`（跳过 `noteStall` 50 ms 的 SMMU invalidate + kick、200 ms 的 `drainBus` GBIF 挂起）→ 仍黑屏进 900E。
- **inst1058（待刷）**：新增 `kebab_swap_nocopy=1`（跳过 `kebab_swap_present` 的缓存清理/采样/缩放拷贝/写 framebuffer/`kebab_wf_poll`，画面不更新）+ `kebab_gpu_nohangcheck=1`（hangcheck 线程不跑 `hangCheck`/`recover`），保留 `kebab_gpu_noirq=1 kebab_gpu_nostall=1`，GPROBE 心跳开启。抓包须保证同一时间只有一个 `serial-stamp.py` 进程（双读会拆分日志）。
- 完整过程、日志证据与后续步骤见 [docs/STATUS-2026-12-27.md](docs/STATUS-2026-12-27.md)。

### 三、驱动来源与上游参考仓库清单

| 驱动 / 模块 | 来源与用途 | 上游仓库地址 |
| --- | --- | --- |
| **一加 8（`instantnoodle`）iOS 16.5 参考线（HakiOS）** | 现实机 Wi‑Fi 完成方案、`IO80211Controller`/`IONetworkStack` 用户态、`userland/src/net_test.m` 诊断工具、显示实现参考 | [Evsio0n/instantnoodle-xnu](https://github.com/Evsio0n/instantnoodle-xnu) |
| **Redmi K30 Pro iOS 26 移植线** | 驱动整合基线（Adreno 650、PM8150 按键/电量、QCA6390 Wi‑Fi、双语文档结构） | [luuu20309/k30pro-ios26-port](https://github.com/luuu20309/k30pro-ios26-port) |
| **Redmi K30 Pro iOS 18 移植线（同 SoC SM8250）** | QCA6390 `redwood_apple80211` Wi‑Fi 驱动、`lmi_wifi`/SMMU/RPMh 实现参考 | [luuu20309/k30pro-ios18-port](https://github.com/luuu20309/k30pro-ios18-port) |
| **Redmi K60 Pro iOS 26 移植线** | 父级框架、configd / `IPConfiguration` / mDNSResponder 用户态说明 | [1527183723/k60pro-ios26-adaptation](https://github.com/1527183723/k60pro-ios26-adaptation) |
| **UniXNU NativeMetal** | Metal 用户态原生实现候选（Safari / WebKit.GPU 方向） | [UniXNU/NativeMetal](https://github.com/UniXNU/NativeMetal) |
| **Linux `ath11k` 无线驱动本体** | QCA6390 `ath11k` 源码（静态链入 XNU） | Linux `drivers/net/wireless/ath/ath11k` |
| **FreeBSD LinuxKPI 头文件** | 仅用于编译 `ath11k.o` 所需的 LinuxKPI 头文件 | FreeBSD `src.txz` |

> 说明：iOS 16.7.16 使用 `iPhone10,3` donor 身份与 kernelcache；设备为 ARMv8.2-A（无硬件 PAC / `FJCVTZS`），内核走自研 UniXNU（`xnu-8796.141.3` + Kebab 补丁栈）。

### 四、当前本地构建产物（不随仓库分发）

| 产物 | 本地文件名 | 大小 | SHA16 / 说明 |
| --- | --- | --- | --- |
| **最新构建 boot 镜像（inst1058，待刷）** | `boot-instantnoodle-inst1058.img` | `71,041,024` B | `77d27889d3d88cd8` |
| **当前已刷 boot 镜像（inst1057，测试后 900E）** | `boot-instantnoodle-inst1057.img` | `71,041,024` B | `6e8ddc63694b31b0` |
| 更早 boot 镜像 | `inst1056` / `inst1055` / `inst1054` / `inst1053` / `inst1052` / `inst1051` / `inst1050` / `inst1048` | 71,041,024 B | `c0cfab2dd97b9ab0` / `ae87b00e28de56d3` / `d61e04b79406b05a` / `a0882e7ae1475c6a` / `fda60d9441fdde9b` / `126b195336dd6250` / `f8ef03c0d1c45a28` / `bbd06c46f19f2996` |
| **当前 userdata（可刷 sparse 镜像）** | `651f-wififix3.simg` | `9,365,917,720` B | — |
| **root 工作镜像（raw APFS，System + Data 两卷）** | `651f-root.img` | `11,999,997,952` B | — |
| **ADT（chip-id / unique-chip-id 全零）** | `adt-instantnoodle.dtb` | `20,232` B | chip-id 不得写回非零值（会导致 CA surface 黑屏卡控制台） |

> 以上文件均保留在作者本机工作区，不随仓库分发。

### 五、仓库结构

```text
.
├── README.md                              # 本页：实机状态总览（中文 + English 摘要）
├── docs/
│   ├── STATUS-2026-12-27.md               # 2026-12-27 状态、torch/NTP/Wi-Fi 修复与 900E 二分全记录
│   └── STATUS-2026-12-25.md               # 2026-12-25 状态与 Wi-Fi 判定层过程记录
├── scripts/                               # 自研构建 / 打包 / 修补 / 抓包脚本（说明见 scripts/README.md）
│   ├── README.md
│   ├── build-inst.sh                      # 主构建流水线（编内核→prelink→补丁→payload→boot.img）
│   ├── build-ios16-run.sh                 # 单次 xnu make 调用（buildenv 工具链）
│   ├── rebuild-boot.sh                    # 只重打 payload + boot 镜像（不重编内核）
│   ├── build-timefix.sh                   # timefix.dylib → kebab_timefix_image.h（NTP 对时注入 configd）
│   ├── build-torch.sh                     # torch.dylib → kebab_torch_image.h（手电筒注入 mediaserverd）
│   ├── build-wfprobe.sh                   # wfprobe.dylib → kebab_wfprobe_image.h（Preferences 判定探针）
│   ├── build-facade.sh                    # libkebabmetal_facade.dylib
│   ├── build-hkaudio.sh                   # HKAudio.driver
│   ├── make-payload-fat.py                # FAT32 boot payload 生成器
│   ├── verify-payload-fat.py              # payload 独立校验器
│   ├── patch-donor.py + donor-patches.txt # prelink donor kext 运行期字节补丁
│   ├── mk_sparse_stream.py                # raw → AOSP sparse 流式转换
│   ├── mk_sparse_diff.py                  # 稀疏增量（只刷差异块）
│   ├── adt-set-prop.py                    # Apple 设备树（ADT）属性编辑
│   ├── serial-stamp.py                    # USB 串口带时间戳抓包（同一设备只运行一个）
│   └── usb-cmd.py                         # 向 kebab USB 串口命令接口发送一行并收集输出
└── tools/
    └── restore-ios-20261221.sh            # 一键还原脚本（A/B/C 三阶段）
```

> 脚本内路径均已归一化为相对项目根（或可用 `MBOOTIMG` / `XNUDEPS` / `PYTHON` 等环境变量覆盖）；仓库不含任何镜像、内核、闭源固件或编译产物，运行前需自备 `ios16/xnu` 源码树、donor kernelcache、Xcode SDK 等。

---

## English

> Running **iOS 16.7.16 (`20H392`, `iPhone10,3` donor)** on **OnePlus 8 (`instantnoodle` / IN2010, Snapdragon 865 SM8250 / Kona, Adreno 650, QCA6390 Wi‑Fi/BT, A/B slots)** with a self-built UniXNU kernel patch stack (Kebab), userland bridges and troubleshooting logs.
>
> **Compliance Notice**: This repository contains **open-source documentation, self-written scripts and sources only**. No Apple proprietary images (IPSW, rootfs / APFS volumes, `dyld_shared_cache`), no `boot*.img`, no `*.simg`, no compiled `.dylib` or kernel images, and no Qualcomm / OnePlus firmware blobs (`amss*.bin`, `m3.bin`, `board*.bin`, `regdb.bin`, `modem.img`, etc.) are distributed here. Users must extract those from official firmware and their own device.

### 1. Real-Device Status & Progress (2026-12-27, OnePlus 8 / A+B slots)

> Currently flashed: **inst1057** (sha16 `6e8ddc63694b31b0`, black screen → 900E in test). Latest build: **inst1058** (sha16 `77d27889d3d88cd8`, pending). Full evidence: [docs/STATUS-2026-12-27.md](docs/STATUS-2026-12-27.md) (Chinese).

| Subsystem / Feature | Status | Verified On-Device Details |
| --- | --- | --- |
| **Kernel Boot & Home Screen** | ✅ Verified | UniXNU boots through UEFI to the iOS 16.7.16 desktop; inst1008–inst1057 boot and operate. After a userdata reflash the first boot may sit on the Apple logo for minutes while lsd rebuilds LaunchServices (normal). |
| **One-Click Restore** | ✅ Available | `tools/restore-ios-20261221.sh`: bootloader flashes `modem + vbmeta(verity/verification off) + vbmeta_system + boot` → `reboot fastboot` → fastbootd flashes 17 critical 13.1 partitions + `boot` + `userdata`; paths overridable. |
| **Display (1080×2400 panel)** | ✅ Verified (900E open) | Logical 1125×2436@3x (375×812 pt); `kebab_display_method_post` selector 8 overrides dimensions, `kebab_swap_present` scales to 1080×2400; green flicker / stale frame fixed in inst958. |
| **Backlight / Brightness** | ✅ Verified | DSI0 TPG sends MIPI DCS `0x51` 11-bit dimming (0..2047, 430 nit panel); metaclass masquerades as `AppleARMBacklight` into CoreBrightness. Constraints: min brightness must not go fully black when unlocked; fully off after lock. |
| **Touch / Buttons** | ✅ Usable (lag remains) | `kebab_touch.c` / `kebab_touch_tcm.c` (`kebab_touch=2`); power, volume-down and volume-up (GPIO6 fix) work; touch lag / animation frame drops remain. |
| **Speaker Audio (2×TFA9874 + ADSP)** | ✅ Verified | `kebab_adsp.c` + `kebab_amp.c` + `kebab_audio.c` + userland HKAudio HAL; boot audio self-test disabled (inst934). |
| **Battery / Charging** | ✅ Verified | inst973 merged upstream same-device approach (PM8150B FG + `LMIPowerSource`); on 2026-12-27 charging rose 80% → 81% and kept rising. Charging-bolt overlap refresh glitch is cosmetic and still open. |
| **Wallpaper / Status Bar** | ✅ Fixed | Wallpaper changes normally; the status bar `rdar:45025538` red strip is gone. |
| **Torch** | ✅ Verified (inst1048) | `torch.dylib` injected into `mediaserverd` (`KEBAB TORCH: init ... set 850 rc=0`); Control Center torch toggles normally. Root cause was the sandbox denying the dylib `prot=5` mmap (`macerr=1`), fixed by kernel MAC allowlisting. |
| **System Clock / NTP** | ✅ Verified (inst1048) | `timefix.dylib` injected into `configd` (`KEBAB NTP: helper loaded pid=35`, `time.apple.com unix=... set_rc=0`); system time auto-syncs once online. |
| **QCA6390 Wi‑Fi / Connectivity Verdict** | ✅ Driver, data path and verdict pass | Settings→Wi‑Fi opens instantly, toggle works, scans and joins WPA2. The old "No Internet Connection / hollow icon / apps offline" was rooted in the **system date/time stuck at the fixed `kebab_qsee_utc`**, failing TLS and the connectivity verdict; gone after NTP was fixed. |
| **Safari / WebKit** | ❌ Open (next target after 900E) | Pages all black / hang, occasionally respring. inst1050 snapshot: WebKit.GPU (pid 358) mostly idle → no usable `MTLDevice`, render pipeline does not advance. Metal facade injection into WebKit.GPU hung (inst1036–1039), so `is_wk_gpu=0` since inst1040. Candidates: NativeMetal, slimmer facade, or debugging the old injection hang. |
| **Notification Center pull-down → black screen 900E** | ❌ Top priority (bisecting) | 0.3–1 s after pull-down (not power-key lock), screen goes black, every thread's log stops with no panic, ~14–15 s later the watchdog resets into `05C6:900E`. Ruled out: GPU SPI 300 IRQ (inst1055), GPROBE 2 s heartbeat (inst1056), `noteStall` actions (inst1057). inst1058 adds `kebab_swap_nocopy=1` + `kebab_gpu_nohangcheck=1` to separate CPU copy from GPU submit/wait paths. |
| **Built-in Apps / Icons / Widgets** | ✅ Mostly done | Icons restored; app extension chain working (AMFI 0x60 err=78 fix + LaunchServices loading `.appex`); widgets render. **Some apps still open blank.** |
| **System UI Details** | 🔄 Remaining | Keyboard globe key offset, Settings→Wallpaper "+" hang, UI clipping. |
| **UFS / Root Filesystem** | 🔄 Read OK, write pending | NativeUfs (LUN0 userdata APFS read mount); userland write path (`/private/var` rw) pending; `/usr/lib`, `/Applications` are EROFS at runtime. |
| **GPU (Adreno 650) + Metal** | 🔄 Partial | Kernel adreno650 stack + `libkebabmetal_facade.dylib` injected into backboardd; hardware composition online (`KEBAB SWAPT` stable); full Metal acceleration / 900E freeze open. |
| **System Sleep / Screen Off** | ⚠️ Not supported | Lock only turns off backlight; system does not sleep. |
| **Bluetooth (QCA6390 BT)** | ⬜ Not started | Only `kebab_bluetooth.c` skeleton (QUPv3 GENI backend). |
| **Camera (IMX686) / Mic / Haptics / Alert Slider** | ⬜ Not started | Mic (`/dev/hk-mic`, DMIC/TX macro/ASR) queued after Safari. |

### 2. Driver Origins & Upstream References

| Driver / Module | Role | Upstream Repository |
| --- | --- | --- |
| **OnePlus 8 iOS 16.5 reference line (HakiOS)** | Working Wi‑Fi on the same device, `IO80211Controller`/`IONetworkStack` userland, `net_test.m` diagnostics, display reference | [Evsio0n/instantnoodle-xnu](https://github.com/Evsio0n/instantnoodle-xnu) |
| **Redmi K30 Pro iOS 26 port** | Driver integration baseline (Adreno 650, PM8150 buttons/battery, QCA6390 Wi‑Fi, bilingual doc layout) | [luuu20309/k30pro-ios26-port](https://github.com/luuu20309/k30pro-ios26-port) |
| **Redmi K30 Pro iOS 18 port (same SM8250)** | QCA6390 `redwood_apple80211` Wi‑Fi driver, `lmi_wifi`/SMMU/RPMh reference | [luuu20309/k30pro-ios18-port](https://github.com/luuu20309/k30pro-ios18-port) |
| **Redmi K60 Pro iOS 26 port** | Parent framework, configd / `IPConfiguration` / mDNSResponder userland notes | [1527183723/k60pro-ios26-adaptation](https://github.com/1527183723/k60pro-ios26-adaptation) |
| **UniXNU NativeMetal** | Candidate native Metal userland (Safari / WebKit.GPU direction) | [UniXNU/NativeMetal](https://github.com/UniXNU/NativeMetal) |
| **Linux `ath11k`** | QCA6390 `ath11k` driver linked statically into XNU | Linux `drivers/net/wireless/ath/ath11k` |
| **FreeBSD LinuxKPI headers** | Headers needed to build `ath11k.o` | FreeBSD `src.txz` |

### 3. Local Build Artifacts (Not Distributed)

| Artifact | Local file | Size | SHA16 / Notes |
| --- | --- | --- | --- |
| **Latest built boot image (inst1058, pending)** | `boot-instantnoodle-inst1058.img` | `71,041,024` B | `77d27889d3d88cd8` |
| **Currently flashed boot image (inst1057, 900E in test)** | `boot-instantnoodle-inst1057.img` | `71,041,024` B | `6e8ddc63694b31b0` |
| Earlier boot images | `inst1056` / `inst1055` / `inst1054` / `inst1053` / `inst1052` / `inst1051` / `inst1050` / `inst1048` | `71,041,024` B | `c0cfab2dd97b9ab0` / `ae87b00e28de56d3` / `d61e04b79406b05a` / `a0882e7ae1475c6a` / `fda60d9441fdde9b` / `126b195336dd6250` / `f8ef03c0d1c45a28` / `bbd06c46f19f2996` |
| **Current userdata (flashable sparse image)** | `651f-wififix3.simg` | `9,365,917,720` B | — |
| **Root working image (raw APFS)** | `651f-root.img` | `11,999,997,952` B | — |
| **ADT (chip-id / unique-chip-id zeroed)** | `adt-instantnoodle.dtb` | `20,232` B | never write a non-zero chip-id back |

### 4. Build & Packaging Scripts

Self-written build/packaging/patching/capture scripts (sources only, no binaries or blobs) live in [scripts/](scripts/README.md): `build-inst.sh`, `build-ios16-run.sh`, `rebuild-boot.sh`, `build-timefix.sh`, `build-torch.sh`, `build-wfprobe.sh`, `build-facade.sh`, `build-hkaudio.sh`, `make-payload-fat.py`, `verify-payload-fat.py`, `patch-donor.py` + `donor-patches.txt`, `mk_sparse_stream.py`, `mk_sparse_diff.py`, `adt-set-prop.py`, `serial-stamp.py`, `usb-cmd.py`. All paths are normalized relative to the project root and can be overridden via `MBOOTIMG` / `XNUDEPS` / `PYTHON`.

> Full status, torch/NTP/Wi‑Fi fixes and the 900E bisection: [docs/STATUS-2026-12-27.md](docs/STATUS-2026-12-27.md) (Chinese).
