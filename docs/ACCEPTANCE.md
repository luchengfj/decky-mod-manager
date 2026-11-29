# ACCEPTANCE.md — Definition of Done (DoD) for the MVP

> **PIVOT — selection B (2026-11-14, m03746「全部批准」).** 本文档现含**两个**验收对象：
> **PART I**（新建、当前活动）= 星露谷 / SMAPI detect-only；**PART II**（历史、逐字保留）
> = 原 RimWorld MVP（selection A）。原 G3（RimWorld 294100）**仍 `OPEN`、未被替换、
> 未写 `CLOSED`、仍 NOT SHIPPABLE**；PART I 是另建的独立验收对象，**不构成对原 G3 的签核**。
> 依据 [VERIFICATION.md](VERIFICATION.md) §A–§H（原样保留）与新 §I。
>
> **状态纪律**：本轮未翻转任何 `V#`/`F#` 状态字、未写任何 `CLOSED`、未回填历史快照表；
> `V1` 仍是唯一 `CLOSED`，`V2`–`V20` / `F1`–`F3` 全 `OPEN`，G3 整体仍 `OPEN`。
> 新 §I 与 PART I 内所有条目一律 `DEVICE` / `OPEN` / 待执行。
>
> **诚实边界**：PART I 的 11 项手柄操作、真实 SMAPI 载入、`.mm_deployed` 共存只读、
> 真实 `manifest.json` 写回**仍无真机真值**；本机 46/46 用例（33 RimWorld 回归 +
> 13 Stardew 合成树）只是后端逻辑回归，不是 device-side DoD 签核。前端 F 组
> （Deck 上 `tsc --noEmit` + `rollup -c` → 新 `dist/index.js` → 重打 ZIP → 真机加载）**待执行**。

---

## PART I — 星露谷 / SMAPI detect-only MVP 验收对象（selection B，当前活动）

> 来源：m03703「B」+ m03746「全部批准」（19 项 #1–#19 按 A→E 执行）。
> 对象：Stardew Valley **AppID 413150**，SMAPI 作为**用户已装**的 external launcher，
> 插件**只检测不安装**；`state_mutator.strategy = file_drop`（无 state file / 无
> `ModsConfig.xml` / 无 `<activeMods>` / 无 Core）；`install ≡ enable`（目录在 `Mods/`
> 下且含 `manifest.json`）；`enable_disable = false`。
> **第一版不做什么**：不装 SMAPI、不改 Steam 启动选项、不写 Proton pfx / 不做 DLL
> override、不联网 / 不接 Workshop / 不跑 `.exe` 安装器、不做依赖/排序求解、不自动改
> 第三方 mod manager 的部署、不提供独立可逆 enable/disable 开关、不宣称全游戏通用一键装。

### §B.1 — 11 operations that must work with D-pad + A/B only

Forbidden everywhere (unchanged from selection A): hover, drag-drop, long-press,
right-click, scroll wheel, touch, trackpad, gyro, Steam/X/Menu keys. Only the
optional OSK path box may use the on-screen keyboard.

**Deviation, and its retraction (Round 89):** 这里原本写着 selection A 的 op #5
「Enable/disable 单行可逆切换」在 file_drop 下**不存在**（`enable_disable=false`；UI
隐藏 Toggle 按钮，`ModRow` 显示 `Installed` 而非 `Enabled/Disabled`）。**那段话已经
过期，Round 89 在真机上推翻它**：

- `registry/games/stardew.json` 的 `capabilities.enable_disable` 现为 **`true`**；
- `src/index.tsx:1700` 的 `const canToggle = fd ? !!caps.enable_disable : true;` 因此
  会渲染开关，`ModRow` 也确实按 `Enabled/Disabled` 显示；
- 设备实测（Round 89，`Stardew Valley`）：`set_enabled(uid, false, true)` 把
  `Mods/r89.probe.write` 移到 `.decky-disabled/r89.probe.write`；
  `set_enabled(uid, true, true)` 再移回来。文件夹换父目录，零删除。

所以 op #5 **存在且已在真机上验证过**。op #6（卸载 → 隔离区）与 op #7（回滚）仍然是
另外两个独立动作，不是它的替代品。

| # | Operation (selection B) | Gamepad requirement | Where implemented | Status |
| --- | --- | --- | --- | --- |
| 1 | Open QAM → plugin tab; first focusable element auto-focused | `…` → D-pad → A | `src/index.tsx` (`<Focusable autoFocus>`) | **DEVICE** |
| 2 | Browse Inbox (list local ZIPs) | Up/Down; A preview; B back | `openInbox()` + `Modal.showListModal` | **DEVICE** |
| 3 | Import + confirm = **install ≡ enable**; shows W2 absolute path + SMAPI detection line; **no W1** | A "Import" → ConfirmModal → A confirm / B cancel | `inspectAndImport()` → `runTwoPhase()` → `showConfirm` | **DEVICE** (confirm payload LOCAL-OK) |
| 4 | View installed SMAPI mods list (status `Installed`, Toggle hidden) | Up/Down; A details; B back | `ModRow` (`canToggle=false`) + `showModDetail()` | **DEVICE** |
| 5 | View mod details (UniqueID / Name / Version / Minimum SMAPI API / Author; file_drop note) | A details; B back | `showModDetail()` (fd branch) | **DEVICE** |
| 6 | Uninstall + confirm (= disable; moves dir to quarantine, does not delete) | A → ConfirmModal (exact UniqueID) → A / B | `doUninstall()` → two-phase | **DEVICE** (backend LOCAL-OK) |
| 7 | Rollback + confirm (= re-enable; `os.replace` dir back from quarantine) | D-pad to History → A pick txn → ConfirmModal → A / B | `openHistory()` → `confirmRollback()` | **DEVICE** (backend LOCAL-OK) |
| 8 | Read / dismiss error | D-pad scroll long text; A or B closes; code + short hint + log path; **no traceback** | `ErrorView` / `showErrorModal` | **DEVICE** |
| 9 | Refresh | focusable "Refresh" → A; busy state; auto-rescan on tab focus (re-detect loader / launch options / external manager) | `doRefresh()` → `StardewEngine.status()` | **DEVICE** |
| 10 | (optional) OSK path input | A focus → Steam OSK → B/Enter submit; fully skippable | `ImportBox` (`TextField`) | **DEVICE** (⚠️ V3 props) |
| 11 | **State survives leaving + reopening the QAM tab** | proven via journal + `Mods/` dir on disk, NOT React state | `journal.py` + `StardewEngine.status()` reload | **LOCAL-OK** (synthetic tree rereads; device re-open **DEVICE**) |

**Read-only posture gate (applies to ops #3/#6/#7):** 当检测到
`Mods/.mm_deployed` 或 `GAME_ROOT/Mods_Core`（Amethyst VFS/符号链接部署）时
`status().state.read_only = true`，UI 显 **READ-ONLY** 横幅；上述三个写操作一律返回
`E_EXTERNAL_MANAGER`（零写入、零破坏、可逆）。缺失 SMAPI → `E_LOADER_MISSING`；启动
选项未指向 SMAPI → `E_LAUNCH_OPTIONS_MISSING`（`unknown` 非致命）。**这些失败步骤的
错误提示必须可在手柄下读到**（见 §B.2）。

Focus / dialog requirements: 与 selection A 相同（deterministic focus order、A 激活、
B 总能返回/关闭、破坏性确认默认聚焦 Cancel、无焦点陷阱、长文 D-pad 滚动、可见焦点环、
操作后回到已知锚点并保留可读的 "Last result"）。→ `Modal.tsx` / `ConfirmModal.tsx`
（`targets` 中 null 的 W1 行被过滤）/ `ModRow.tsx` / `src/index.tsx`。**Status: DEVICE**。

### §B.2 — Error-prompt coverage (50 codes, from `deckymod/errors.py`)

Unified envelope `{ok, code, message, detail, data, rollback_available, log_path, ts}`
(unchanged). 当前 `ERRORS` = **50 码**：原 46 码 + 4 个星露谷新增码。5 个原码文案
已中性化（`E_GAME_NOT_FOUND` / `E_GAME_AMBIGUOUS` / `E_CAPABILITY_DISABLED` /
`E_GAME_RUNNING` / `E_FLATPAK_PERMISSION` 去掉硬编码 "RimWorld / AppID 294100 /
RimWorld MVP only"）。**4 个 `rollback=True` 默认码不变**：
`E_VERIFY_FAILED` / `E_OP_FAILED` / `E_RECOVERY_PENDING` / `E_ROLLBACK_FAILED`。
`error_codes()` RPC 返回 `count == len(ERRORS) == 50`（本机 46 用例已断言）。

**4 个新增码（selection B）**

| Code | Message (short) | Cat | RB | St |
| --- | --- | --- | --- | --- |
| `E_LOADER_MISSING` | SMAPI was not detected. This plugin does NOT install SMAPI; install it yourself or fix the launch options. | environment | – | LOCAL-OK (synthetic) / DEVICE |
| `E_LAUNCH_OPTIONS_MISSING` | The Steam launch options do not point at SMAPI. This plugin does NOT edit launch options. | environment | – | LOCAL-OK (synthetic) / DEVICE |
| `E_EXTERNAL_MANAGER` | Another mod manager owns this Mods folder (symlink deployment detected). Read-only mode: install/enable/uninstall/rollback are refused to avoid damaging it. | safety | – | LOCAL-OK (synthetic) / DEVICE |
| `E_MANIFEST_UNSAFE` | The SMAPI manifest.json is missing required fields or has an invalid UniqueID. | import | – | LOCAL-OK (synthetic) / DEVICE |

**失败步骤 → 必须覆盖的错误提示**（每条都须：显示 code + 短消息 + log path、
A/B 可关闭、无 traceback、constraint 类消息不含 `steamos-readonly disable` / `sudo` /
`flatpak override`）：

| 失败步骤 | 必须出现的码 | 备注 |
| --- | --- | --- |
| 后端 / 桥不可达 | `E_BACKEND_UNREACHABLE`, `E_BRIDGE`, `E_UNKNOWN` | 同 selection A |
| 游戏 / 库定位 | `E_GAME_NOT_FOUND`, `E_GAME_AMBIGUOUS`, `E_FLATPAK_PERMISSION` | 文案已中性化 |
| **detect-only 前置（新增）** | `E_EXTERNAL_MANAGER`, `E_LOADER_MISSING`, `E_LAUNCH_OPTIONS_MISSING` | 只读零破坏 / 不装 loader / 不改启动选项 |
| 游戏运行中 | `E_GAME_RUNNING` | 真机 V20/S12 待验 |
| 本地导入 / 包校验 | `E_INBOX_MISSING`, `E_INBOX_EMPTY`, `E_INBOX_UNREADABLE`, `E_PATH_INVALID`, `E_PATH_ESCAPE`, `E_NOT_ALLOWED_ROOT`, `E_BAD_ARCHIVE`, `E_ZIP_SLIP`, `E_ZIP_BOMB`, `E_DUPLICATE_ENTRY`, `E_UNSAFE_ENTRY`, `E_MANIFEST_MISSING`, `E_MANIFEST_INVALID`, `E_MANIFEST_UNSAFE`, `E_ID_INVALID`, `E_FIELD_MISSING` | `.dll/.so/.dylib` **放行**；8 类 `.exe/.msi/.bat/.cmd/.ps1/.scr/.com/.jar` + 全部结构防护**保留** |
| 冲突 | `E_DUPLICATE`, `E_FILE_COLLISION` | UniqueID / 目录名 |
| 文件系统 / 权限 | `E_ACCESS`, `E_READONLY_FS`, `E_NO_SPACE`, `E_CROSS_DEVICE`, `E_FS_NO_POSIX`, `E_ROOT_OWNED`, `E_STAGING_IN_MODS`, `E_INODE_MISMATCH` | 真 errno 待 DEVICE |
| 事务 / 恢复 | `E_VERIFY_FAILED`, `E_OP_FAILED`, `E_RECOVERY_PENDING`, `E_ROLLBACK_FAILED`, `E_QUARANTINE_FULL` | 4 个 RB=True |

**不适用范围（诚实声明）**：state-file 类码 `E_CORE_MISSING` / `E_STATE_CORRUPT` /
`E_STATE_EXTERNAL` / `E_STATE_MISSING` / `E_STATE_OWNED` / `E_STATE_SYMLINK` 是
**RimWorld 专属**（无 state file），在本验收对象里**不可达**；它们仍留在 50 码表中供
PART II 原对象与 33 个历史回归用例使用。

### §B.3 — detect-only hard constraints (self-certified, LOCAL-OK code + data)

| Constraint | Evidence | Status |
| --- | --- | --- |
| 不默认关闭 SteamOS 只读 | `requires_readonly_toggle:false`；`EROFS`→`E_READONLY_FS`「no files were changed」；无 `sudo` | **LOCAL-OK** |
| 不假设 root | `resolve_user()` 回退到 `geteuid()`；`chown` 仅当 `euid==0`；`requires_root:false` | **LOCAL-OK** |
| 不宣称全游戏通用一键装 | `active_game:"stardew"`；`max_enabled_games_in_mvp:1`；rimworld/factorio/valheim = `planned` + capability gate | **LOCAL-OK** |
| **不装 SMAPI / 不改启动选项 / 不写 Proton pfx** | `registry/loaders/smapi.json` `status:"detect_only"` + `install_policy:"NEVER_INSTALL"` + `launch_options_policy:"MUST_ALREADY_BE_SET_BY_USER"`；`proton_prefix=None`；无 DLL override | **LOCAL-OK** |
| **第三方 manager 共存零破坏** | `.mm_deployed` / `Mods_Core` → `E_EXTERNAL_MANAGER` 只读；不搬移符号链接、不改其部署 | **LOCAL-OK** |
| 仅本地导入 | 无网络 / Workshop / `.exe` 安装器；staging/quarantine 为 `Mods/` 兄弟目录 | **LOCAL-OK** |

### §B.4 — Sign-off checklist (real device; all OPEN)

> **rev 口径**：本节及下方 additive 段中的 `goal-221c8ac6` 指 **rev3**（用户追加
> 「团队分工合作」后的当前权威修订）；实施期曾为 rev2。`factorio.json` 内
> `note` 字符串里的 `rev2` 是**当时写入的描述符字面值**，因该文件被打进最终 ZIP、
> 为保持交付物 byte-exact 未回改；两处 docs 已统一为 rev3，不构成状态字变更。

- [ ] **F 组**：Deck 上 `pnpm install --frozen-lockfile` + `tsc --noEmit`（strict 零错误）+ `rollup -c`（官方 `@decky/rollup`）→ 新 `dist/index.js` — **待执行**
- [ ] 重打 ZIP + 真机加载：`main.py::_make_engine()` 分派到 `StardewEngine`，`status()` 返回 `game.appid=413150`、`paths.w1_state_file=null`、`state.strategy="file_drop"` — **待执行**
- [ ] §B.1 全部 11 项手柄操作逐项验收（QAM、焦点、B 可关闭、busy 态）
- [ ] 真机检测行准确（SMAPI 在位 / 启动选项已设 / external-manager 标记）
- [ ] 只读模式实测：置 `.mm_deployed` / `Mods_Core` 后 op #3/#6/#7 全返 `E_EXTERNAL_MANAGER`、无文件改动
- [ ] 真实 SMAPI 模组 ZIP（单根 `strip_single_root` + `manifest.json` UniqueID + `.dll`）导入后游戏内确实载入
- [ ] §B.2 错误提示抽检：`E_EXTERNAL_MANAGER` / `E_LOADER_MISSING` / `E_LAUNCH_OPTIONS_MISSING` / `E_UNSAFE_ENTRY` / `E_ZIP_SLIP` / `E_DUPLICATE` / `E_FILE_COLLISION` / `E_GAME_RUNNING` / `E_READONLY_FS` / `E_ROLLBACK_FAILED`
- [ ] 原 G3（RimWorld 294100）**仍 `OPEN`**，未被本对象签核/闭合

Until every box is ticked, the build is **"implemented + backend self-tested (46/46
synthetic-tree tests); device acceptance OPEN; original G3 OPEN"**.

**Additive device evidence (2026-11-14; 不勾选上方任何 checkbox、状态字不动)
— 历史快照（selection B 首版 / §I.7，已被下方 Steps 1–4 段的更新交付物取代）.**
> 说明：本段记录的 `dist/index.js` 44934 B / `80cde69d…` 与 ZIP 96874 B /
> `a22abe3e…` / 29 entries 是**当时的历史快照**，保留不改；当前权威交付物见下方
> 「Additive evidence — Steps 1–4」段与 [VERIFICATION.md](VERIFICATION.md) §J.6。
以下均为 Deck（SteamOS 3.9.5 holo，deck-helper 终端 API `http://{{DECK_IP}}:{{HELPER_PORT}}`）
上**终端/后端层**真值：直接 `python3` 调用 `StardewEngine`，**无 Decky runtime、无 QAM、
无手柄、无真实 SMAPI 游戏内载入、无已部署插件加载**。详见
[VERIFICATION.md](VERIFICATION.md) §I.7。**不构成 §B.1 手柄 DoD 签核**；
`V1` 仍唯一 `CLOSED`，G3 仍 `OPEN`，所有 checklist 仍 `OPEN`。

- **F 组 Deck 严格构建已完成**：`tsc --noEmit`（strict 零错误）`TSC_EXIT=0`、
  `rollup -c` `ROLLUP_EXIT=0` → 新 `dist/index.js` **44934 B / `80cde69d…`**（旧
  RimWorld `878eb3ce…`）；`pnpm install --frozen-lockfile` `FROZEN_EXIT=0`（lockfile
  sha 未变）；重打 **ZIP 96874 B / `a22abe3e…` / 29 entries**。已下载回本机
  `C:\ai\SD\dist\index.js` 与 `C:\ai\SD\DeckyModManager-0.1.0-mvp.zip` byte-exact。
  **部署目录 root:root 755 未动**（不假设 root / 不热替换），新 ZIP 在 Deck
  `Downloads/` 供用户经 Decky UI 装载。
- **Deck 真 Linux Python 3.14.6 后端**：`Ran 46 tests OK`、`compileall RC=0`、
  `len(ERRORS)=50`、`active=stardew` / `enabled=['stardew']` / `appid=413150`。
- **真机只读 `status()`**：`game.appid=413150`、`w1_state_file:null`、
  `strategy:"file_drop"`、25 个真实 SMAPI mod 目录、`loader_detected:true`、
  `launch_options:"set"`、**`external_manager:true → read_only:true`**（Amethyst
  `.mm_deployed` 正确触发零破坏门禁）。
- **真机零破坏门禁证明**：`install` / `uninstall` / `rollback` 三个写 RPC 全返
  `code:"E_EXTERNAL_MANAGER"`；`Mods/` 树签名前后一致（`cb495ff9…`）、staging/
  quarantine 未创建、`ZERO_DAMAGE True`（`h_637e6c30_result.txt`）。

仍未覆盖（仍 `OPEN / DEVICE`）：11 项手柄/QAM/焦点、真实 SMAPI ZIP 导入后游戏内
载入、已部署插件经 Decky Loader 加载、真实 errno 故障注入、手柄可读错误抽检 ——
由用户与真机 UI 完成，本轮不勾选、不代替。

**Additive evidence — Steps 1–4 (`goal-221c8ac6` **rev3**（实施期 rev2、当前权威 rev3，
用户追加「团队分工合作」）；2026-11-14；
不勾选上方任何 checkbox、状态字不动、不新增 `CLOSED`).**
详见 [VERIFICATION.md](VERIFICATION.md) §J。范围 = 汉化 / 只读 mod 列表 /
`ManifestParser` 抽象 / 第二游戏可插拔；**Step 5 写回闭环明确 `OUT OF SCOPE`**。
证据均为 `LOCAL`/`SYNTH`/`BUILD`/`DEVICE`（终端/后端层），**无 QAM / 无手柄 /
无已部署插件加载**，不构成 §B.1 手柄 DoD 签核。`V1` 仍唯一 `CLOSED`，G3 仍
`OPEN / NOT SHIPPABLE`。

- **Step 1 汉化**：`src/i18n/{en,zh-CN}.json` 各 208 键（初版 206 → 团队复核补 2 键；
  含 50 `ERR_E_<CODE>` 错误码键 + `ERR_TITLE`/`ERR_BACKEND_UNREACHABLE` 两展示键，
  共 52 个 `ERR_` 前缀键）+ `i18n.ts`
  的 `t()`；前端 8 文件 + `api.ts` 全量接 `t()` 零硬编码 UI 文案；`@rollup/plugin-json`
  已是传递依赖 → 分支 A，不改 `package.json`/`rollup.config.js`/`pnpm-lock.yaml`。
  `BUILD`：strict `TSC_EXIT=0` / `ROLLUP_EXIT=0`；bundle 抽查含「仅本地导入」/「星露谷」/
  `MODLIST`/`ERR_` 文案。**QAM 中文目视 + 手柄可读性仍 `OPEN / DEVICE`**（需用户经
  Decky UI 装载新 ZIP 后确认）。
- **Step 2 只读 mod 列表**：`status().state.mods` 加性扩展为逐目录解析的
  Name/Version/Author/依赖/缺依赖/重复 UniqueID/parse_error；`openModList()` 只读视图
  无写按钮；单目录坏 manifest 隔离不 abort、零写入、零破坏。**`DEVICE` 真机**：27 目录中
  25 解析成功、`read_only:true` / `external_manager:true` / `launch_options:"set"`、
  `ZERO_DAMAGE True`（`MODS_SIG` 前后一致）、`DUPLICATE_IDS []`。真实社区 manifest 的
  JSONC 方言（`/* */` 注释 / 尾随逗号 / `UniqueId` 大小写）经通用 `json_dialect`+
  `field_aliases`（零字段名硬编码）修复后 `PARSE_ERROR_COUNT 10 → 2`（剩 2 个是真正无
  manifest 的安装脚本目录），GMCM 误报依赖消除；**剩余 16 项 `MISSING_DEPENDENCIES`
  是真实缺失/内容包宿主引用，只提示不求解不安装**。
- **Step 3 `ManifestParser` 协议**：新建 `deckymod/manifest.py`；`StardewEngine`→
  `FileDropEngine`（保留别名）；`main.py` 按描述符 `engine` 键工厂分派；引擎/解析层
  运行时硬编码游戏字段名 `0` 命中。11 位置参数 RPC / 50 错误码 / 4 rollback=True /
  RimWorld 33 用例行为不变。
- **Step 4 第二游戏可插拔**：`factorio.json`（`info.json` 字段名与 SMAPI 全不同）用同一
  `JsonMapParser`，`force_read_only:true`；`tests/test_parser_pluggability.py` 8 例
  合成树证明「加游戏只改描述符 JSON、引擎无 `if game==` 分支、4 写 RPC 全
  `E_CAPABILITY_DISABLED` 且零破坏」，**不是真游戏写回签核、不闭 G3**。
- **`BUILD` 实施轮交付物（历史快照，已被下方 Track B 段取代）**：`dist/index.js`
  **90110 B / `14e5064d…`**；Deck 全套 `Ran 59 tests OK`；重打
  **ZIP 120685 B / `26958e47…` / 30 entries**
  （实施轮版 = 团队复核发现 i18n 漏译后修复重构建；版本链 119412 `20e57d2e…` → 120630
  `721cf6d2…` → 120624 `c0bd5091…` → 120685 `26958e47…`，详见
  [VERIFICATION.md](VERIFICATION.md) §J.6），下载回本机 byte-exact，含
  `manifest.py`/`stardew.json(jsonc)`/`factorio.json`。部署目录 root:root 755
  **未动**，新 ZIP 在 Deck `Downloads/` 供用户经 Decky UI 装载。
- **Step 5 `OUT OF SCOPE`**：install/uninstall/rollback 写回、真实 errno 故障注入、
  真实 SMAPI ZIP 游戏内载入、4 项写手柄 DoD —— 当前真机 `read_only:true`（Amethyst
  外部管理器门禁正确生效），本 goal 不执行、不勾选、不写 `CLOSED`。
- **Track B 补 3 汉化 GAP（2026-11-14 Round 2；纯证据回写，不勾选任何 checkbox、
  状态字不动、不新增 `CLOSED`）**：`confirm_text`（后端 5 站点加 `confirm_key`+
  `confirm_vars`，`confirm_text` 英文原样保留，前端 `ConfirmModal` 走 `t()`）、
  `known_limitations`（描述符新增 `known_limitation_keys`，两引擎 `status()` 加性透传）、
  错误码弹窗 DATA（`categoryText()`/`errorText()` + 13 个 `CAT_*` 键）；两字典 208→230 键、
  删 2 死键。逐字证据见 [VERIFICATION.md](VERIFICATION.md) §J.9：
  `TSC_EXIT=0`/`ROLLUP_EXIT=0`、`Ran 59 tests OK`、真机只读 `read_only true`/
  `MOD_COUNT 27`/`ZERO_DAMAGE True`/`MODS_SIG 3c073807…` 前后一致；新 `dist/index.js`
  **96224 B / `ee218850…`**、新 **ZIP 123341 B / `23d0efa2…` / 30 entries** byte-exact。
  **诚实边界**：`read_only:true` 下写弹窗被 `E_EXTERNAL_MANAGER` 拒绝 → confirm_text 中文
  无法 QAM 目视，本节只证字典/类型/bundle；QAM 中文与手柄目视（完成标准 (a)(b)）
  仍 `OPEN / DEVICE`，需用户经 Decky UI 装载**本节新 ZIP** 后目视；Track C（path resolver
  重构）独立门控**未执行**；Step 5 写回 `OUT OF SCOPE`；原 G3 仍 `OPEN / NOT SHIPPABLE`；
  `V1` 唯一 `CLOSED`。**不勾选 §B.4 任何 checkbox、不调用 `update_goal(complete)`、
  不宣称 goal 完成**（完成标准 (a)(b) 的 QAM 中文 / 手柄目视仍 `OPEN / DEVICE`）。



> **加性注记 — Track A agent 侧 CDP 取证（2026-11-14；不改上方 Track B 历史快照、状态字一律不动）**：
> 上方 Track B 段末「QAM 中文 / 手柄目视仍 `OPEN / DEVICE`、不宣称 goal 完成」是 **Track B 轮快照**。
> 之后用户 m06789 选「1」→ 真实 Steam Deck / Game Mode / Steam CEF（全 target `lang:"zh-CN"`）下
> 由 agent 用只读 CDP 抓到插件 React 树挂载后的 DOM `innerText`：主内容页全中文（标题 /
> SMAPI 检测行 / READ-ONLY 横幅 / 约束 / 已知限制 6 `LIMIT_*` / 6 个操作按钮 / 已安装的星露谷 MOD（0）），
> 两个弹窗（渲染在 `Steam 大屏幕模式` CEF target，非 `QuickAccess_uid2`）逐字中文全文 =
> `检测到的 MOD（只读，27）` + 27 行 `名称 · 版本 · 作者` + 逐 mod `缺失依赖：` + 2 处
> `E_MANIFEST_MISSING` + 全局 16 项缺依赖 + 无写按钮，以及 `错误码（50）` + 50 条
> `E_* · 中文分类` + 中文消息 + 13 `CAT_*`。逐字证据与方法见
> [VERIFICATION.md](VERIFICATION.md) §J.10 与本目录 `QAM_VISUAL_CHECK.md` 末尾「agent DOM 证据表」附录。
> **(a)(b) 裁定**：达成（`device-rendered-text` 口径）/ PARTIAL（人眼目视口径）；10 项中 1/3/4/5/6/7/8
> PASS、2 PARTIAL（`:78` 含裸英文值）、9 PARTIAL/BLOCKED（焦点/按键不可证）、10 PARTIAL（重渲染仍中文
> 但「退出标签再进」未单独执行）。**口径上限 = 真机 `vis:visible` CEF target 渲染的中文 DOM 文本被逐字捕获**，
> 非人眼手柄目视（无截图 / 不记按键 / 无用户逐项 PASS-FAIL 贴回）。
> 决定性阻塞已解除、goal 客观范围实质达成；**但用户选的是选项「1」非「2」、未显式授权
> `update_goal(complete)`**，故本注记**不勾 §B.4 任何 checkbox、不写 `CLOSED`、不调
> `update_goal(complete)`、不宣称 goal 完成**，goal 保持 `active`，待用户一句显式授权后收口。
> 常驻边界：CDP DOM ≠ 人眼目视；`read_only=true` 下写 confirm 弹窗（`CONFIRM_*`）被
> `E_EXTERNAL_MANAGER` 拒绝、中文不可 QAM 目视；Step 5 写回 `OUT OF SCOPE`；Track C 独立门控未执行、
> 须单独批准；原 G3（RimWorld 294100）`OPEN / NOT SHIPPABLE`；hash↔已加载包仅 MEDIUM 推断
> （保留「byte-exact 必要非充分」，不写「已证明加载包=ee218850」）；`V1` 唯一 `CLOSED`、
> V2–V20/F1–F3 全 `OPEN`；端点 `:{{HELPER_PORT}}`(S9)/V8(S10) 只报告、待用户显式裁决。
---

### §B.5 — 分辨率目视验收（Round 83 新增；全部 `DEVICE` / `OPEN`）

> **为什么单列一组**：上面 §B.1 的 11 项验的是「手柄能不能操作到」，
> §B.4 验的是「功能对不对」。**没有一项验「在两个目标分辨率下看得对不对」**——
> 这正是用户从 Round 30 起反复报的「分辨率问题 / 贴图位移」，
> 也是本轮 px→rem 重构**不能**自动解决的部分（见
> [PANEL_LAYOUT.md](PANEL_LAYOUT.md) §7）。
>
> **状态纪律**：本节新增项一律 `DEVICE`，不写 `CLOSED`，不勾 `[x]`。

**两个目标分辨率**（Steam Deck 原生 + 外接屏）：

| # | 分辨率 | 怎么到达 | 检查什么 | 状态 |
| --- | --- | --- | --- | --- |
| R1 | **1280×800**（Deck 原生） | Game Mode 默认，不接外屏 | 面板不横向溢出；三个切换标签等高；badge 槽在空/非空时同高；焦点环贴住按钮本体 | **DEVICE** |
| R2 | **1920×1080**（外接 / 桌面模式） | 接 HDMI 屏或桌面模式改分辨率后进 QAM | 同 R1；另外确认文字没有因为根字号变化而错位（这是 rem 改造唯一可能改变行为的地方） | **DEVICE** |
| R3 | 分辨率**热切换** | 在 QAM 打开的状态下改分辨率（或拔插 HDMI） | 重开后布局不残留旧尺寸；不出现「贴图位移」 | **DEVICE** |
| R4 | 长文本不撑宽 | 打开「约束 / 已知限制」段与任一长路径确认框 | 中文长句在行内换行，不把行撑出面板右缘 | **DEVICE** |

**为什么这四项必须由人做**：布局只在真机渲染时存在。本机所有布局结论都来自
CDP 抓的 DOM 文本，`tests/test_panel_layout_rules.py` 与
`tests/test_style_units.py` 钉的是**结构**（覆盖没被写回去、单位没退回 px），
不是**观感**。测试通过 ≠ 有人看过屏幕。

**已排除的可能**（本轮审计结论，不需要真机重复验证）：
- 代码里 **0 张图片、0 处 `position: absolute`** → 不存在「贴图」可位移，用户
  看到的位移是焦点环/底图与按钮盒子脱钩，Round 81 已修根因。
- `src/` 下**已无任何 px 字号/间距**（`tests/test_style_units.py` 逐文件断言），
  所以 R2 若仍有错位，原因不在单位，应往 Steam 自身的 `DialogButton` 几何查。

### §B.6 — Round 84 新增控件的目视验收（全部 `DEVICE` / `OPEN`）

> Round 84 修的是「功能缺口」，但其中四项新增了面板上的东西：API key 输入框、
> 归档选择列表、删除游戏确认框、依赖批量安装确认框。结构有测试，
> 观感没有。状态纪律同上：`DEVICE`，不写 `CLOSED`。

| # | 控件 | 怎么到达 | 检查什么 | 状态 |
| --- | --- | --- | --- | --- |
| K1 | ~~API key 输入框~~ | — | **Round 88 删除了这个控件**（连同整套 key 功能，见 §B.7）。此项作废，不再验收 | **VOID** |
| K2 | 归档选择列表 | 导入一个含两个 mod 的 ZIP | 列表项显示 mod 名而非路径；选中后进入该 mod 的普通预览；**不会回到同一个选择列表**（这是本轮修掉的循环） | **DEVICE** |
| K3 | 删除游戏确认 | Games 区 → 任一行 → 删除 | 弹确认框而不是直接删；确认后结果文案说明现在接管的是哪个游戏 | **DEVICE** |
| K4 | 依赖批量安装确认 | 有可获取依赖时点「安装全部依赖」 | 先弹确认并写明数量；取消后不写盘 | **DEVICE** |
| K5 | ~~更新检查结果行~~ | — | **Round 88 删除了「检查 mod 更新」按钮**。想知道某个 mod 是否最新，打开它的 Nexus 页面看（那本来也是唯一能下载的地方） | **VOID** |

**未覆盖**：`.7z` + 归档选择（本机无 `7z` 二进制，`test_7z_listing_with_the_real_binary`
一直 skip），需要在 Deck 上另做一次，见 `docs/ARCHIVE_LAYOUT.md` §「Not proven」。

---

### §B.7 — Round 88 删除 key 之后的面板验收（全部 `DEVICE` / `OPEN`）

> Round 88 从「下载 MOD」区移除了 API key 输入框和 4 个可聚焦行。上面
> 算过这会让该区从约占 86% 降到约 45%（700px 视口），但**没人看过实际渲染**。
> 结构有测试（bundle 里 `ApiKeyBox` / `UPDATE_CHECK` / `api_key` 均 0 次），观感没有。

| # | 看什么 | 怎么到达 | 检查什么 | 状态 |
| --- | --- | --- | --- | --- |
| X1 | 「下载 MOD」区高度 | QAM → 下载 MOD | 整个区**不需要滚动**就能看完全部按钮；最后一个按钮下方留白不过分（说明确实腾出了空间） | **DEVICE** |
| X2 | 小字可读性 | 同一屏，看区块说明文字 | 11px 的说明文字在 1280×800 上手柄看仍可读；与正文（13px）层级仍分得开 | **DEVICE** |
| X3 | 删掉的两句没造成困惑 | Games 区只读态、导入框 | 「只读」这件事**仍被 `READ_ONLY_BANNER` 说清**（含原因）；绝对路径输入框的 placeholder 仍能让人明白该填什么 | **DEVICE** |
| X4 | 三个 Nexus 打开器 | 有 Nexus 域的游戏 → 任一模的作者页/搜索/列表 | 三处都真的打开浏览器页面；没有「要你填 key」之类的残留文案 | **DEVICE** |
| X5 | 没有孤儿错误句子 | 制造 `E_CAPABILITY_DISABLED`（例如对赛博朋克点归档选择） | 显示的是具体理由句（如「这台引擎会整包安装，因此无法从中挑一个 mod」），**不是**通用句、也不是空白 | **DEVICE** |

#### 这五项为什么仍是 `DEVICE`：一次实际的尝试与它的结论

2026-11-29 尝试过自己把它们做完，失败了，原因写在下面，免得下一个人重复。

**设备侧 CDP 是通的**。`192.168.66.191:8081/json` 列出 5 个 CEF target：
`Steam 大屏幕模式`（BPM 本体）、`QuickAccess_uid2`、`MainMenu_uid2`、
`Screenshots_uid2`、`notificationtoasts_uid2`，以及 `SharedJSContext`。
`.decky-probe/qam_cdp.py` 能连上每个 target 做 `Runtime.evaluate` 与
`Page.captureScreenshot`。

**但 `QuickAccess_uid2` 这个 target 永远是空的**：它的 URL 停在
`https://steamloopback.host/routes/login`，`body.innerText` 为 `""`。
QAM 面板只在**用户按下 `...` 键**时由 Steam 自己挂载进这个 target；
挂载之前它里面什么都没有，所以截图只能截到空白。

**试图绕过这个先决条件的四种办法，全部失败**：

| 办法 | 结果 |
| --- | --- |
| `SteamClient.URL.ExecuteSteamURL("open/quickaccess")` | BPM target 里 `SteamClient` 只有 `Browser`/`BrowserView`/`Compat`/`Input`/`OpenVR`/`Window`/`_internal`，**没有 `URL`**；SharedJSContext 里有 `URL` 但调用后进程重启且面板仍未挂载 |
| `Page.navigate` 到 `routes/quickaccess` | `net::ERR_SSL_PROTOCOL_ERROR`，target 落到 `http://error/`。**必须避免**——这个 target 被弄坏后 QAM 就真的打不开了，只能 `systemctl --user restart steam-launcher.service` 重建 |
| `uinput` 虚拟手柄注入 8 个候选键码（`BTN_BASE`…`BTN_MODE`/`BTN_SELECT`/`BTN_START`/`KEY_ESC`），每个按 0.15 s | 全部无反应。**根因**：`steam` 进程持有 2 个 `hidraw` fd，物理控制器是走 hidraw 读的，`/dev/uinput` 建的虚拟设备不在这条路径上 |
| `xdotool` 往 X11 发键 | gamescope 读 evdev，不读 X11 键盘队列；`xdotool` 返回 0 但无效果 |

**结论**：这台机器上「打开 QAM」的唯一可靠方式是**真人按 `...` 键**，
之后 CDP 就能截图并读 `innerText`。所以 X1–X5 仍然是 `DEVICE`，
需要用户按下 `...` 后由 agent 接管截图，或者用户自己看。

副产物：`.decky-probe/uinput_qam.py`（单键注入）与
`.decky-probe/uinput_qam_sweep.py`（键码扫描）留在仓库外，将来若换成
hidraw 注入可以直接复用扫描逻辑。

### §B.8 — 引擎写入验收：file_drop 在真机上的第一次真实写入（Round 89）

`TASK`/`B.1` 里 op #3（import）与 op #5（enable/disable）一直是 `DEVICE`，因为
**file_drop 的写入路径此前只在合成树上跑过**——设备上的每一次真实写入都是
`root_merge`（Cyberpunk）的。Round 89 在 `Stardew Valley` 上补了这一次。

脚本：`.decky-probe/r89_deck_write.py`（经真实 Decky WS `127.0.0.1:1337`，非模拟）。
探针包 `R89ProbeWrite`（`manifest.json` + 一个 dll），跑完在 `finally` 里删干净，
设备留在原状（`Mods/` 28 项、0 个 R89 残留、quarantine 回到 48）。

| # | 断言 | 结果 | 证据 |
| --- | --- | --- | --- |
| W1 | 无 Amethyst 共存标记（`Mods/.mm_deployed`、`Mods_Core/`） | `PASS` | `[]` |
| W2 | dry run 到 confirm 且**不写盘** | `PASS` | `phase=confirm`，目标目录仍不存在 |
| W3 | 真实安装成功 | `PASS` | `packageId=R89.Probe.Write`，`txn=20261128T182350-f634eace` |
| W4 | 文件真的落盘 | `PASS` | `['R89ProbeWrite.dll', 'manifest.json']` |
| W5 | `status` 读回 manifest | `PASS` | `dir=r89.probe.write`、`uniqueId=R89.Probe.Write`、`version=9.9.9` |
| W6 | 列表恰好多一项 | `PASS` | `28 -> 29` |
| W7 | 禁用把目录挪到 `.decky-disabled/` | `PASS` | `in_mods=False in_disabled=True` |
| W8 | 启用挪回 `Mods/` | `PASS` | `in_mods=True in_disabled=False` |
| W9 | 卸载成功且文件夹消失 | `PASS` | `folder gone`，`list shrank back` |

**这一轮同时纠正了 §B.1 上方那段旧说明**（原本写 op #5 在 file_drop 下不存在）——
见该段现在的正文。`enable_disable` 在 `registry/games/stardew.json` 里一直是 `true`，
旧说明是 Round 39 时代的残留。

**仍未签核的部分**：`status().state.mods` 在两个引擎上**不是同一个行结构**
（file_drop 用 `dir`/`uniqueId`/解析出的 manifest 字段；root_merge 用
`packageId`/`files`/`present`）。面板两条路都读 `dir`，所以都能显示；但这意味着
「在 Stardew 上验收过的面板」不等于「在 Cyberpunk 上验收过」，§B.1 的 op #4/#5
在 root_merge 游戏上仍需要一个真人看一遍。

---

### §B.9 — root_merge 游戏的 mod 详情按钮（Round 89 修复；全部 `DEVICE` / `OPEN`）

修的是一个真缺陷：`src/index.tsx` 的三个写入判据都以「引擎是不是 file_drop」
为前提，于是 **Cyberpunk 2077（root_merge）和每一个用户自建游戏在 mod 详情里
一个动作按钮都没有**——尽管后端 `_gate("uninstall_quarantine")` 一直是通的
（`registry/games/cyberpunk.json` 写着 `uninstall_quarantine: true`），而且
Round 87 已在真机上证明 root_merge 的 install/uninstall 能用。

改法：三条判据改读 `capabilities`（每个引擎的 `status()` 都返回它），与后端闸门
同源；`readOnly` 那一半保留（别的 mod 管理器占着 `Mods/` 时仍然不写）。

`readOnly` 本身也去掉了引擎名前提。它原来是 `fd ? state.read_only : false`，对
非 file_drop 引擎直接当作「不会只读」。今天恰好不出错（`root_merge.status()`
硬编码 `read_only: False`，xml_list 的 `status()` 根本没有这个字段，缺失即
`false`，与旧行为一致），但那是假设不是事实：面板不该替别的引擎决定它永远不会
只读。现在所有引擎都读同一个字段。

代码侧已验：1055 用例全绿、`tsc --noEmit` exit 0、bundle 249839 B，产物里
`fd ? !!caps.enable_disable`、`fd && !readOnly`、`fd && readOnly` 各 0 次，
`status?.state?.read_only` 1 次。（这是 Round 89 当时的数字；Round 89d 之后是
1056 用例 / 251923 B，见 §B.10。）

`readOnly` 也顺带把另外三个渲染块一起去掉了引擎名前提：只读横幅、接管按钮
（`HANDOVER_BTN`）、以及「为什么只读」的说明。这三块原来都是 `fd && readOnly`，
所以在一个 root_merge 游戏上永久不可能出现——哪怕将来某个 `status()` 开始报
`read_only: true`。而 `handover_mods` 本来就继承给 root_merge，
`RootMergeEngine._handover_roots`（`deckymod/root_merge.py:814`）就是它的覆盖，
操作两边都有，只有面板拒绝提供。

真机侧已验证到「信封层」，但**不是**按钮出现在屏幕上：
`.decky-probe/r89b_caps2.py` 经真实 Decky WS 在设备上跑，用与面板相同的判据
（`caps.enable_disable` / `caps.uninstall_quarantine` / `state.read_only`）算出：

```
stardew    file_drop   enable_disable=True   uninstall_quarantine=True   read_only=False
           -> canToggle=True   canRemove=True   canToggleDisabled=True    mods=28
cyberpunk  root_merge  enable_disable=False  uninstall_quarantine=True   read_only=False
           -> canToggle=False  canRemove=True   canToggleDisabled=False   mods=0
```

即 Cyberpunk 上卸载按钮的**条件**为真、Disable 的**条件**为假，而这正是 V1/V2
要看的两个条件。剩下的差别只有渲染本身。

| # | 断言 | 状态 | 怎么看 |
| --- | --- | --- | --- |
| V1 | Cyberpunk 的 mod 详情里出现 `Uninstall` 按钮 | `DEVICE` / `OPEN` | 切到 Cyberpunk 2077 → Games → mod 列表 → 点任意一行，底部应有卸载 |
| V2 | 同一个详情里不出现 `Disable` 按钮 | `DEVICE` / `OPEN` | Cyberpunk 描述符 `enable_disable: false`，判据应正确挡住 |
| V3 | 点卸载后确认弹窗出现，取消不掉任何东西 | `DEVICE` / `OPEN` | 卸载走 quarantine，取消应无副作用 |
| V4 | 用户自建游戏（root_merge）同样有卸载按钮 | 条件 `PASS` / 像素 `DEVICE` | 已用真机现配一个自建游戏验过条件（见下），像素仍需真人看 |
| V5 | file_drop（Stardew）的三个按钮没被这次改动弄丢 | `DEVICE` / `OPEN` | 回归：Enable/Disable、Uninstall 都应还在 |

V2 是这次改动最容易做错的地方：`caps.enable_disable` 为 false 时不能因为别的原因
把 Disable 放出来。代码层有测试钉住表达式，但「屏幕上确实没有那个按钮」只有真人
看一眼才算数。

**五项仍是 `DEVICE` 的原因，逐项区分**：

- V1 / V2 的**条件**已在真机上算过（上面那段 `stardew` / `cyberpunk` 输出），
  缺的只是「按下 Games → 点一行 → 屏幕底部那一排」这个渲染结果；
- V3（确认弹窗、取消无副作用）走的是 `src/uninstallFlow.ts` 的全局模态，Round 56
  修过路径，但**从未在 root_merge 上按过**——`root_merge._uninstall_inner` 的
  confirm 分支与 file_drop 是两份代码；
- V4 原来需要「先在 Games 区配一个用户自建游戏，设备上 `data/games/` 目前是空的」。
  **Round 89 已用探针在真机上临时配了一个、验完再删**（见下节），所以 V4 的条件
  已证，只剩像素；
- V5 的 file_drop 三个按钮在 Round 89 之前的 bundle 上就存在，本轮只改了判据
  表达式，`uninstall_quarantine` / `enable_disable` 在产物里各 3 / 2 次，
  `isFileDrop` 4 次——表达式没被替换掉，但同样没有像素证据。

**这台机器上唯一可靠的目视方式是真人按 `...` 键**（见 §B.7 末尾的四条失败路径）。

#### V4 的真机证据：现配一个用户自建游戏，验完就删

`.decky-probe/r89c_usergame.py` 经真实 Decky WS 在设备上跑，全程只读式的：配一次
配置、切过去、读 `status()`、切回来、`forget_game` 删掉配置——**从不安装任何
mod，也从不动游戏文件**（`forget_game` 的 docstring 明写它只删配置）。

```
START active_appid=413150
TARGET appid=1868140 name=DAVE THE DIVER
  game_setup answers                         PASS  candidates=9 existing=0 refused=False
WRITE_ROOT BepInEx/plugins (exists=False)
  configure_game accepted                    PASS  code=None detail=
USER_GAME_ID user_1868140
  switch to the user game                    PASS  code=None detail=
USER_GAME DAVE THE DIVER / root_merge
           caps enable_disable=False uninstall_quarantine=True read_only=False
           -> canToggle=False canRemove=True canToggleDisabled=False
  status really is the user game             PASS  active=1868140 want=1868140
  user game runs on root_merge               PASS  root_merge
  V4 canRemove is True on a user game        PASS
  canToggle equals the descriptor            PASS  enable_disable=False canToggle=False
  canRemove is independent of canToggle      PASS  a root_merge game can uninstall but not toggle
  switch back to stardew                     PASS  code=None
  forget_game cleaned up                     PASS  deleted=True switched_to=None
  device is back on stardew                  PASS  413150
  mods list unchanged                        PASS  28
FAILURES: []
```

三点值得记：

1. **`configure_game` 不返回 `game_id`**，它返回的是保存下来的记录。id 是推导出来
   的：`deckymod/user_games.py:190` 的 `game_id(appid)` = `"user_%d"`。第一版探针
   从响应里取 `game_id`，拿到空串，`switch_game("")` 被拒，**而后面两条断言却
   "PASS" 了**——因为它们读的还是仍然活着的 Stardew 状态。这种「前置条件静默失败
   但断言仍绿」比直接报红更危险，现在两条断言都挂上了 `active_now == appid` 这个
   前置条件。
2. **用户自建游戏的 `enable_disable` 本来就是 `false`**（`user_games.py:263`），
   所以 `canToggle=False` 是**正确**结果，不是缺陷。第一版断言写的是「`canToggle`
   应为 True」，报了一条假 FAIL。正确的不变式是 **`canToggle == enable_disable`**
   （与描述符一致），外加一条更有意义的：**`canRemove` 与 `canToggle` 相互独立**
   ——一个 root_merge 游戏可以卸载但不能开关。
3. 设备最终状态：活动游戏 413150、`Mods` 28 项、用户自建游戏配置已删（`deleted=True`）。


---

### §B.10 — 面板标题与副标题不再按引擎名选游戏名（Round 89d 修复；`DEVICE` / `OPEN`）

修的是第 89 轮那个缺陷的**文字版**。动作按钮那一半已经修好并验过，标题与两条
副标题还留着同一套假设：`fd` 只说「跑的是哪个引擎」，面板却拿它回答「当前是哪个
游戏」和「这个游戏有没有启用步骤」。五个描述符在库里，用户自建游戏是无穷多个，
这两个问题都不是二选一。

修前一个 Cyberpunk 2077 玩家打开面板，区块标题写着：

> Decky MOD Manager — RimWorld (MVP, selection A)

因为标题是 `fd ? TITLE_FILEDROP : TITLE_XML`，`file_drop` 只有星露谷，其余全落
`else`。而 Cyberpunk 是 `root_merge`，每一个用户自建游戏也是（`user_games.py:204`）
——所以这不是边缘情况，**除星露谷以外所有游戏的标题都是 RimWorld**。

另外三处同形：

| 位置 | 旧行为 | root_merge 游戏被告诉什么 |
|---|---|---|
| `importSuccess` | `IMPORT_OK_XML` | 「NOT enabled yet (use Enable (A))」 |
| `showInfo` 副标题 | `SUBTITLE_XML` | 「enable it separately with Enable (A)」 |
| 加载器行 | `SMAPI_LINE` | 对 file_drop 显示，但 factorio 也是 file_drop 却没 SMAPI |

这个建议**做不到**：`root_merge` 的 `enable_disable` 是 `false`，没有 Enable 按钮
可按，它的 install 信封里也没有 `enabled` 字段。

改法（详见 [PANEL_LAYOUT.md](PANEL_LAYOUT.md) §14）：标题读 `status.game.name`
（三个引擎都填），句子读 `capabilities.enable_disable`，安装结果先看信封自己的
`enabled`。七个键退役（`TITLE_FILEDROP`/`TITLE_XML`/`SMAPI_LINE`/`IMPORT_OK_FD`/
`IMPORT_OK_XML`/`SUBTITLE_FD`/`SUBTITLE_XML`）、八个新键进（447 → 448 键，
en/zh 对齐）。

#### 需要人在设备上确认的（Z 系列）

| # | 检查 | 状态 |
|---|---|---|
| Z1 | 在 Cyberpunk 2077 上打开面板，标题读作 `Decky MOD Manager — Cyberpunk 2077`，不是 RimWorld | `DEVICE` / `OPEN` |
| Z2 | 同一面板在星露谷上标题读作 `Decky MOD Manager — Stardew Valley` | `DEVICE` / `OPEN` |
| Z3 | 在 Cyberpunk 上导入一个 zip，成功提示说的是「This game has no separate enable step.」，不是「use Enable (A)」 | `DEVICE` / `OPEN` |
| Z4 | 在星露谷上导入一个 zip，提示仍说「Installed & enabled …」（file_drop 的安装即启用语义没被改坏） | `DEVICE` / `OPEN` |
| Z5 | 加载器行在星露谷上读作 `Loader: SMAPI · launcher option: …`，不再出现「SMAPI: …」这种把加载器名当标签的写法 | `DEVICE` / `OPEN` |

代码层已证的：1056 用例全绿、`tsc --noEmit` exit 0、产物里七个退役键各 0 次、
四个新键各 7–14 次。**像素层未证**，与 §B.7 / §B.9 同一个原因：打开 QAM 需要
真人按 `...` 键（自动化四条路径都试过并记在 §B.7 末尾）。

#### Z 系列的设备证据（价值层，2026-11-29 03:5x 拿到）

`.decky-probe/r89d_names.py`（经真实 Decky WS，只两次 `status`，不写盘）在设备上
按面板现在的规则算出字符串：

```
START 413150
stardew    switch_ok=True
           game.appid=413150 game.name='Stardew Valley'
           enable_disable=True uninstall_quarantine=True
           TITLE   Decky MOD Manager — Stardew Valley
           SUBTITLE Import installs the folder; you can enable or disable it afterwards.
cyberpunk  switch_ok=True
           game.appid=1091500 game.name='Cyberpunk 2077'
           enable_disable=False uninstall_quarantine=True
           TITLE   Decky MOD Manager — Cyberpunk 2077
           SUBTITLE Import installs the folder. This game has no separate enable step.
restore ok=True
```

设备上 `status.game.name` 就是 `Cyberpunk 2077`、`enable_disable` 就是 `false`，
所以这两串文案的来源不再是推测。上表状态因此改为：

| # | 改后状态 |
|---|---|
| Z1 | 条件 `PASS`（值层已证）/ 像素 `DEVICE` |
| Z2 | 条件 `PASS`（值层已证）/ 像素 `DEVICE` |
| Z3 | 条件 `PASS`（`IMPORT_OK_NO_TOGGLE` 的来源就是 `enable_disable=False`）/ 像素 `DEVICE` |
| Z4 | `DEVICE` / `OPEN`——需要在星露谷上真导入一次看提示 |
| Z5 | 条件 `PASS`（`LOADER_LINE` 在产物里、退役的 `SMAPI_LINE` 0 次）/ 像素 `DEVICE` |

差的还是同一件事：屏幕上那行字。

---

### §B.11 — 回滚与 quarantine 回收（Round 90 修复；`DEVICE` / `OPEN`）

两处缺陷，都是「后端声明了能力、面板照着提供、走到另一条路就崩」。

**缺陷 G：`rollback` 在所有 root_merge 游戏上都是坏的。** `capabilities.rollback` 是
`true`，历史面板每行都写「A = restore」，点下去要么 `E_UNKNOWN`（detail 是一句
`KeyError: 'quarantine'`），要么「nothing to roll back」。根因是继承来的
`_rollback_inner` 读的 journal 字段这个引擎从不写（详见
[SESSION_HANDOFF.md](SESSION_HANDOFF.md) §十九）。

**缺陷 H（能删掉用户文件）：`<quarantine>/backup/` 被判成孤儿。** 那个目录是
root_merge 覆盖用户原有文件之前存放原件的唯一位置。它叫 `backup`（固定名字），
不是 txn id，所以审计把它归进 `orphan`，而 `orphan` 正是 Reclaim 被授权删除的东西。
探针在合成树上跑到底：Reclaim 之后 `ORIGINAL-PRECIOUS-BYTES` 没了。

#### 需要人在设备上确认的（Z1–Z5，本节的 Z 系列）

| # | 检查 | 状态 |
|---|---|---|
| Z1 | 在 Cyberpunk 2077 上装一个 mod → 卸载 → 打开历史 → 选中那条卸载 → 确认回滚 → **文件回到原处**，mod 重新出现在列表里 | `DEVICE` / `OPEN` |
| Z2 | 同一条再回滚一次，提示说「already rolled back」，不是 `E_UNKNOWN` | `DEVICE` / `OPEN` |
| Z3 | 装一条记录、立刻回滚那笔安装 → 文件被拿掉、mod 离开列表 | `DEVICE` / `OPEN` |
| Z4 | 装一个会替换既有文件的 mod（Cyberpunk 的 `.archive` 最常见），然后看面板的 quarantine 区：**没有**把名为 `backup` 的目录列成可回收 | `DEVICE` / `OPEN` |
| Z5 | 万一点了 Reclaim，`backup` 被拒（不是被删），原件仍在磁盘上 | `DEVICE` / `OPEN` |

代码层已证的：1077 用例全绿（新增 `tests/test_rollback_ownership.py` 21 个）、
`tsc --noEmit` exit 0、7 个变异全部被抓住。合成树上的两个探针都 PASS：
`.decky-probe/r90_verify_rollback.py`（24 项，三种回滚形态）与
`.decky-probe/r90_verify_held.py`（`state='held'`、`PANEL_WOULD_OFFER []`、
`refused={'backup': ...}`、`ORIGINAL_BYTES_ALIVE True`）。

#### Z 系列的设备证据（值层，2026-11-29 04:51 UTC+8 拿到）

`.decky-probe/r90_deck_verify.py`（经真实 Decky WS，**真的写盘**；切到 Cyberpunk 2077
做完再切回星露谷，结束后清掉自己造的包、目录与 journal）——21 项检查，20 PASS：

```
switch -> cyberpunk                        PASS
engine is root_merge                       PASS  root_merge
rollback is declared                       PASS  capabilities.rollback
Z1 install                                 PASS  packageId=r90zeta
Z1 uninstall parks                         PASS  parked=2
Z1 rollback of an uninstall                PASS  restored r90zeta
Z1 the mod is listed again                 PASS
Z1 its files are present                   PASS  True
Z2 second rollback refused in words        PASS  txn ... was already rolled back
Z3 rollback of an install                  PASS
Z3 the mod left the list                   PASS
Z4 install replacing a file                PASS  replaced=1
Z4 backup is reported held                 PASS  ['held']
Z4 it is not counted as an orphan          PASS  orphans=0 held=1
Z4 the panel would offer nothing           PASS  []
Z5 reclaim refuses it                      PASS  removed=[]
Z5 the original bytes are still there      PASS
Z5 the backup copy survived                PASS  backup bytes
Z5 uninstall restores the original         PASS  restored
```

唯一那条 FAIL 是探针自己的错：它从 `list_games` 的每一行里读 `active` 字段来判断
「当前是哪个游戏」，而那个 RPC 的行根本没有这个字段（`KEYS ['game_count','games',
'libraries','library_count','removable_count','with_prefix_count']`，每行是
`appid`/`name`/`installdir`/`library`/`install_path`/`compatdata`）。活动游戏只能从
`status().game` 读。**这个错还留下了一个副作用**：`finally` 里「切回原游戏」依赖那个
变量，于是没执行——发现时设备停在 Cyberpunk 上，已手工切回。

上表状态因此改为：

| # | 改后状态 |
|---|---|
| Z1 | 值层 `PASS`（装→卸→回滚→文件回原位→重新出现在列表）/ 像素 `DEVICE` |
| Z2 | 值层 `PASS`（提示原文含 "already rolled back"）/ 像素 `DEVICE` |
| Z3 | 值层 `PASS`（回滚安装后文件消失、离开列表）/ 像素 `DEVICE` |
| Z4 | 值层 `PASS`（`state='held'`、`orphans=0`、面板筛选为空）/ 像素 `DEVICE` |
| Z5 | 值层 `PASS`（`reclaim` 被拒、原件字节完好、卸载仍能还原）/ 像素 `DEVICE` |

差的仍是同一件事：屏幕上那几行字。

#### 设备清理

本轮之前 Cyberpunk 2077 **没有任何 `.decky-quarantine` 目录、没有 journal 文件**，
所以上面那些数据全部是一次性探针产物，验完已删：`.decky-quarantine/`（含 `backup/`）、
`journal/cyberpunk.jsonl`、空的 `mods/` 目录（事后按要求重建为空目录）。
星露谷侧未受影响：`Mods/` 28 项、`.decky-quarantine/` 48 个 txn 目录，与验证前一致。

### §B.12 — 回滚之后版本号不再变成 unknown（Round 91 修复；`DEVICE` / `OPEN`）

第七个同形状缺陷：`deckymod/root_merge.py` 的 `_undo_uninstall` 用 `uninst.get("version")`
重建被恢复的行，而 `MOD_UNINSTALLED` 这条记录从来只写
`['dir', 'files', 'packageId', 'parked', 'quarantine', 'restored']`，**没有 `version`**。
它不崩溃——`MOD_ROLLBACK_RESTORED` 照样落盘、包照样回到列表——所以 Round 90 的 21 个
行为测试全绿，但版本显示成 `unknown`。Round 91 让 `MOD_UNINSTALLED` 带上
`name`/`version`，并新增 `tests/test_journal_contract.py` 把「undo 读的字段必须在同一事件上
写过」变成可检查的规则（见 [SESSION_HANDOFF.md](SESSION_HANDOFF.md) 二十）。

#### 需要真机确认的（V 系列）

| # | 操作 | 状态 |
|---|---|---|
| V5 | Cyberpunk 2077 装一个 `version=9.9.9` 的 mod → 卸载 → 历史 → 回滚 → **版本仍显示 9.9.9**（不是 `unknown`），名字也还在 | `DEVICE` / `OPEN` |
| V6 | 同上，回滚后列表里的文件名与实际磁盘内容一致（不是空壳行） | `DEVICE` / `OPEN` |

#### V 系列的值层证据（2026-11-29 05:06 UTC+8 拿到）

`.decky-probe/r91_deck_verify.py`，经真实 Decky WS，走面板自己的 `status()` /
`install` / `uninstall` / `rollback` 四个 RPC：

```
active before: 'Stardew Valley' ('stardew')
switch_game -> {"ok": true, "data": {"active_game": "cyberpunk", "changed": true, "previous": "stardew"}}
  switched to root_merge                 PASS  root_merge
  install                                PASS  packageId=r91.probe
  the row carries a real version         PASS  '9.9.9'
  uninstall                              PASS  {"removed": 2, "restored": 0, "parked": 2, "pruned_dirs": 1, "txn": "20261128T2106..."}
  rollback                               PASS  {"restored": "r91.probe", "files": 2, "txn": "20261128T210638-b17ae963"}
  the restored row keeps 9.9.9           PASS  '9.9.9'
  the name survives too                  PASS  'r91.probe'
restored active game: 'stardew'

RESULT 7/7 PASS
```

探针自己在这一轮又踩了两个「读错形状」的坑，都记在这里因为它们是同一族的：
① Deck 上是 Python 3.14，`asyncio.get_event_loop()` 直接抛
`RuntimeError: There is no current event loop in thread 'MainThread'`，得用 `asyncio.run()`；
② `switch_game` 收的是**描述符 id 字符串**（`"cyberpunk"` / `"stardew"`），不是 appid，
传 `1091500` 得到 `E_CAPABILITY_DISABLED` + `detail "unknown game id: 1091500"`
（`deckymod/registry.py` 的 `switch_active_game` 里 `gid = str(game_id or "").strip()`
之后查的是 `self.descriptors` 的键）。

#### 设备清理

探针在 Cyberpunk 2077 上留下的 `r91.probe` 已卸载、`inbox/r91probe.zip` 已删、
活动游戏已切回 `stardew`。Cyberpunk 的 `.decky-quarantine/` 与 `mods/` 恢复为空目录；
星露谷 `Mods/` 28 项、`.decky-quarantine/` 48 个 txn 目录未受影响。


### §B.13 — 文件被外部删掉的 mod 要标出来（Round 92 修复；`DEVICE` / `OPEN`）

Round 92 的发现：`root_merge` 从第 87 轮起就在 `status()` 的每一行里算
`present`（「这个安装放下的文件还在不在盘上」），但 `src/types.ts` 的
`ModListEntry` 从没声明这个字段，所以面板里没有任何代码能读到它。文件夹被外部
删掉的 mod（Steam 自己的「验证游戏文件完整性」、手动清理、第二个管理器）依然
渲染成「已安装、健康」。

设备上的值层证据已拿到（探针 `r92_deck_probe.py`，8/8 PASS）：装 `r92.gone` 后
`present=True`、`files=2`；**绕过插件**删掉两个文件后，mod 仍在列表里、
`present=False`、`files` 仍报 2（那是它放过什么，不是现在盘上有什么）。
后端一直是对的 —— 缺的是「面板能不能问这个问题」。

| # | 检查项 | 期望 | 状态 |
| --- | --- | --- | --- |
| W1 | mod 列表里，一个文件被外部删掉的 mod 旁边显示「文件已丢失」 | 可见该小字 | `DEVICE` |
| W2 | 同一个列表里，28 个健康的 Stardew mod **一个**都不显示它 | 零误报 | `DEVICE` |
| W3 | 中文界面显示「文件已丢失」而不是英文 | 文案跟随语言 | `DEVICE` |
| W4 | 该 mod 的卸载仍然可用（标记只是提示，不禁用动作） | 可卸载 | `DEVICE` |

W2 是这次最容易错的一条，也是代码故意写成严格相等的原因：`file_drop` 的行根本
不带 `present` 字段，若写成 `if (!m.present)`，28 个健康 mod 会全部报缺失。

代码层已证：`tests/test_rpc_row_contract.py` 10 例（含「面板读的是 `m.present === false`
且源码里不存在 `if (!m.present)`」）；变异 4 个全抓（删类型声明、改成真值判断、
后端停写、删 `packageId` 声明）。

---

### §B.14 — 「上次启动有几个 mod 没被加载」（Round 93 修复；`DEVICE` / `OPEN`）

Round 93 的发现：`deckymod/loaderlog.py` 的 `summarize()` 从第 40 轮起就返回
`unknown` —— 「装了但游戏日志里没提到它」的 mod 数。这是整个 loader-log 块唯一
存在的理由，而 `src/types.ts` 的 `LoaderLogData` 没声明这个字段，于是面板从来
没有显示过它。同一次审计还发现反方向的错误：`LoaderLogData` 声明了 `counts` 和
`path` 两个**没有任何分支会发**的字段。

设备实测的真实信封（`status().loader_log`，Stardew，28 个 mod）：

```json
{"available": true, "loaded": 23, "content_packs": 4, "skipped": 1,
 "patched": 13, "unknown": 0, "truncated": false}
```

| # | 检查项 | 期望 | 状态 |
| --- | --- | --- | --- |
| X1 | 头部 loader-log 行在该包健康时**不**出现「0 not loaded」 | 零噪音 | `DEVICE` |
| X2 | 人为让一个已装 mod 不出现在日志里后，该行出现「1 not loaded」 | 数量正确 | `DEVICE` |
| X3 | 中文界面显示「1 个未被加载」 | 文案跟随语言 | `DEVICE` |
| X4 | `write_roots` 声明后，root_merge 游戏的 `status()` 仍能被面板正常解析 | 无崩溃 | `DEVICE` |

X1 与 §B.13 的 W2 是同一个陷阱的两面：字段缺失和字段为零都不能当成「有问题」
来报警，否则健康状态会被渲染成故障。

代码层已证：`tests/test_status_shape_contract.py` 9 例（含「`summarize()` 里确有
`unknown`」「类型里确有 `unknown`」「面板确实读 `ll.unknown`」「类型不得声明任何
没被发送的字段」）；变异 6 个全抓（删类型字段、删产出、面板停读、把 `counts`
加回来、删 `write_roots`、`status()` 停发 `loader_log`）。

---

### §B.15 — Round 94 没有新增可见文字，但有一个旧读数现在有类型了（`DEVICE` / `OPEN`）

Round 94 把「引擎在信封里写什么」与「`src/api.ts` 声明什么」的比对推到 18 个
委托给引擎的 RPC，补了 17 个字段、删了 2 个死接口。**它没有新增任何可见文案**，
所以严格说没有新的目视项。

但它修好了一个一直在读、却一直没被声明的字段：`install_loader` 的 `files`。
`src/index.tsx:456` 的 `{ n: String(dd.files ?? 0), pid: dd.packageId ?? "" }` 从
Round 8x 起就在读它，而 `OpResultData` 没有这个字段——`tsc` 之前没报错是因为
那个对象被宽松地断言过。所以这一项要验的是：**安装 loader 之后的那句提示，
文件数对不对。**

| # | 检查项 | 期望 | 状态 |
| --- | --- | --- | --- |
| Y1 | 在一个 `loader_install: true` 的游戏上安装 loader，完成提示里的文件数与实际写入数一致 | 数字真实 | `DEVICE` |
| Y2 | 同一次安装里，提示中的包 id 正确 | 不是空串、不是 `undefined` | `DEVICE` |
| Y3 | `inspect` 一个多文件归档时面板正常显示（`InspectData` 新增的三个字段被忽略也不报错） | 无崩溃、无 `undefined` 渲染出屏 | `DEVICE` |
| Y4 | `set_enabled` 关闭一个被别的 mod 依赖的 mod 时，确认框仍显示依赖提示 | 原有行为未被新声明破坏 | `DEVICE` |

Y1/Y2 是这一轮唯一「读者早已存在、提供者一直没被声明」的地方；Y3/Y4 是回归面
——新声明了字段不等于每个引擎都会发，`file_drop` 就整个省略 `files`/`replaces`/
`ignored`，面板必须把「没发」当成「没有」而不是「解析失败」。

代码层已证：`tests/test_rpc_payload_surface.py` 13 例（含「RPC 恰好 30 个」
「18 个引擎 RPC 逐个对齐」「`install_loader` 发 `files`」「面板读 `dd.files`」
「两个死接口已消失」「反向：类型不得声明没被发送的字段」）；变异 6 个全抓。

**未证的东西比往常多**：补的 17 个字段里 16 个还没有 UI 读，所以这一节的
Y1/Y2 之外，其余字段的正确性只有契约测试这一层——「类型能命名它」不等于
「屏幕上的数是对的」。

---

### §B.16 — 两句「一直说不完整」的话（Round 95 修复；`DEVICE` / `OPEN`）

Round 95 修的是两处**静默**的错：没有异常、没有日志、面板只是比它知道的少说了一点。

#### 缺陷一：导入目录弹窗里，六个文件夹的位置是一行空白

`src/i18n/en.json` 与 `zh-CN.json` 的 `INBOX_SUB` 都写成 `Inbox: {path}`，而
`src/index.tsx:783` 传的是 `{ roots: ... }`。`format()` 只替换模板里出现的名字，
对不上的变量静默留空——所以弹窗显示「Inbox: 」然后一行空白。设备上 inbox 与
downloads 两个根、12 个归档，那一行本该把它们列出来。

**为什么源码里看不出来**：`t()` 的第二个参数（英文 fallback）写的一直是
`{roots}`，grep 能命中；但查找链是 `zh-CN → en → fallback → key`，**字典存在时
fallback 永不生效**。这句话现在写进了 `docs/SESSION_HANDOFF.md` 的教训里。

#### 缺陷二：失败行把模板本身当作文案印出来

`src/index.tsx:1094` 是 `t("STATUS_FAILED", "Failed")`，而 `STATUS_FAILED` 是
`"Failed: {msg}"`。没有第三个参数时 `format()` 直接返回模板，所以那行显示
`Failed: {msg}`——连花括号一起。另两处调用都传了 `{ msg }`，只有这一处漏了。

| # | 检查项 | 期望 | 状态 |
| --- | --- | --- | --- |
| Z1 | 打开 inbox 列表弹窗，副标题里逐行列出两个导入根（`inbox: …` 与 `downloads: …`），缺席的带 `(absent)` | 至少两行，路径真实 | `DEVICE` |
| Z2 | 同一弹窗在中文界面下显示「正在查找：」加同一份列表 | 中文标题、同样两行 | `DEVICE` |
| Z3 | 制造一次失败（例如对一个不存在的路径 install），最后的失败行不出现 `{msg}` 字面量 | 要么是错误码，要么是「出了点问题。」 | `DEVICE` |
| Z4 | 正常成功一次之后，失败行不会因为 Z3 的改动而变成空行 | 成功提示不受影响 | `DEVICE` |

Z1/Z2 是同一处修复的两种语言；Z3/Z4 是一对——把 `t("STATUS_FAILED", "Failed")`
换成 `t("ERR_TITLE")` 修掉了字面量，但要确认那一行在成功路径上仍然说得对。

代码层已证：`tests/test_i18n_placeholders.py` 9 例（两字典占位符集合相同、420
个调用点逐个检查是否绑定文本要求的变量、`INBOX_SUB` 与 `STATUS_FAILED` 两个命名
回归、反向的孤儿键负判据）；变异 5 个全抓，其中「把调用改回 `{ path: ... }`」
第一版**存活**过——因为守卫在原始参数字符串里搜索，而 fallback 文本本身就含
`{roots}`，这与缺陷一的成因是同一个：**第二参数的内容会冒充第一参数的契约**。

---

### §B.19 — 错误码的三个面向（Round 100；代码层已证，无新增可见项）

Round 100 把「一个码在 `errors.py` 里声明 ⇄ 有人抛出它 ⇄ 两个字典里有句子」变成一条
可检查的规则（`tests/test_error_surface_contract.py` 12 例，变异 6 个零存活）。这一轮
**没有找到产品缺陷**：8 个「从未被抛出」的码里 5 个走 errno 表 / reason 表 / 默认参数 /
前端合成到达，另 3 个是 `registry/games/rimworld.json:36` 明写「reserved for planned
games」的设计状态。

唯一的产品改动是**一个名字**：`ERR_TITLE` → `ERROR_TITLE`。它是个通用标题，占着
`ERR_` 前缀会把「按前缀枚举错误码」的代码引到一个不存在的码上。

| # | 目视项 | 状态 |
| --- | --- | --- |
| A1 | 一个没有 `code` 的失败行仍然显示「Something went wrong.」/「出了点问题。」（改名后语义不变） | `DEVICE` |
| A2 | 同一个失败行**不会**再显示字面量 `{msg}`（§B.16 Z2 的回归） | `DEVICE` |

两条都只有真人看一眼才知道；代码层能证明的只是「那个键在两个字典里存在且被两处调用点
引用」（`validate_i18n.py` 的 `USED_BUT_MISSING_*` 为空即证）。**这一节不新增像素要求**：
改名不改变任何屏幕上的字，只改变代码里的名字。

## PART II — 原 RimWorld MVP 验收对象（selection A，历史逐字保留；G3 仍 `OPEN` / NOT SHIPPABLE）

> 以下 §5.1 / §5.2 / 非功能 gate G1–G3 / 全部「状态更正」补记 / 本地证据 / 签核清单
> 均为**原验收对象的历史记录，逐字保留、状态字一律未动**；原 G3（RimWorld 294100）
> 仍 `OPEN`、未被本文件替换、未写 `CLOSED`。PART I 是**新建**的独立验收对象，不构成
> 对原 G3 的签核。§5.2 表头「46 codes」是原对象撰写时的**历史快照**；当前
> `deckymod/errors.py` 为 **50 码**（新增 4 个星露谷码 + 5 个中性化文案），以
> PART I §B.2 为准。

Approved in review #5 (R1 §5): **DoD = 11 gamepad-only operations + 3 non-functional
gates (G1/G2/G3) + the re-coded §5.2 error table (46 codes).**

Every row is marked with where it stands on this Windows dev box:

- **LOCAL-OK** — exercised by the synthetic-tree unittest / directly inspectable in code.
- **DEVICE** — can only be truly confirmed on a Steam Deck (needs Decky + SteamOS).
- **OPEN** — blocked by the G3 gate (see [VERIFICATION.md](VERIFICATION.md)); not
  verified here.

> **Overall: NOT SHIPPABLE YET.** The backend logic passes local tests, but G3
> is still OPEN (V1 version locking was CLOSED 2026-11-12, but V2–V20 / F1–F3
> device & build verification remain OPEN) and the frontend is uncompiled. "All 11 ops
> gamepad-reachable" is a **design + code** claim here, not an on-device acceptance.
>
> **状态更正（2026-11-13 证据回写补记，非状态变更）**：以上「frontend is uncompiled」
> 是**实现轮历史快照**。2026-11-13 已在一台联网 Steam Deck 实跑 `pnpm install` +
> `tsc --noEmit`(strict 零错误，修复 8 个真实 TS 错误) + `rollup -c`（官方
> `@decky/rollup` 产出可加载 ESM），`pnpm-lock.yaml` 与 `dist/` 已回传。但这**只是构建/
> 类型核对证据**：本轮授权「只回写证据、状态一律不动」，故 `V2`–`V20` / `F1`–`F3`
> 仍全部 `OPEN`、未写新的 `CLOSED`、G3 整体仍 `OPEN`。RimWorld 294100 在该 Deck
> 未安装，QAM/手柄 DoD 11 项与真实游戏写回**仍无真值**，仍 NOT SHIPPABLE。逐字
> stdout 与对照见 [VERIFICATION.md](VERIFICATION.md) §H。
>
> **状态更正（2026-11-13 晚补记，非状态变更）**：同日晚用户经 Decky UI 手柄「从 ZIP
> 安装」已把插件装上真机；首启因冻结解释器 PYZ 缺 `xml.etree` 失败，按用户批准加
> `deckymod/__init__.py` 的 XML 兼容 shim 后，**插件在真机冻结解释器里真实加载成功**
> （子进程存活、4 个只读 RPC 全链路返回 JSON-safe 信封），并重建带 shim 的 ZIP 回传。
> 逐字证据见 [VERIFICATION.md](VERIFICATION.md) §H.7。**但**这仍不是 DoD 签核：
> RimWorld 294100 仍未安装、全部 11 项手柄操作（含 Focusable/`showModal` 的 A/B 交互）
> 与真实游戏写回仍**无真值**，故 DoD 行仍按原文 `DEVICE`/`OPEN` 保留、G3 仍 `OPEN`、
> 未写新 `CLOSED`、仍 NOT SHIPPABLE。
>
> **状态更正（2026-11-14 B 方案补记，非状态变更）**：同日按用户「B方案」授权，在真机
> **冻结解释器**里用合成假 RimWorld 树跑通 11 个 RPC 全链路 + 7 类故障注入（41 项全绿），
> 测完逐字节还原；逐字证据见 [VERIFICATION.md](VERIFICATION.md) §H.9。**这仍不是 DoD 签核**：
> 合成树是后端逻辑回归，RimWorld 294100 仍未安装，11 项手柄操作与真实游戏写回仍无真值。
> DoD 行仍 `DEVICE`/`OPEN`、G3 仍 `OPEN`、未写新 `CLOSED`、仍 NOT SHIPPABLE。

---

### §B.17 — 三个说错话的类型（Round 96 修复；`DEVICE` / `OPEN`）

Round 96 改的全是类型声明，**面板上一个字都没变**。所以这一节不是「看什么」，
而是「为什么没有可看的东西」，以及仍然需要真人验证的那一件事。

| # | 验收项 | 状态 | 怎么做 |
|---|---|---|---|
| Y1 | 依赖下载走通时，界面不出现 `undefined` 或空白行 | `DEVICE` | 在 Cyberpunk（root_merge）上装一个依赖缺失的 mod，触发「安装缺失依赖」，逐个看列表行的 `uniqueId`/`reason` |
| Y2 | 依赖下载失败时，失败原因显示成一句人话而不是 `undefined` | `DEVICE` | 同上，但断网或给一个已失效的 GitHub 仓库 |
| Y3 | `gh_download` / `download_url` 没有任何界面入口 | `LOCAL-OK` | `grep -rn "ghDownload\|downloadUrl" src/` → 只有 `src/api.ts` 的定义处。若将来加了 UI，这一条要改成 `DEVICE` |
| Y4 | 两个字典仍是 450 键、无空值 | `LOCAL-OK` | `.decky-probe/validate_i18n.py` → `EN_KEYS 450 / ZH_KEYS 450`、`EMPTY_* []` |

#### 为什么 Y1/Y2 需要真人

`fetch_dependencies` 是三个 RPC 里唯一有调用点的。它的载荷现在被
`DepResultData` 描述（`deps` 每行 11 个可选字段），但**我的探针从来没走过这条
路径**——它需要「一个装好但缺前置的 mod」，而这台设备的 Stardew 28 个 mod
依赖都是齐的。

数据层的证据只有这些：

* `deckymod/deps.py:478` 的行构造是 `{"uniqueId", "installed", "reason",
  "repo", "asset", "detail", "round"}`，`:435` 的 `base` 带 `deps`/
  `fetchable`/`total`/`install_allowed`，`:450` 追加 `warnings`（两条），
  `:560` 追加 `still_missing` 与 `note`。
* `src/depsFlow.tsx` 原来自己声明了一份 `DepPlanData`，现在改成
  `type DepPlanData = DepResultData`，并删掉了 `d.list || d.deps || []` 里
  那个**后端从不发的 `list`**。
* `tsc --noEmit` 在改之前于 `src/depsFlow.tsx:131` 报「`installed` 是
  `number` 不是 `string`」——那是一条真实的类型冲突，不是这里的猜测。

**没有做的事**：没有在真机上构造一个缺依赖的 mod。所以 Y1/Y2 是
「代码层已证、值层未证、像素未证」。

#### Y3 是这一轮最重要的一条

`gh_download` 与 `download_url` 在 `src/` 里零调用点。它们的类型之前写着
`ConfirmData | OpResultData`，实际返回 `phase="inspect"` 或 `phase="confirm"`
加一批不同的字段。**错了多久没人知道，因为没有任何代码路径会碰到它。**

这和 Round 84 的五个死函数是同一类问题：可执行文件里没有它、测试里没有它，
于是它只在「看起来还在维护」这个意义上存在。区别是那五个是函数、这三个是
RPC 契约。

`grep` 是唯一能证明「现在还是零调用点」的手段，所以它被写进了验收表而不是
放进结论里——**一旦有人加了 UI，这一条就自动失效，需要重新验**。

#### 代码层的证据（本机）

```
Ran 1131 tests in 28.004s
OK (skipped=16)

tsc --noEmit        exit 0     （改之前于 src/depsFlow.tsx:131 报错）
rollup -c           exit 0
dist/index.js       252954 B   ee0f9b1b0c77cb07ea8b68478c950543d2c1cf5ca274ee2789b53df047a0e9f4
dist/index.js.map   299277 B

validate_i18n.py    450 / 450, USED_BUT_MISSING_EN [] / ZH [], EMPTY_* []
validate_p0.py      PUBLIC_RPC_COUNT 30, ALL_STATIC_CHECKS True
validate_api_arity.py  BAD 0
```

7 个变异体全部被抓（第一轮 4 个存活，全部是检查本身的缺口而不是产品缺陷）：

| 改坏什么 | 补了哪条测试之后被抓住 |
|---|---|
| 把 `gh_download` 的声明改回 `OpEnvelope` | `test_each_rpc_declares_the_same_type_in_both_places` |
| 把 `fetch_dependencies` 的声明改回 `OpEnvelope` | 同上 |
| `DepResultData.installed` 改成 `string` | `test_the_dependency_count_never_collides_with_the_install_id` |
| 扫描器不再读 `data["x"] = ...` | `test_the_scan_reads_subscript_appends` |
| 从 `MAIN_ASSEMBLED` 删一行 | `test_the_table_names_all_eleven` |
| 不再跟随嵌套接口 | `test_every_field_they_send_is_declared` |
| 不再读内联对象载荷 | `test_every_field_they_send_is_declared` |


---

## §5.1 — 11 operations that must work with D-pad + A/B only

Forbidden everywhere: hover, drag-drop, long-press, right-click, scroll wheel,
touch, trackpad, gyro, Steam/X/Menu keys. Only the optional OSK path box may use the
on-screen keyboard.

| # | Operation | Gamepad requirement | Where implemented | Status |
| --- | --- | --- | --- | --- |
| 1 | Open QAM → plugin tab; first focusable element auto-focused | `…` → D-pad → A | `src/index.tsx` (`<Focusable autoFocus>`) | **DEVICE** (code present, uncompiled) |
| 2 | Browse Inbox | Up/Down; A preview; B back | `openInbox()` + `Modal.showListModal` | **DEVICE** |
| 3 | Import + confirm | A "Import" → ConfirmModal → A confirm / B cancel; shows W1+W2 absolute paths | `inspectAndImport()` → `runTwoPhase()` → `showConfirm` | **DEVICE** (confirm payload LOCAL-OK) |
| 4 | View installed list | Up/Down; A details; B back | `ModRow` list + `showModDetail()` | **DEVICE** |
| 5 | Enable / disable (reversible, **no** 2nd confirm) | single A; toast + "History→Rollback" | `toggle()` → `setModEnabled(pid,next,true)` | **DEVICE** (backend LOCAL-OK) |
| 6 | Uninstall + confirm | A → ConfirmModal (exact mod id) → A / B | `doUninstall()` → two-phase | **DEVICE** (backend LOCAL-OK) |
| 7 | Rollback + confirm | D-pad to History → A pick txn → ConfirmModal → A / B | `openHistory()` → `confirmRollback()` | **DEVICE** (backend LOCAL-OK) |
| 8 | Read / dismiss error | D-pad scroll long text; A or B closes; shows code + short hint + log path; **no traceback** | `ErrorView` / `showErrorModal` | **DEVICE** (message table LOCAL-OK) |
| 9 | Refresh | focusable "Refresh" → A; busy state visible; auto-rescan on tab focus | `doRefresh()` + bootstrap `useEffect` | **DEVICE** |
| 10 | (optional) OSK path input | A focus → Steam OSK → B/Enter submit; fully skippable | `ImportBox` (`TextField`) | **DEVICE** (⚠️ V3 props) |
| 11 | **State survives leaving + reopening the QAM tab** | proven via journal + disk, NOT React state | `journal.py` + `engine.status()` reload | **LOCAL-OK** (synthetic tree rereads state; device re-open DEVICE) |

### Focus / dialog requirements (§5.1, apply to all 11)
Deterministic focus order; every interactive element focusable; A activates, B always
back/close; **destructive confirms (uninstall / rollback / Replace / clear quarantine /
Recover "Roll back") default-focus Cancel** while incremental ops (import) may focus
Confirm but must be B-closable; a single unconfirmed A never triggers a destructive
act; no focus trap; disabled items removed from focus order; lists loop or clamp;
long text scrolls with D-pad; visible focus ring + adequate hit area; after an op focus
returns to a known anchor and a readable "Last result" line remains.
→ Implemented in `src/components/Modal.tsx`, `ConfirmModal.tsx`, `ModRow.tsx`,
`src/index.tsx`. **Status: DEVICE** (shape needs ⚠️ V3 confirmation).

---

## Non-functional gates

### G1 — §5.3 onDismount cleanup  → **LOCAL-OK (code) / DEVICE (runtime)**
`src/index.tsx` `useEffect` cleanup:
- `generation` ref bumped on unmount ⇒ stale in-flight RPC results are discarded
  (backend write txns are **never** aborted — they finish atomically and the next open
  reads the result from the journal);
- `addEventListener(PROGRESS_EVENT, listener)` paired with
  `removeEventListener(PROGRESS_EVENT, listener)` using the **same stable reference**;
- all tracked `setTimeout` timers (toasts, progress) cleared;
- `mounted` flag prevents setState after unmount;
- focus returns to QAM; no watcher/timer/lock survives tab close; re-entry re-runs
  `verify()` (refresh) + inbox rescan.
`main.py` `_unload` clears memory only, never mutates game state, leaves
`PREPARED`/`APPLYING` for next-open `E_RECOVERY_PENDING`. A plugin-level
`onDismount` field (if the locked template has one) is intentionally **not** depended
on — ⚠️ V3.

### G2 — §6 three hard constraints, self-certified → **LOCAL-OK (code + data)**
| Constraint | Evidence | Status |
| --- | --- | --- |
| **Never disable SteamOS read-only** | `requires_readonly_toggle:false`; `allowed_write_roots` = 5 (all `$HOME`/user lib/microSD/Decky-managed); `EROFS`→`E_READONLY_FS` refuses with "no files were changed"; no `sudo` anywhere; §3.8 hard-prohibition #1 | **LOCAL-OK** |
| **No root assumption** | `resolve_user()` uses `DECKY_USER`/`DECKY_USER_HOME`/`pwd.getpwnam`, falls back to `geteuid`; `chown` only when `os.geteuid()==0`; wrong owner → `E_ROOT_OWNED`/`E_STATE_OWNED` refusal (never chmod); non-POSIX mount skips ownership check instead of fixing perms; `requires_root:false` | **LOCAL-OK** (Windows-portability fix applied; see README) |
| **No universal one-click** | `universal_one_click:false`; `max_enabled_games_in_mvp:1`; only `rimworld` `status:enabled`; others `planned` + capability gate refuses (`E_CAPABILITY_DISABLED`); UI shows "ONE game only · no universal one-click"; honest Harmony/order limitation | **LOCAL-OK** (data + code), text **DEVICE** |

### G3 — §7 "verify on device / locked versions" → **OPEN / NOT SATISFIED**
Full checklist in [VERIFICATION.md](VERIFICATION.md): V1–V20 + F1–F3, 9 `⚠️ V#`
markers in `*.py` plus frontend `⚠️ V3` markers. **Deviations to report honestly
(实现轮历史快照；2026-11-13 补记见上方「状态更正」与 VERIFICATION.md §H，状态一律未动):**
- no SteamOS device / Decky runtime ⇒ no on-device run;
- no network / npm registry **on this Windows box** ⇒ `pnpm install`, `pnpm-lock.yaml`,
  `tsc --noEmit`, `rollup` build 跑不了；本机构建前 **frontend 8 files uncompiled /
  un-type-checked**（2026-11-13 已在联网 Deck 上补跑构建，见 §H.2）;
- V1 version locking **CLOSED (2026-11-12)** from user-supplied C1/C2/C3 evidence
  (see [VERIFICATION.md](VERIFICATION.md) §A); `package.json` exact-version write-in and
  `pnpm-lock.yaml` still pending, so V2–V8 / G3 remain OPEN;
- R1 said these should be closed *before the first line of file-writing code* — that
  could not be honoured on this box and is recorded, not hidden.

---

## §5.2 — Re-coded error table (46 codes, from `deckymod/errors.py`)

Unified envelope: `{ok, code, message, detail, data, rollback_available, log_path, ts}`.
One code = one short message; code shown in small text for support; **no raw traceback**
(only in the log); every error closable with A/B; `rollback_available` decides whether
a Rollback / History action is offered. Constraint-type messages contain **no**
`steamos-readonly disable`, `sudo`, or `flatpak override` instructions.

`RB` column = `rollback` offered by default (`True` for the 4 txn/recovery codes).
`St` = local status: **OK** = table entry verified against code; **DEVICE** = the
real failure can only be triggered on device.

### Bridge / backend
| Code | Message (short) | Cat | RB | St |
| --- | --- | --- | --- | --- |
| `E_BACKEND_UNREACHABLE` | Backend is not reachable. Reopen the plugin or restart the Steam Deck. | bridge | – | OK |
| `E_BRIDGE` | Communication with the plugin backend failed. | bridge | – | OK |
| `E_UNKNOWN` | An unexpected error occurred. See the log for details. | internal | – | OK |

### Capability / game selection
| `E_GAME_NOT_FOUND` | RimWorld (AppID 294100) was not found in any Steam library. | discovery | – | OK |
| `E_GAME_AMBIGUOUS` | RimWorld was found in more than one Steam library; cannot choose automatically. | discovery | – | OK |
| `E_CAPABILITY_DISABLED` | This action is not available in this version (RimWorld MVP only). | capability | – | OK |
| `E_GAME_RUNNING` | RimWorld is running. Close the game before changing mods. | safety | – | DEVICE (V20) |
| `E_FLATPAK_PERMISSION` | Flatpak Steam uses an isolated library path. This build does not manage it. | environment | – | DEVICE (F3) |
| `E_LOADER_REQUIRED` | This sample game does not need a loader. (Reserved for planned games.) | planned | – | OK |
| `E_PROTON_PREFIX_MISSING` | This sample game does not need a Proton prefix. (Reserved for planned games.) | planned | – | OK |

### Inbox / import / archive
| `E_INBOX_MISSING` | The import folder does not exist. | import | – | OK |
| `E_INBOX_EMPTY` | No ZIP files found in the import folder. | import | – | OK |
| `E_INBOX_UNREADABLE` | A file in the import folder could not be read. | import | – | OK |
| `E_PATH_INVALID` | The given path is not allowed. | safety | – | OK |
| `E_PATH_ESCAPE` | The path points outside an allowed folder. | safety | – | OK |
| `E_NOT_ALLOWED_ROOT` | The target is outside the allowed write locations. | safety | – | OK |
| `E_BAD_ARCHIVE` | The file is not a valid ZIP archive. | import | – | OK |
| `E_ZIP_BOMB` | The archive is too large or too highly compressed to import safely. | import | – | OK |
| `E_ZIP_SLIP` | The archive contains a path that escapes the mod folder. | import | – | OK |
| `E_UNSAFE_ENTRY` | The archive contains an unsafe entry (link, device, or forbidden file type). | import | – | OK |
| `E_DUPLICATE_ENTRY` | The archive contains duplicate file names. | import | – | OK |
| `E_MANIFEST_MISSING` | About/About.xml was not found in the archive. | import | – | OK |
| `E_MANIFEST_INVALID` | About/About.xml could not be parsed. | import | – | OK |
| `E_ID_INVALID` | The mod's packageId is missing or invalid. | import | – | OK |
| `E_FIELD_MISSING` | A required field is missing from About.xml. | import | – | OK |

### Conflict
| `E_DUPLICATE` | This mod (same packageId) is already installed. Use Replace instead. | conflict | – | OK |
| `E_FILE_COLLISION` | A folder with this name already exists and is not managed by this plugin. | conflict | – | OK |

### Filesystem / permissions
| `E_ACCESS` | Permission denied while writing. The location may be read-only. | fs | – | OK |
| `E_READONLY_FS` | The target filesystem is read-only; no files were changed. | fs | – | DEVICE (EROFS) |
| `E_NO_SPACE` | Not enough free space to complete the operation. | fs | – | DEVICE |
| `E_CROSS_DEVICE` | The staging and target are on different filesystems; operation refused. | fs | – | DEVICE (EXDEV) |
| `E_FS_NO_POSIX` | This drive (e.g. microSD/exFAT) has no POSIX permissions; ownership checks were skipped. | info | – | DEVICE (F1) |
| `E_ROOT_OWNED` | A target file is owned by another user; refusing to change its permissions. | fs | – | DEVICE |
| `E_STATE_OWNED` | The game state file is owned by another user; refusing to edit it. | fs | – | DEVICE |
| `E_STATE_SYMLINK` | The game state file is a symbolic link; refusing to edit it. | safety | – | DEVICE |
| `E_STAGING_IN_MODS` | Staging/quarantine must not be placed inside the Mods folder. | safety | – | OK |
| `E_INODE_MISMATCH` | Files changed between the safety check and the write; operation aborted. | safety | – | OK |

### State file
| `E_CORE_MISSING` | Core (ludeon.rimworld) is missing or not first in ModsConfig.xml; refusing to edit. | state | – | OK |
| `E_STATE_CORRUPT` | ModsConfig.xml could not be parsed; refusing to edit it. | state | – | OK |
| `E_STATE_EXTERNAL` | ModsConfig.xml was changed outside this plugin (or by the game on quit). Refresh and retry. | state | – | OK |
| `E_STATE_MISSING` | ModsConfig.xml was not found at the expected location. | state | – | OK |

### Transaction / rollback
| `E_VERIFY_FAILED` | The post-write verification did not match what was planned. | txn | **True** | OK |
| `E_OP_FAILED` | The operation failed and was rolled back where possible. | txn | **True** | OK |
| `E_RECOVERY_PENDING` | A previous operation did not finish. Use Recover / Rollback first. | txn | **True** | OK |
| `E_ROLLBACK_FAILED` | Automatic rollback could not finish. Your data is preserved in the quarantine folder; see the log. | txn | **True** | OK |
| `E_QUARANTINE_FULL` | The quarantine folder is full; uninstall was refused. | txn | – | DEVICE |

**Count: 46 codes** — by `category` (exact, from `ERRORS`): bridge 2, internal 1,
discovery 2, capability 1, safety 7, environment 1, planned 2, import 12,
conflict 2, fs 6, info 1, state 4, txn 5.
**Exactly 4 codes have `rollback=True` by default**: `E_VERIFY_FAILED`,
`E_OP_FAILED`, `E_RECOVERY_PENDING`, `E_ROLLBACK_FAILED`. Any operation may also
set `rollback_available` at its call site; the table above lists the **default**
value from `ERRORS`.

> Note: the `St=OK` rows mean the **code→message mapping and the detection logic**
> are present and unit-tested where a synthetic trigger exists. They do **not** mean
> the real-world failure was reproduced on a Steam Deck. Triggering real `EROFS`,
> `EXDEV`, `ENOSPC`, root-owned files, microSD/exFAT, Flatpak Steam, or a running
> RimWorld process requires the device — those remain **DEVICE / OPEN**.

---

## Local test evidence (this box)

```
python -m unittest discover -s C:\ai\SD\tests -v   -> Ran 33 tests in 0.595s / OK  (LASTEXITCODE=0)
python C:\ai\SD\tests\_verify.py                    -> compileall: OK ; json files: 12 bad: 0
```

Synthetic tree covers: VDF/ACF parse, JSON-safe conversions, `surgical_line_edit`
(Core invariant, byte preservation), ZIP validation (zip-slip / zip-bomb / forbidden
`.exe` / backslash / duplicate entries / manifest errors), capability gate + forbidden
message strings, atomic writes without POSIX-only calls, path resolution (found /
not-found / Flatpak refused), full Engine lifecycle
(install→enable→disable→uninstall→rollback) plus duplicate/collision/path-escape/
game-running/state-drift/state-missing, and `main.Plugin` RPC envelope shape.

During local testing **one real production bug was found and fixed**: `archive.py`
Round 62 note: the mapping-versus-root defect described below was not the last
one in that area. `_strip_single_root()` was also being used to decide *how deep*
a mod starts, while the manifest glob was matched with `fnmatch`, whose `*`
crosses `/`. Those two answers could disagree, and when they did the install
succeeded while writing the mod one directory too deep to ever load. Both facts
now come from the manifest member itself (`archive.locate_manifest`), and an
archive holding more than one mod is refused with `E_MULTI_MOD_ARCHIVE`.
See `docs/ARCHIVE_LAYOUT.md`.

`inspect_mod()` had its `members` mapping reversed (`_strip_single_root()` returns
`{stripped: original}` but the lookup used the original name), so a single-root-wrapped
ZIP unpacked to `Mods/<pid>/<wrapper>/About/About.xml` and post-commit verification
failed with `E_VERIFY_FAILED`. Fixed by inverting the map to `{original: stripped}`.
`engine.status()` was also improved to return `E_STATE_MISSING` instead of an empty
state object when `ModsConfig.xml` is absent.


### §B.18 — 一个写着「只检测」的描述符必须拒绝写入（Round 99 修复；`DEVICE` / `OPEN`）

Round 99 发现 `capabilities.detection_only` **从来没有被任何代码读过**：拒写靠的是另一个
键 `force_read_only`。修好之后两把锁都在。已发布的三个描述符行为不变（`factorio` 两个键
都有；`cyberpunk`/`stardew` 的 `detection_only` 是 false），所以这是**潜伏**漏洞。

代码层已证（`tests/test_capability_enforcement.py` 9 例 + 6 个变异零存活）：
`detection_only` 单独时拒写、`force_read_only` 单独时拒写、两个都不设时允许写入。

| # | 观察项 | 判据 | 状态 |
|---|---|---|---|
| A1 | 一次真实拒写的错误弹窗 | 标题/正文**不含 traceback**，含错误码与日志路径，A/B 都可关闭 | `DEVICE` |
| A2 | 拒写时磁盘没有变化 | 弹出框出现前后，游戏目录的文件数与 mtime 一致 | `DEVICE` |
| A3 | 中英文案 | 中文环境下错误正文是中文，没有英文字面量混进来 | `DEVICE` |

**为什么仍然是 `DEVICE`**：A1–A3 都要看屏幕。这台设备当前活动游戏是 Stardew Valley
（`detection_only: false`），要看到这条拒写要么把活动游戏切成 `factorio`（`planned`
状态，面板会先拒），要么手工改一个描述符——两种都需要真人看屏幕确认，而打开 QAM 需要
真人按 `...`（见 §B.7 末尾的四条失败路径）。

**不新增像素项的判断**：这条修复没有新增任何可见文字，它只是让一句早就存在的话变成真的。
`E_CAPABILITY_DISABLED` 的错误弹窗本身在 §B.5 已有条目。


---

### §B.20 — 已知限制的标题与正文必须是同一句话（Round 101 修复；`DEVICE` / `OPEN`）

`registry/games/stardew.json` 的 `known_limitations`（散文）与 `known_limitation_keys`
（面板按下标查字典的键）最后三行曾是轮转错位的：标题说「没有一键安装」而正文讲 GitHub
覆盖，依次类推三行。字典本身是对的，错的是描述符里的顺序。修复已部署到设备
（`py_modules/registry/games/stardew.json` sha256 `7734fc2c…52308c5`）。

- [ ] **A1（英文）** 打开 Stardew 的「已知限制」，六条**每一条的小标题与随后的正文讲同一件事**。
      特别看第 4/5/6 条：GITHUB COVERAGE / DIRECT URL / 没有一键安装。
- [ ] **A2（中文）** 切到中文，同样六条，标题与正文仍然同一件事。
      中文值本来就是对的语言，这一项验的是**顺序**，不是翻译。
- [ ] **A3（无渲染退化）** 标题不是裸键名（屏幕上不应出现 `LIMIT_GH_COVERAGE` 这样的字样）。

代码层已证：`tests/test_descriptor_key_alignment.py` 11 例；5 个变异零存活
（轮转回去 / 键名写错 / 删一个键 / 调换字典两个值 / 改名用户游戏的键）。
真机值层已证：`.decky-probe/r101_deck.py` 在设备上 `status answered PASS`、
`columns are equal length PASS`、`every row is one subject PASS []`，且同一套逻辑
喂旧顺序会精确报出 `[(3,'LIMIT_NO_UNIVERSAL'),(4,'LIMIT_GH_COVERAGE'),(5,'LIMIT_DIRECT_URL')]`。

未覆盖：这一项**只**验 Stardew 的六条。`cyberpunk.json` 三条与 `rimworld.json` 两条
也在同一套检查里，但设备上没有它们的活动游戏状态，只能靠测试。

## Sign-off checklist (for a real device)

- [ ] V1 pinned (template commit + Decky Loader version) — [VERIFICATION.md](VERIFICATION.md)
- [ ] V2–V8 closed; `pnpm-lock.yaml` committed; `tsc --noEmit` + `rollup` green
- [ ] V9–V20 + F1–F3 closed with recorded on-device values
- [ ] All 11 §5.1 ops confirmed on a gamepad (focus, B-closable, busy state)
- [ ] G1 onDismount cleanup observed (no stale timers/subscribers)
- [ ] G2 three hard constraints re-checked on device (no readonly toggle, no root, no universal one-click)
- [ ] §5.2 error table spot-checked: at least `E_GAME_NOT_FOUND`, `E_ZIP_SLIP`,
      `E_DUPLICATE`, `E_FILE_COLLISION`, `E_STATE_EXTERNAL`, `E_READONLY_FS` (or
      equivalent), `E_ROLLBACK_FAILED` — each shows code + short message + log path,
      A/B closable, no traceback, no forbidden instructions
- [ ] Honest limitation shown in UI (Harmony / append_to_end / no solver)

Until every box is ticked, the build is **"implemented + backend self-tested; device
acceptance OPEN"**.

---

### §B.21 — 确认弹窗的文案不得塌陷（Round 102 修复；`DEVICE` / `OPEN`）

Round 102 审计了 10 个确认分支，结论是**模板与变量当前全部对得上**（`MISSING 0` /
`NO_TEMPLATE 0`），所以这一条不是「修好一个坏掉的东西」，而是**给一个本来就对的关系
加上守卫**。它仍然要人看一眼，因为守卫检查的是静态文本，而屏幕上塌陷的样子很特别：
名字被删掉、框住它的标点还在，看起来像错字而不像 bug。

代码层已证：12 例（`tests/test_confirm_placeholder_contract.py`）+ 6 个变异零存活。
其中 `test_a_substitution_really_does_render_empty` 直接镜像 `format()` 的语义，断言
`CONFIRM_INSTALL_XML` 少了 `target` 之后渲染成
`'Install Some Mod (some.mod) to ? State file: '`——即这**确实**是用户会看到的样子。

- [ ] **A1（卸载确认）** 在 Stardew 上卸载一个 mod，确认弹窗正文是一句完整的话：
      mod 名与目录都在，**没有连续两个空格、没有孤零零的 `?` 或 `:`**。
      抽到过塌陷的症状是 `'... to ? State file: '`（变量名没了、标点还在）。
- [ ] **A2（禁用确认带依赖）** 对一个**有依赖者的** mod 点「禁用」，确认弹窗要点名
      那几个依赖者；同样是完整句子，不是 `'Disable ? in ModsConfig.xml?'` 这种。
- [ ] **A3（中文）** 切到中文重复 A1，**中文句子同样不能有塌陷**。
      中文负载走 `zh-CN` 字典，译者可以加英文没有的占位符——这正是一条独立的风险。
- [ ] **A4（接管确认）** 如果设备上有外部管理器接管的 Mods（`readOnly`），点「接管」
      看确认正文。它的 `confirm_vars` 里带一个从不渲染的 `what`——**屏幕上不应出现
      任何 `{what}` 字面量，也不应因为它而多出空行**。

**不新增新功能项**：本轮补的 14 个 `ConfirmPlan` 字段一个都没有 UI 读取，屏幕上不会有
任何新内容。A1–A4 全是回归面。

---

### 为什么 Round 103 没有新增验收项

Round 103 修了两个字符串，但**没有一个是正常操作能看到的**：

1. **`E_NO_CONFIRM` → `E_UNKNOWN`**（`src/uninstallFlow.tsx:61`）。那条分支只在
   后端答 `ok: true` 却没带 confirm 载荷时走，而 `deckymod/smapi.py` 的
   `_uninstall_inner` 在 `after_confirm=False` 时**总是**返回 `phase: "confirm"` +
   `confirm_key`。要看到这条分支得先改后端。
2. **`registry/loaders/smapi.json` 的 `on_detect`**。那个键从来没有读者，
   改动不改变任何运行时行为。

所以这一轮的证据只能到代码层（`tests/test_error_reachability.py` 18 例 + 8 个变异零存活 +
真机 RPC 冒烟）。如果有人想验第 1 条，做法是：临时把
`deckymod/smapi.py` 的 `_uninstall_inner` 确认分支改成直接返回 `ok({"uninstalled": ...})`，
然后点卸载——面板中央应当显示「出了点问题。」而不是 `E_NO_CONFIRM`。**这需要改后端，
不是一次普通操作，所以没有列成验收项。**

---

### §B.22 — 加载器那一行要把启动项文本给出来（Round 104 修复；`DEVICE` / `OPEN`）

四份 loader 描述符声明了 `launch_requirements.launch_options_template`，三句用户能
读到的文案承诺「面板会显示这行文本，你自己粘进 Steam」，而**没有任何代码读过这个字段**
（`grep -rn launch_options_template --include=*.py --include=*.ts --include=*.tsx .`
是 0）。最刺眼的是 `deckymod/root_merge.py` 的 `_loader_confirm_text`：那句话就在
**安装 loader 的确认弹窗正文里**，说完下一屏本该显示，结果什么也没显示就装完了。

本轮把它接到 loader 行上。插件仍然**永不写**启动项。

| # | 走一遍 | 期望 |
|---|---|---|
| B1 | 游戏设置 → 「Mod loaders」区，找 `BepInEx 5` | 该行下方多出一行 `Steam launch options: WINEDLLOVERRIDES="winhttp.dll=n,b" %command%`，**文本与描述符逐字相同** |
| B2 | 找 `SMAPI`（若有） | 显示的是 `"${GAME_ROOT}/StardewModdingAPI" %command%`——**不是** `WINEDLLOVERRIDES` 形态（它的模板本来就不是 DLL override） |
| B3 | 中文界面重复 B1 | 显示「Steam 启动项：WINEDLLOVERRIDES="winhttp.dll=n,b" %command%」，**`{line}` 不得原样出现** |
| B4 | 一个没有声明模板的 loader（若列表里有） | 该行**不得**出现「Steam launch options: 」这样的空标签 |

**B4 是这一轮最容易做错的地方**：模板为空时必须渲染空串，不能渲染标签。代码里是
`const optLine = opt ? ... : ""`，`test_an_empty_template_renders_nothing` 钉住了它，
但**只有屏幕能证明**。

**为什么全是 `DEVICE`**：这四行的证据全在渲染结果里。代码层已经证明数据流贯通
（`tests/test_loader_launch_options.py` 12 例 + 7 个变异零存活），能证明的到此为止。

---

### 为什么 Round 106 没有新增验收项

Round 106 修的是 `registry/games/stardew.json` 的 `loader_detection.on_external_manager`：
它的值原本是 `"E_EXTERNAL_MANAGER (read-only mode)"`，一个以错误码开头、后面跟着散文
的字符串。`ModError` 的构造是精确查表，所以这个值若被传给 `ModError`，会被改写成
`E_UNKNOWN` 并配上「An unexpected error occurred」——原因会消失。

**为什么没有可签核的像素**：

1. **这个键零读者**。`grep -rn "on_external_manager" main.py deckymod/ src/ tests/`
   一处都没有，自 Round 39（2026-11-17）起就是这样。改它的值不改变任何运行时行为。
2. **修的是「若将来有人接上会怎样」，不是「现在会怎样」**。所以无论怎么操作面板，
   屏幕上都不会有任何变化。
3. 引擎在 `deckymod/smapi.py:290` 无条件 `raise ModError("E_EXTERNAL_MANAGER", ...)`，
   **故意不让描述符削弱这个拒绝**（Round 53 的决定）。所以这个键在设计上就不该被读。

**能签核的部分**（全部已在代码层与真机侧完成，无需目视）：

| 项 | 证据 |
|---|---|
| `ModError` 确实会把带括号的码改写成 `E_UNKNOWN` | `tests/test_error_reachability.py` 的行为用例，实测三个值 |
| 全 registry 只有这一处这种形态 | 扫全部 `registry/**/*.json` 字符串值，结果 1 处；已修 |
| 修复是可复核的 | 值现在是裸码 `E_EXTERNAL_MANAGER`；旁边有 `on_external_manager_note` 说明；测试断言后端完全不含这个字符串 |
| 别名式读取也防得住 | 变异把读取写成 `(d.get("loader_detection") or {}).get(...)` 也被抓（第一次没抓住，见 §三十四） |

**结论**：不需要新增 `DEVICE` 项。这是连续第四轮「修了但屏幕上没有可见变化」
（Round 99 的 `detection_only`、Round 100 的部分、Round 103 的两个码、Round 106 这一个）。

---

### 为什么 Round 107 没有新增验收项

Round 107 修的是 `deckymod/root_merge.py` 的 `_is_protected`：它只认识**末尾**的星号，
而 `registry/games/cyberpunk.json` 的 `protected` 里写着 `bin/x64/*.dll`（星号在中间），
于是那条守卫六年来只匹配过它自己的字面写法。

**为什么没有可签核的像素**：

1. **它防的那类文件今天已经被另一层拒掉了。** `bin/x64/version.dll` 不在任何声明的写根
   （`archive/pc/mod`、`mods`、`bin/x64/plugins`、`r6/scripts`、`red4ext`）里，所以
   `_in_write_roots` 更早一步把它拒成 `unrouted`。这一轮修的是**第二条防线**。
2. **要看见它，得构造一个「在写根内、同时又该被 protected 拦住」的路径**——按当前
   cyberpunk 描述符，这样的路径不存在（`bin/x64/plugins/*` 是写根且不在 `protected` 里）。
   也就是说：修复本身没有改变任何一次真实安装的结果。

**能签核的部分**（全部已在代码层完成，无需目视）：

| 项 | 证据 |
|---|---|
| 修前那条通配符只匹配字面量 | 三行实测：`bin/x64/*.dll` True、`bin/x64/version.dll` False、`bin/x64/some.dll` False |
| 用 `fnmatch` 修是错的 | 实测 `fnmatch("bin/x64/plugins/winhttp.dll", "bin/x64/*.dll")` = True，而 `bin/x64/plugins` 是写根 |
| 一个 `*` = 一个路径段 | `tests/test_protected_globs.py` 15 例，其中「星号不跨斜杠」点名了写根 |
| 真实描述符确实被保护到 | 同一套件里有一条**拿 `registry/games/cyberpunk.json` 而不是合成数据**的用例 |
| 无星号的条目行为不变 | `TestPlainEntriesAreUnchanged` 三例 |

**结论**：不需要新增 `DEVICE` 项。这是**连续第五轮**修了但没有可见变化
（Round 99 `detection_only`、Round 103 两个码、Round 104 的启动项行有像素但 §B.22
未签、Round 106 `on_external_manager`、Round 107 这条通配符）。

这一点本身值得记：**过去五轮里唯一在屏幕上有变化的修复，是 Round 104 那两行启动项文本**
——而那两行至今没有人看过。

### 为什么 Round 108 没有新增验收项

Round 108 修的是 `registry/games/cyberpunk.json` 里两份「不要碰」清单的分歧：
`paths.protected`（唯一被代码读的）与 `safety.never_touch`（人读的）双向漂移了六年。

**为什么没有可签核的像素**：

1. **新增的那条守卫今天走不到。** `bin/x64/*.exe` 现在会被 `_is_protected` 判为受保护，
   但 `bin/x64` 不在任何声明的写根里 —— 所以没有任何 .zip 能让一个成员走到
   `_is_protected("bin/x64/red4ext.exe")` 这一步。它先被 `_in_write_roots` 拒成 `unrouted`。
   面板上看到的仍然是「这不路由到任何写根」，而不是「这是受保护文件」。
2. **另外三条改的是文档。** `bin/x64/Cyberpunk2077.exe`、`r6/cache`、`tools` 早就被拒，
   这轮只是让 `never_touch` 把它们写出来——而 `never_touch` 没有任何读者，
   所以这个改动对运行时是零效果。

**能签核的部分**（全部已在代码层完成，无需目视）：

| 项 | 证据 |
|---|---|
| 两份清单现在命名同一集合 | `set(paths.protected) == set(safety.never_touch)`，8 项；`test_the_two_lists_are_the_same_set` |
| 承诺过的那条 glob 现在被读 | `bin/x64/red4ext.exe` / `bin/x64/d3d11.exe` → `_is_protected` True |
| 它没有吞掉写根 | `bin/x64/plugins/winhttp.dll` 与 `bin/x64/plugins/x.exe` → False |
| 三条静默执行过的现在有名字了 | `never_touch` 含 `bin/x64/Cyberpunk2077.exe`、`r6/cache`、`tools` |
| 普通目标仍可装 | `archive/pc/mod/x.archive` → False |
| `safety` 九个键各有归属 | `SAFETY_KINDS` 四类表 + 「新键不分类就红」 |

**结论**：不需要新增 `DEVICE` 项。这是**连续第六轮**修了但没有可见变化
（Round 99、103、104 的启动项行有像素但 §B.22 未签、106、107、108）。

**过去六轮里唯一在屏幕上有变化的修复，是 Round 104 那两行启动项文本**（§B.22 B1–B4，
`DEVICE`/`OPEN`）。它需要有人按下 `...` 键打开 QAM 才能关闭，而这件事从 Round 81 起
一直没有发生过。
