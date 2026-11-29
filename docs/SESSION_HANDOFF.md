# 会话交接说明（2026-11-27）

本文件用于把上一轮会话的全部结论交代给新会话。读完这一页即可接手，不需要翻历史。

---

## 一、环境与硬约束

| 项 | 值 |
| --- | --- |
| 工作区 | `C:\ai\SD` = Decky MOD Manager（`deckymod/` 纯标准库 Python 后端 + `src/` TS/React 前端，52 个稳定错误码） |
| Deck 地址 | `deck@192.168.66.191` |
| Deck SSH | `ssh -i C:/ai/SD/.decky-probe/ssh/dshdeck2 -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=NUL deck@192.168.66.191 "<cmd>"` |
| Deck sudo 密码 | `1234`（`sudo -n` 不可用，必须 `echo 1234 \| sudo -S`） |
| Python | `C:/Users/cheng/.dsh/dsh-runtimes/dsh-next-primary-runtime/dependencies/python/python.exe` |
| Node | `.../dependencies/node/bin/node.exe` |
| pnpm | `.../dependencies/pnpm/bin/pnpm.mjs` |
| 测试启动器 | `C:\ai\SD\.decky-probe\run_tests.py`（**必须用它**，见第六节） |

**踩坑提醒**

- `pwsh` 工具已不存在，一律用 `ops_bash`（bash 语法）。
- ssh 一定往 stderr 打 "Permanently added ... known hosts"，导致 exit code 1 —— 这不代表命令失败。
- scp 后先 `ls -la` 确认文件落地再执行；heredoc 经 PowerShell 会炸，改 scp `.sh` 到 `/tmp` 再 `bash`。
- Deck 上无 node/npm，无 `dig`/`nmap`/`traceroute`/`ping6`。

**用户硬约束**

- 用户 (m00549)：「无法在局域网中连上我的手机加速游戏，**302保留**」——302 必须保留，不要再提关闭它。
- 用户只需保留雷神一个加速器（m00758），UU 与奇游均已卸载。

---

## 二、已完成的诊断结论

### 1. Deck「没法联网」= 手机热点断连，不是硬件

- 物理层健康：wlan0 `192.168.66.191/24`、SSID「苹果味」5GHz 5260MHz、signal -23~-56 dBm、tx/rx errors 0、UDP:53 打三个上游全 rcode=0。
- 真因：曾连手机热点「REDMI K100pm」（2.4GHz CH11、BSSID `f6:a8:c1:41:8b:e1`、网关 10.23.42.x、DNS 10.23.42.123），热点消失 → NetworkManager `state change: activated -> failed (reason 'ssid-not-found', managed-type: 'full')`，卡约 1 分钟后回落「苹果味」。
- 已用 sudo 把该 profile 的 `connection.autoconnect` 改为 `no`。

### 2. 302 保留，且 GitHub 模块已修

- `/etc/hosts` 有 **577 条** `127.0.0.1 <域名> #S302`，由 caddy 反代，配自签证书 `CN=steamcommunity.com`（2036 到期）。
- GitHub 约 50% 502 的真因：caddy 上游 `3.ghmain.steam302.xyz` NXDOMAIN（`dial tcp: lookup 3.ghmain.steam302.xyz on 127.0.0.53:53: no such host`）。
- 修法（已执行）：备份 `S302.ini` → `S302.ini.bak-20261125-105708`，`sed -i 's/^github=1$/github=0/'`，重启服务 → hosts 577→**534**，github.com **30/30 全 200**；商店/社区/工坊/SteamAPI 未受影响。
- 恢复命令：`sudo cp .../S302.ini.bak-20261125-105708 .../S302.ini && sudo systemctl restart steamcommunity302`。
- google/youtube 仍是 118 字节占位页（302 功能开关所致），非故障。

### 3. 手机侧

- `192.168.66.79` 反解 = **`REDMI-K100-Pro-Max.lan`**（MAC 随机化 `3a:2c:6b:6a:a7:0b`）。
- 1–65535 全端口扫描**只开 TCP 17200**（私有协议、无 banner、不响应 mDNS/SSDP）。
- 路由器 `192.168.66.1` = OpenWrt/LuCI，只开 53/80，`/cgi-bin/luci/` 返回 403 → 无法免登录读 DHCP 租约。
- `deck.uscheng.kg` / `console.uscheng.kg` / `uscheng.kg` 三处 **NXDOMAIN**（阿里 DoH `"Status":3`）→ deckbuddy 命名隧道从未生效，`tunnel_total_requests 0`。
- 局域网内真正可用的 DSH：**8790 = xinglv-remote**（真前端「行旅 · 远程控制台」）；8789 只是 API（`/` 返回 404）。8790 配对流程端到端验证通过（loopback 泄 token+pairCode、LAN 只给 6 位码、Host 白名单只认 `192.168.66.191`）。

### 4. 键盘 / OSK

- **系统 OSK 从未坏**：Game Mode 下 `SP Keyboard_uid0`（1280×360）历史成功 160+ 次。
- **插件输入框弹不出键盘不是写漏属性**：`@decky/ui` **4.16.5** 的 `TextFieldProps` 无任何 OSK 字段（无 bShowOSK）；`src/components/ImportBox.tsx` 用的就是这个组件。Steam 的 `ShowVirtualKeyboard()` 只对经 CommonUI TextField 注册过 focus/click 的元素生效，且 `pointerType==="mouse"` 会被跳过。
- 桌面模式 `plasma-keyboard` 崩溃根因（coredump 确证）：缺 `XDG_RUNTIME_DIR`/`WAYLAND_DISPLAY`（`QGuiApplicationPrivate::createEventDispatcher()` SIGABRT）；kwin 侧缺 `QT_IM_MODULES=qtvirtualkeyboard`（**复数**，必须设在 **compositor 侧**）。
- **决定性突破**：`qdbus6 org.kde.KWin /VirtualKeyboard org.kde.kwin.VirtualKeyboard.forceActivate` 能让 `visible` 从 false 变 true（三轮可重复 + grim 截图确认）。
- 已按用户要求**全部回滚** 6 处配置，`kwinrc` 恢复 fcitx5 `InputMethod[$e]`，`kxkbrc` 写 `ModelList=pc104`。
- 蓝牙键盘 `13:05:AA:11:95:14` 始终 `Connected:no`；用户已插 XCTECH 无线键盘（`sysrq kbd event7`）可用。

### 5. 加速器：只留雷神，且已验证真生效

- 原有 3 套：网易 UU（`uuplugin.service`，16363）、雷神 leigod（`leigod_plugin.service`，5588/6066/10001）、奇游 qy_acc（inactive 留 5 个孤儿进程，7169/7167）。
- **UU 与奇游已卸载**，只剩 `leigod_plugin.service`。
- 雷神绑定成立：`accelerator.ini` token `af526cc7f654413c8131969fbd586057` / `user_id 145019755`；`/tmp/acc/log/web_api.log` 有 `tag":"Android-v3.0.1"` 请求全 `code:0`，`sn` = Deck MAC `50:5a:65:5f:9a:b9`。
- **雷神协议是 HTTP+JSON over TCP 5588**（不是 WebSocket——早前 WS 握手全 badRequest 是探错角色）。
- 不加速的根因：`/tmp/acc/acc_core_conf.json` 的 `acceleration: []` 为空。
- **加速已验证生效**：`tun_PC` UP + `10.20.0.1`、`ip rule 32765: from all fwmark 0x102 lookup 102`、隧道 `114.132.244.5:26255` `lost_persent:0`、`is_acc(1)` 31–75 次命中。
- **每次关闭都是手机端主动 `stopAcc`**（`signo:10` → daemon `status:0`），不是崩溃。
- 雷神自带每日 03:30–03:59 自动重启策略（`new_upgrade_conf.json`）。

### 6. 音量键物理无响应（**未修好，等用户操作**）

- 软件链路全正常：`wpctl`/`pactl` 立即生效；uinput 注入 `KEY_VOLUMEUP` 让 0.45→0.50；`xdotool key XF86AudioRaiseVolume` 亦生效。
- Deck 扬声器在 **card 1（acp5x）**，card1 无 Master 控件（194 个里没有），音量靠 PipeWire 软件混音——`amixer sget Master` 读到的是 card 0（HDMI），这是早前误判来源。
- **物理音量键零事件**：全机只 `/dev/input/event3` 声明 `KEY_VOLUMEUP/DOWN` 且未被 EVIOCGRAB；`hid-steam` 的 `0003:28DE:1205.0003` connected 后 0.5–1 s 即 disconnected、`report_descriptor` 仅 38 字节、Usage Page `0xFFFF`、不含 Consumer 音量用法；跨 boot 长期如此。
- 待用户执行：**完全关机再开机**（非重启）重置 EC → 不行则关机按住「音量减」+电源进 BIOS 测按键 → 再不行走 Valve 售后。

---

## 三、Round 81（已完成）

对应任务 ①③⑤⑥。

- **① root_merge 补 handover**：
  - `deckymod/smapi.py` 加钩子 `def _handover_roots(self, r) -> list: return [r.mod_root]`。
  - `_handover_inner` 重构为多根（逐根 survey → 整体裁决 → 每根一个 quarantine 子目录 → **每根一条 `MODS_HANDOVER` 事件**）；单根保持历史布局字节不变。
  - 新增模块级 `def _slug(path)`（绝对路径 → `[A-Za-z0-9._-]`，末 120 字符）。
  - `deckymod/root_merge.py` 覆写 `_handover_roots`，走 `self._write_roots()`（绝对路径，因 survey 要比 `st_dev`）。
  - `deckymod/engine.py` 与 `deckymod/smapi.py` 回滚由 `next(...)` 改为遍历**全部** `MODS_HANDOVER` 事件（原只还原第一个根）。
  - `tests/test_handover_multiroot.py` 19 用例；反向验证 `hands[:1]` 精确失败 `second root was not restored`。
- **⑥ 分辨率 / 「贴图位移」**：真因是内联 `height:"auto"` + 自定义 `padding` 覆盖 Steam `DialogButton` 自身几何，使焦点环/底图脱钩（代码里 0 张图片、0 处 absolute）。已删覆盖、badge 改固定高度、`PanelSectionRow`→`div`、统一导出 `MODAL_BODY_STYLE`（含 `minHeight:0`）、补 `wordBreak`。`tests/test_panel_layout_rules.py` 10 用例（**断言前必须 `_strip_comments`**）。
- **⑤ 按钮审计**：15 个按钮（`import` 8 / `more` 4 / `games` 2 / 常驻 2 条件）写入 `docs/PANEL_LAYOUT.md`，并纠正三处过期描述。

## 四、Round 82（已完成）

对应任务 ③。

- 新增 `deckymod/update_check.py`：四态 `current|outdated|unknown|error`、`MAX_CHECKS=25`、**只报告不下载**（免费账号 403 是政策）。
- 三条诚实规则：只查 manifest 里写了 Nexus id 的；版本比重复用 `manifest._version_tuple`（"1.2"=="1.2.0"）；无数字版本返 `unknown`，**绝不为 `current`**。
- 接线：`main.py` RPC `check_mod_updates`、`src/api.ts`、`src/types.ts`、`src/index.tsx` 按钮、i18n 中英各 6 个 key。
- `tests/test_update_check.py` 24 用例。
- **关键教训**：fake opener 必须返回带 `.status`/`.read()` 的 **response 对象**；返回 dict 会让 `nexus._raw` 读成 status 0、全员报 error。
- 文档：新增 `docs/UPDATE_CHECK.md`；更新 `docs/NEXT_FEATURES.md` P2#8、`docs/HANDOVER.md`、`docs/README.md`、`README.md`。

---

## 五、当前验证状态

```
1263 用例全绿（skipped=16）；**Round 96 已部署并在真机上验过**（9/9 PASS，见 §二十五末尾）。Round 97/98 只加脚本与测试，`src/` 未动。Round 99 只改 `deckymod/smapi.py` 一个函数，`src/` 也未动。**Round 100 改了 `src/i18n/*.json`、`src/index.tsx`、`src/components/ErrorView.tsx`（`ERR_TITLE` → `ERROR_TITLE`）→ 两个 bundle 必须重新部署。** Round 101 只改 `registry/games/stardew.json` 与测试，`src/` 未动 → **bundle 不重传，但 registry 必须传**。Round 102 只改 `src/types.ts` 的类型声明与测试 → **产物逐字节不变（252970 B / `ca500cb0…`），bundle 无需重传**。Round 103 改了 `src/uninstallFlow.tsx`（去掉前端自造的 `E_NO_CONFIRM`）与 `registry/loaders/smapi.json` → **产物 253498 B / `f932f6c8…`，两个 bundle 与一份 registry 都要传**。 Round 104 改了 `main.py`（`_loader_offers` 多发两个字段）+ `src/index.tsx`/`src/types.ts`/两个字典 → **产物 254501 B / `73006c58…`，两个 bundle 与 `main.py` 都要传**。 Round 105 只改 `deckymod/paths.py` 一个函数 → **产物逐字节不变（254501 B / `73006c58…`），bundle 不重传，但 `py_modules/deckymod/paths.py` 必须传**（已传，13/13 PASS）。 Round 106 只改 `registry/games/stardew.json` 与测试 → **产物同样逐字节不变，bundle 不重传，但 `py_modules/registry/games/stardew.json` 必须传**（已传，5/5 PASS）。 Round 107 只改 `deckymod/root_merge.py` 的通配符匹配 + 测试 → **产物同样逐字节不变，bundle 不重传，但 `py_modules/deckymod/root_merge.py` 必须传**（已传，9/9 PASS）。 Round 108 只改 `registry/games/cyberpunk.json` 与测试 → **产物依然逐字节不变（254501 B / `73006c58…`），bundle 不重传，但 `py_modules/registry/games/cyberpunk.json` 必须传**。
tsc --noEmit → exit 0
rollup -c    → exit 0（dist/index.js 254501 B / 73006c58…，Round 105–106 与 Round 104 逐字节相同；Round 103 是 253498 B、Round 96 是 252954 B、Round 100–102 是 252970 B）
```

> **Round 101 修的是「两列平行字段的第三列」**（`registry/games/stardew.json` 的
> `known_limitations` 与 `known_limitation_keys` 最后三行整组轮转 → 面板上一句关于
> 「没有一键安装」的标题配一句关于 GitHub 覆盖的正文；新建
> `tests/test_descriptor_key_alignment.py` 11 例，5 变异零存活；注入一个不存在的键
> 曾让 1160 条用例全绿，这就是 Round 95 那次豁免的代价）。用例数 1160 → **1171**。
> 产物字节数不变，**registry 文件已单独部署**（见 §二十九末尾）。

> **Round 100 把「错误码三个面向」变成一条可检查的规则**（新建
> `tests/test_error_surface_contract.py` 12 例：表的每个码在两个字典里都有句子、
> 每个码在前后端都作为字面量出现过、每个分类都有文案、两字典互相对齐；并顺手把
> `ERR_TITLE` 改名 `ERROR_TITLE`——它是个通用标题，占着 `ERR_` 前缀会被当成错误码），
> `dist/index.js` 从 252954 B 变成 **252970 B**（+16），**两个 bundle 必须重新部署**。
> 后端零改动。用例数 1148 → **1160**。
>
> **Round 96 把尺子推到 `main.py` 自己拼的 11 个信封**（`src/types.ts` 新增
> `DownloadFlowData`/`DepRow`/`DepResultData` 三个接口；`src/api.ts` 三个 wrapper 与
> 三行 `callableHandles` 同时改；`src/depsFlow.tsx` 删掉自己的两份本地声明改为别名；
> `tests/test_rpc_payload_surface.py` 修三个扫描器缺陷并加 7 例），`dist/index.js`
> 从 252974 B 变成 **252954 B**（-20：`gh_download`/`download_url` 零调用点，
> 可摇树的部分被摇掉了）——**两个 bundle 必须重新部署**。后端零改动。
> 用例数 1124 → **1131**。
>
> **Round 95 改了两个句子和一个测试**（`INBOX_SUB` 的 `{path}`→`{roots}` 两个字典、
> `src/index.tsx:1094` 一处 `t("STATUS_FAILED", "Failed")` 没有变量、新建
> `tests/test_i18n_placeholders.py` 9 例），所以 `dist/index.js` 从 252978 B 变成
> **252974 B**（-4，因为 `Inbox: {path}` 比 `Looking in:\n{roots}` 短，而旧串在产物里
> 出现两次）——**两个 bundle 必须重新部署**。后端零改动。用例数 1115 → **1124**。
>
> **Round 94 只改类型声明**（`src/types.ts` 补 17 个字段与 1 个新接口、删 2 个死接口；
> `src/api.ts` 两行 callable 与它自己的 wrapper 对齐；`src/autoImport.tsx` 一处被新声明
> 暴露的错类型改成 `Envelope<InspectData>`），**类型不进 bundle**，所以 `dist/index.js`
> 与 Round 93 已部署的那份**逐字节相同**（`19c51091e1202914cba8a4bac3ab3c7e27358e8aea38245b39f2ca48bcbe0e6e`，
> 252978 B）。**设备无需重新部署**；`.map` 变了（295265 B / `aea35687…`），但它只用于调试。
> 用例数 1102 → **1115**（`tests/test_rpc_payload_surface.py` 13 个）。
>
> **Round 93 也改了前端**（`src/types.ts` 的 `LoaderLogData` 删 2 个从不发送的字段、
> 补 `unknown`；`StatusPaths` 补 `write_roots`；`src/index.tsx` 的 loader-log 行多了
> `ll.unknown`；两个字典各加 `LOADER_LOG_UNKNOWN`），所以 `dist/index.js` 从
> 252707 B 变成 **252978 B**（+271），**两个 bundle 必须重新部署**；后端零改动。
> 用例数 1093 → **1102**（`tests/test_status_shape_contract.py` 9 个）。
>
> Round 90 只改后端（`deckymod/{quarantine,smapi,root_merge,engine}.py`）与测试，
> 前端只改了 `src/types.ts` 的一段注释，所以产物字节数不变、**两个 bundle 无需重新部署**，
> 但 `main.py` 之外的四个模块必须传。用例数 1056 → **1077**（`tests/test_rollback_ownership.py` 21 个）。
>
> Round 91 仍然只改 `deckymod/root_merge.py` 与测试，产物**依旧 251923 B**。
> 用例数 1077 → **1083**（`tests/test_journal_contract.py` 5 个 + `test_rollback_ownership.py`
> 里补的 1 个）。这一轮**只改 `root_merge.py` 一个生产文件**，部署也只需传它。

公共 RPC 从 38 降到 **30**（Round 88 删了 8 个），i18n 从 473 降到 **448** 键。
用例数下降不是退化：删掉了 `test_nexus_credentials.py`（446 行）与
`test_update_check.py`（248 行）两个整套，新增的比删掉的少。

Round 86 比 Round 85 多 28 个用例（`tests/test_engine_capabilities.py` 的 19 个 +
修测试时补的 9 个断言），产物大 593 B（多了两句 `getattr` 守卫，没删代码）。
`0.6875rem` 仍 1 次、`border-box` 3 次、`ERRR_` 48 次（新增 `ERRR_NO_FOMOD` /
`ERRR_NO_MEMBER_ROOT` 两条）。

Round 87 比 Round 86 多 14 个用例（`tests/test_reinstall_ownership.py`），**产物一个字节没变**
——这一轮只改 `deckymod/root_merge.py`，`dist/` 无需重新部署。

Round 88 的产物**小了 15759 B**（264303 → 248544），这是删掉 key 界面与更新检查按钮的直接结果。

Round 89 续的产物**大了 1295 B**（248544 → 249839）：三条写入判据从「引擎名」改为
「能力标志」、`readOnly` 去掉引擎名前提、只读三块（横幅 / 接管按钮 / 为什么只读）
一并改成只判 `readOnly`，另加描述性注释。

Round 89d 的产物**又大了 2084 B**（249839 → 251923）：标题改读 `status.game.name`，
`importSuccess` 与 `showInfo` 副标题改读 `capabilities.enable_disable`，加载器行去掉
硬编码的「SMAPI」，i18n 换 7 键为 8 键（447 → 448）。

`tsconfig.json` 现在带 `noUnusedLocals` + `noUnusedParameters`，由
`tests/test_suite_hygiene.py::TestTheCompilerStillLooksForDeadCode` 钉住。

**变异验证**（`.decky-probe/r86_mutate.py`）：在副本里逐个改坏 Round 86 的每处修复，
确认对应用例真的会红。10 个 mutation 全部被抓，零存活。详见 §十三。

命令：

```bash
cd /c/ai/SD
PY="C:/Users/cheng/.dsh/dsh-runtimes/dsh-next-primary-runtime/dependencies/python/python.exe"
"$PY" .decky-probe/run_tests.py          # 全量
"$PY" .decky-probe/run_tests.py tests.test_handover_multiroot -v

PNPM="C:/Users/cheng/.dsh/dsh-runtimes/dsh-next-primary-runtime/dependencies/pnpm/bin/pnpm.mjs"
NODE="C:/Users/cheng/.dsh/dsh-runtimes/dsh-next-primary-runtime/dependencies/node/bin/node.exe"
"$NODE" "$PNPM" run typecheck
"$NODE" "$PNPM" run build
```

---

## 六、测试基建的坑（必须知道）

`C:\ai\SD\.decky-probe\run_tests.py` 存在的唯一理由：Windows DSH 沙箱下 `tempfile.mkdtemp()` 用 `mode=0o700` 建目录，其内部**再也无法 makedirs**（22 个假 PermissionError，`os.chmod` 也修不了，必须在创建时不给 mode）。

另外 `tests/` 没有 `__init__.py`，discovery 必须用 `top_level_dir=tests`。

**不要用 `python -m unittest` 直接跑**，会有 22 个假失败。

---

## 七、仍然开放的事项

| # | 事项 | 需要谁 |
| --- | --- | --- |
| 1 | **真机目视 Decky 面板**（`docs/ACCEPTANCE.md` 里 54 处 `DEVICE`、28 处 `OPEN` 全未签核；Round 83 又新增 §B.5 的 4 项 R1–R4） | 用户：在 Game Mode 打开 QAM，agent 无法按 `⋯` |
| 2 | ~~真机写入签核改 Stardew Valley（413150）~~ **Round 89 已完成**：设备上第一次 file_drop 真实写入，9 项全 PASS（安装 / 落盘 / status 读回 manifest / 禁用挪出 / 启用挪回 / 卸载 / 文件夹消失），见 `docs/ACCEPTANCE.md` §B.8。**剩余的是「面板像素」那一半，并入第 1 项** | — |
| 3 | **音量键物理无响应** | 用户：完全关机重置 EC 后复测 |
| 4 | ~~px→rem、1920×1080 验收项、`boxSizing`~~ **Round 83 已完成**（代码+测试+文档；仅剩 §B.5 的真机目视，已并入第 1 项） | — |
| 5 | 插件自身版本过期检测（`docs/NEXT_FEATURES.md` P2#8 残留） | agent（本项目无版本端点） |
| 6 | ~~Deck 上是 Round 80 前后的旧构建~~ **已部署**（2026-11-27 20:30 UTC，见 §九） | — |
| 7 | ~~Round 83 全部改动仍未 commit~~ **已提交** `d7cb6a8`（37 文件 / 2819 增 / 188 删） | — |
| 8 | ~~`check_mod_updates` 需要 Nexus API key~~ **用户决定不做（m05103），Round 88 把整套 key 功能删了**。真机实测是决定依据：免费 key 读得到元数据，但 `download_link` 一律 403「premium only」，API 没有关键词搜索端点，网站 HTML 对非浏览器客户端一律 403 —— key 换不到任何一次真实下载。三个不需要 key 的网站打开器保留 | — |
| 9 | ~~Round 84 全部改动未 commit、未部署~~ **已提交 `9bebbbf`、已部署**（2026-11-27 22:47 UTC，见 §十一） | — |
| 10 | ~~`.7z` + `member_root` 无任何测试~~ **已在真机验证**（§十一：`r84_twomod.7z` 报 count=2，选根后 inspect 成功） | — |
| 11 | **归档选择器没在屏幕上见过**——RPC 与写入路径都在真机验过了，但 `showListModal` 的像素没人看过 | 并入第 1 项 |
| 12 | ~~Round 84 报告 item 10 声称删了死代码，实际没删~~ **Round 85 已真删**（五个函数 + `ModRow.tsx` + 104 个 i18n 键），报告已加更正说明 | — |
| 13 | ~~Round 85 全部改动未 commit、未部署~~ **已提交 `f7dbd2b`、已部署两个 bundle**（§十二）。面板像素仍未目视 → 并入第 1 项 | — |
| 14 | ~~Round 86 全部改动未 commit、未部署~~ **已提交 `ed9f1d7`、已部署 54 文件**（§十三）。真机 12 项 RPC + 7 项真实写入全 PASS | — |
| 15 | ~~Round 87 全部改动未 commit~~ **已提交**（`deckymod/root_merge.py` + `tests/test_reinstall_ownership.py` + 文档） | — |
| 16 | ~~Round 88 全部改动未 commit、未部署~~ **已提交 `1412d68`、已部署 52 文件**（§十五）：52 文件 sha256 全对、两个已删模块在设备上确认 GONE、插件 17:28:18 干净加载、真机 16 项冒烟全 PASS | — |
| 17 | **删 key 之后的面板没人看过**——`docs/ACCEPTANCE.md` §B.7 的 X1–X5 全 `DEVICE`。「下载 MOD」区从约 86% 降到约 45% 是算出来的，不是量出来的。**2026-11-29 试过自己截图，失败**：设备 CDP `8081` 通，但 `QuickAccess_uid2` 这个 target 在真人按 `...` 之前永远是空页（详见 `docs/ACCEPTANCE.md` §B.7 末尾的四条失败路径） | 用户按 `...` 打开 QAM，然后 agent 可接管截图 |
| 18 | **`status()` 的层级容易读错**：`strategy` 与 `mods` 都在 `data["state"]` 下，不在 `data["game"]`。我第一版探针读 `game["strategy"]` 得到 `?`，看起来像字段丢了，其实是读错层 | 已记入教训，无需行动 |
| 19 | **两个引擎的 `state.mods` 行不是同一个结构**：`file_drop` 用 `dir`/`uniqueId`/`name`/`version`/`author`/`dependencies`（从 manifest 解析）；`root_merge` 用 `packageId`/`files`/`present`/`txn`/`installed_at`。面板两条路都读 `dir` 所以都能显示，但**在 Stardew 上验收过的面板不等于在 Cyberpunk 上验收过**——§B.1 的 op #4/#5 在 root_merge 上仍需真人看一遍 | 并入第 1 项 |
| 20 | **`docs/ACCEPTANCE.md` §B.1 顶部那段「op #5 在 file_drop 下不存在」是 Round 39 的残留，已过期**：`enable_disable` 在 `registry/games/stardew.json` 里一直是 `true`，前端 `canToggle` 会渲染开关，Round 89 已在真机上验过禁用/启用都工作。已改成「偏差与其撤销」并写明证据 | 已修正 |
| 21 | **root_merge 游戏的 mod 详情没有一个动作按钮**（Round 89 续修）——三条写入判据都以「引擎是不是 file_drop」为前提，于是 Cyberpunk 与所有用户自建游戏在详情里既没有卸载也没有「打开 mod 页面」，尽管后端闸门一直通。已改为读 `capabilities`，与后端同源；`readOnly` 与只读三块（横幅/接管按钮/为什么只读）也一并去掉了引擎名前提。**代码侧与真机价值层都已验**（1055 用例、tsc、bundle 里旧判据 0 次；`r89b_caps2.py` 与 `r89c_usergame.py` 在设备上算出 Cyberpunk 与用户自建游戏的 `canRemove=True`、`canToggle` 与描述符一致）。**但像素仍未被看过**：`docs/ACCEPTANCE.md` §B.9 的 V1–V5 仍全 `DEVICE` | 用户按 `...` 打开 QAM 后 agent 接管截图；或用户自己看一眼 |
| 22 | **对源码文本做子串断言的测试，锁住的是"当时写成什么样"，包括错误**——`tests/test_manage_existing.py` 曾用 `assertIn("const canRemove = fd && !readOnly;")` 把 Round 39 的 bug 当契约钉住，六轮没被发现。已换成新表达式 + `assertNotIn` 旧表达式。同一个坑的镜像形态：我写的新测试因为注释里**逐字引用**了旧表达式而变红 | 已修正；以后加源码断言优先断言"应当存在的东西"，对"不该存在的东西"要记得注释也会被匹配 |
| 23 | **面板标题写着别的游戏名**（Round 89d 修）——标题是 `fd ? TITLE_FILEDROP : TITLE_XML`，而 `file_drop` 只有星露谷，所以 Cyberpunk 2077 和每一个用户自建游戏的区块标题都读作 "RimWorld (MVP, selection A)"；同一套形状的还有两条副标题与导入成功提示，对 root_merge 说「use Enable (A)」——那个游戏没有这个按钮。已改为读 `status.game.name` 与 `capabilities.enable_disable`，七键退役八键进。**代码侧已验（1056 用例、退役键产物里各 0 次），像素未验**：`docs/ACCEPTANCE.md` §B.10 的 Z1–Z5 全 `DEVICE` | 用户按 `...` 打开 QAM 后 agent 接管截图；或用户自己看一眼 |
| 24 | ~~**root_merge 的 rollback 全部不可用**（Round 90 修）——`capabilities.rollback` 对每个 root_merge 游戏都是 `true`，历史面板每行都写「A = restore」，但继承来的 `_rollback_inner` 三个分支读的全是这个引擎从不写的字段：撤销卸载时取 `uninst["quarantine"]` → `KeyError`，撤销安装时要求 `MOD_INSTALLED.replaced_old` → "nothing to roll back"~~ **已修**：卸载改成「park 到 quarantine 而不是删除」、`_rollback_inner` 按本引擎的记录形状重写（`_undo_uninstall` / `_undo_install`）、handover 事务委托基类。 | — |
| 25 | ~~**quarantine 把 root_merge 的 `backup/` 当孤儿，Reclaim 会删掉用户唯一一份原始文件**（Round 90 修，探针复现过：`b"ORIGINAL-PRECIOUS-BYTES"` 在 Reclaim 之后为 False）~~ **已修**：`quarantine.py` 新增第四种状态 `held`，由引擎通过 `HELD_QUARANTINE_NAMES` 声明；`reclaim()` 仍只认 `ORPHAN`（安全论据不动），所以 held 既不会被呈现也不会被删。 | — |
| 26 | ~~**Round 90 全部改动未 commit、未部署**~~ **已完成**：提交 `960c1a5` + `57a9970`，四个 `.py` 已传到设备（sha256 全对），真机 21 项 20 PASS。 | — |
| 27 | **held 状态的前端语义没在屏幕上验证过**——前端只筛 `state === "orphan"`，所以 held 会自动沉默，这是设计意图，但"沉默"是否正确只有真人看一眼才知道（`docs/ACCEPTANCE.md` §B.11 Z1–Z5） | 并入第 1 项 |
| 28 | ~~**Round 91 只改 `deckymod/root_merge.py` 一个生产文件，未 commit、未部署**~~ **已完成**：提交 `3a9c2b4`，只传了 `py_modules/deckymod/root_merge.py`（sha256 `3752baae…e3b74d79`，设备与本地一致），重载干净，真机 7 项全 PASS（`status()` 报回的 `version` 经装-卸-回滚仍是 `9.9.9`） | — |
| 29 | **三个引擎现在各自重写 `_rollback_inner`，重复没有消除**。Round 91 只是把「重写时必须写全字段」变成可检查的（`tests/test_journal_contract.py`），没有去合并它们——合并要动的是「能回滚什么、什么算冲突」，那是另一轮的事 | 待评估 |
| 30 | **§B.12 的 V5/V6 只有值层证据，像素没有**——回滚后版本号在 `status()` 里确实是 `9.9.9`，但面板上那一行是否显示成 `9.9.9` 只有真人看一眼才知道 | 并入第 1 项 |
| 31 | ~~**Round 92 改前端**~~ **已完成**：提交 `28fcf24`，两个 bundle 已传（`dist/index.js` 252707 B，设备与本地 sha256 一致），重载无 traceback，新 bundle 上探针 8/8 PASS，设备已清理。记录见 §二十一末尾 | — |
| 32 | **「文件已丢失」这个标记没在屏幕上见过**——值层已证（`r92_deck_probe.py` 8/8：外部删文件后 `present=False`），代码层已证（10 例 + 4 变异），但那一行小字是否真的出现在 Cyberpunk 的 mod 列表里、中文界面是否显示「文件已丢失」、以及**28 个健康 Stardew mod 一个都不误报**，三件事都只有真人看一眼才知道（`docs/ACCEPTANCE.md` §B.13 W1–W4） | 用户按 `...` 打开 QAM 后 agent 接管截图 |
| 33 | ~~**只审了 `status()` 一个 RPC 的形状**~~ **Round 94 已覆盖引擎侧的 18 个**：`tests/test_rpc_payload_surface.py` 现在把 30 个公开 RPC 里凡委托给引擎的那些，逐个比对「引擎写出的字段」与「`src/api.ts` 为该 RPC 声明的类型」，双向。仍剩 **12 个 RPC 的载荷没有检查**——它们的信封在 `main.py` 自己拼或用 `envelope.ok` 别名（`archive_mods`/`download_url`/`fetch_dependencies`/`gh_download`/`gh_releases`/`gh_search`/`open_mod_page`/`open_search_page`/`open_browse_page`/`reclaim_quarantine`/`refresh`），其中 `reclaim_quarantine` 的 `accepted`/`refused`/`removed`/`bytes` 来自 `deckymod/quarantine.py`，被 `FROM_MAIN_OR_MODULES` 显式豁免而非检查 | 待评估 |
| 34 | ~~**Round 93 改了前端，未 commit、未部署**~~ **已完成**：提交 `58c7936` 已推 `origin/main`；两个 bundle 已传（`dist/index.js` 252978 B、map 293434 B，设备与本地 sha256 一致 `19c51091…be0e6e` / `8532dc78…d000b0`），备份在 `~/DeckyModManager-Archive/backups/dist-before-r93`；重载 `active`、`plugin loaded`、无新 traceback；真机探针 10/10 PASS（`loader_log` 键集 `['available','content_packs','loaded','patched','skipped','truncated','unknown']`，`unknown=0` 且是 int，`counts`/`path` 两个幽灵字段确已消失）。记录见 §二十二末尾 | — |
| 35 | **`ll.unknown` 那半行字没在屏幕上见过**——值层已证（真机信封里确有 `unknown: 0`），代码层已证（9 例 + 6 变异），但它是否真的在健康包上不出现、出问题时是否显示成「1 not loaded」、中文是否显示「1 个未被加载」，都只有真人看一眼才知道（`docs/ACCEPTANCE.md` §B.14 X1–X4） | 并入第 1 项 |
| 36 | ~~**Round 94 只改类型声明，未 commit**~~ **已完成**：提交见 §二十三；产物与 Round 93 逐字节相同（`19c51091…be0e6e`），**设备无需重新部署**。用例数 1102 → 1115 | — |
| 37 | **Round 94 补的 17 个字段里，绝大多数只是「被声明了」**——`InspectData.files/replaces/ignored`、`ConfirmData.files/total_bytes/replaces/ignored/dependents`、`OpResultData.uniqueId/dir_name/parked/fomod_warnings/restored_from/removed_new/restored_uid/expected_uid/note` 当中，面板真正读的只有 `install_loader` 的 `dd.files`。其余是「后端发了、类型现在能命名、但还没有 UI 问」——把它们补进类型是对的（否则下一个读它的人会撞墙），但**不等于这些信息到得了用户眼前** | 待评估 |
| 38 | ~~**Round 95 改了两句文案，未 commit、未部署**~~ **已完成**：提交 `5d14e78` 已推；两个 bundle 已传（`dist/index.js` 252974 B / `b2fb6b9e…eb9232a2`、map 295249 B / `067d350a…24818b7d`，设备与本地 sha256 一致），备份 `~/DeckyModManager-Archive/backups/dist-before-r95`；重载 active + `plugin loaded` 零 traceback；设备上 `Inbox: {path}` 与 `导入目录：{path}` 各 **0** 次、`"STATUS_FAILED", "Failed"` **0** 次；`list_inbox` 实测返回 **2 个 root**（inbox + downloads，均 exists）与 13 个归档，即 `{roots}` 有两条真实行可渲染。记录见 §二十四末尾 | — |
| 40 | ~~**Round 96 改了三个 wrapper 的声明，未 commit、未部署**~~ **已完成**：提交 `ac13fac` 与 `4b174bb` 已推；两个 bundle 已传（`dist/index.js` 252954 B / `ee0f9b1b…47a0e9f4`、map 299277 B / `a1b5cfb8…90caca0b`，设备与本地 sha256 一致），备份 `~/DeckyModManager-Archive/backups/dist-before-r96`；重载 active + `plugin loaded`，新日志零 traceback；真机探针 9/9 PASS。记录见 §二十五末尾 | — |
| 41 | ~~**`gh_download`/`download_url` 零调用点，待决定**~~ **Round 98 已量清**：够不着的是**四个**（`gh_search`/`gh_releases`/`gh_download`/`download_url`），不是两个。`git log -S` 定位到 `c124bda`（2026-11-21）把整个 `GH_SECTION` 删了，所以不是「忘了接 UI」而是「UI 被有意拆掉、后端 921 行留下、文档没跟着改」。`tests/test_rpc_reachability.py` 现在把 `UNREACHABLE` 四个钉住（增或减都是需要更新的有意编辑），`docs/DOWNLOAD_SOURCES.md` 顶部已加状态更正。**剩下的仍然是一个产品决定：这 921 行该接回 UI 还是删掉** | 待产品决定 |
| 42 | **「面板读了一个没人发的字段」这个方向没有便宜的检查**（Round 97）。代码库级的词表判据是恒真的（155 个可选字段全部命中，见 §八），而信封级的检查已经由 Rounds 92/93/94/96 逐个人工做完。剩下的只能靠「新增一个 `d.xxx` 读取时同时问一句它来自哪个信封」这种纪律，**没有自动化手段**。`.decky-probe/r97_read_audit.py` 现在只断言一件弱一点的事：没有"只存在于 TypeScript 里、后端从不出现"的字段（0 个），并在输出里明写它不做信封粒度 | 已记账，无自动化 |
| 43 | **三个能力被判定为「描述性」，但那是我的判断不是代码事实**（Round 99）：`gamepad_only`/`history_refresh`/`atomic_state_write` 写在 `tests/test_capability_enforcement.py` 的 `DESCRIPTIVE_ONLY` 里并附理由。若将来有人让其中之一真正影响某个操作，豁免名单会继续静静豁免它——`test_the_exempt_list_is_honest` 只能证明「仍未被执行」，证明不了「不该被执行」。 | 工程判断 |
| 44 | **`network_download` 的五个入口是逐个手写的**（Round 99）：加第六个下载入口而忘了调 `_network_download_gate()` 不会被发现。`_enforced_capability_names()` 看到的是「这个名字在某处被读」，不是「每个网络入口都读了它」。 | 工程判断 |
| 39 | **`INBOX_SUB` 与 `STATUS_FAILED` 两处修复都没在屏幕上见过**——值层已证（产物里 `Inbox: {path}` 出现 0 次、`Looking in:\n{roots}` 出现 2 次），代码层已证（9 例 + 5 变异），但导入弹窗是否真的逐行列出了两个根、中文是否显示「正在查找：」、失败行是否还会印出 `{msg}`，都只有真人看一眼才知道（`docs/ACCEPTANCE.md` §B.16 Z1–Z4） | 并入第 1 项 |
| 45 | ~~**Round 100 改了前端（`ERR_TITLE` → `ERROR_TITLE`），未 commit、未部署**~~ **已完成**：提交 `f6f57cf` 与 `b22673e` 已推；两个 bundle 已传（`dist/index.js` 252970 B / `ca500cb0…6cbbb738`、map 299281 B / `30b32589…6b93670b`，设备与本地 sha256 一致），备份 `~/DeckyModManager-Archive/backups/dist-before-r100`；重载 active + `plugin loaded`，新日志零 traceback；真机探针 `status ok=True game=Stardew Valley`、`error_codes n=52`。记录见 §二十八末尾 | — |
| 46 | ~~**错误码的「可达性」没有被检查**~~ **已完成（Round 103）**：新建 `tests/test_error_reachability.py`（18 例）把「可达」拆成五条路（direct / table / default / data / frontend），结果是 52 个码里 50 个可达、2 个不可达，且**不可达集合与 `planned` 分类精确相等**——于是规则写成 `unreachable ⟺ planned`（比「零不可达」更严：也禁止 planned 码偷偷变可达）。顺带抓到两个反方向的真缺陷：`registry/loaders/smapi.json` 的 `on_detect` 承诺了一个不在码表里的 `E_EXTERNAL_MANAGER_READONLY`（`ModError` 会把它改写成 `E_UNKNOWN`），`src/uninstallFlow.tsx:61` 自造了 `E_NO_CONFIRM`（无表、无文案，用户会看到裸串）。两者都已修。记录见 §三十一 | — |
| 47 | **Round 101 只检查了一种「数据里的键」**（`known_limitation_keys`）。`data.confirm_key` 挑的 9 个 `CONFIRM_*` 与 `reasonText()` 拼的 `ERRR_*` 仍只靠 Round 95 的负判据活着——它们没有平行列所以没有下标对齐问题，但也**没有「键名 vs 文案」这一层检查**。本轮加的那条 `TestEachKeyNameDescribesItsOwnSentence` 只覆盖 `LIMIT_*`/`CP_LIMIT_*`/`USER_LIMIT_*` 三个族 | 待办 |
| 48 | **对齐检查用的是词重叠启发式，会误报同义词**（Round 101）。键叫 `LIMIT_SIZE` 而散文写 「bytes are capped」这类组合会被判成错位。目前 13 个键没有这种情况。遇到时正确做法是**把键名改成能自述的**，而不是给检查加白名单——白名单会让这条检查退化成牌子 | 工程判断 |
| 49 | **`CONFIRM_HANDOVER` 的 `confirm_vars.what` 是死载荷**（Round 102 判定，`deckymod/engine.py:809` 与 `deckymod/smapi.py:1794` 各算一个，两个模板都不渲染，自 Round 55 起如此）。不修的理由是 `handover.describe()` 输出英文散文（`"2 symbolic link(s): Automate"`），塞进中文弹窗会破坏本地化，而 `plan.moved` 已带结构化名字。**这是产品决定，不是遗留缺陷**——若将来要在弹窗里列出具体条目，应该用 `plan.moved` 加一个新占位符，而不是启用 `what` | 记录在案 |
| 50 | **`ConfirmPlan` 补的 14 个字段一个都没有 UI 读取**（Round 102）。`plan.packageId` 是唯一被读的（`src/index.tsx:132`），`plan.moved` 也不被读（`:1834` 读的是信封顶层的 `d.moved`）。声明它们只让「后端发了」与「读者能看见」第一次同时成立，不等于把信息送到用户眼前 | 待办（需要设计，不是补类型） |
| 51 | **`plan?: Record<string, unknown>` 仍有两处**（Round 102 未动）：下载流 `DownloadFlowData.plan` 与 `DepResultData` 相关位置用 `unknown`，`unknown` 永远检查不到。要收它得先给这两种 plan 各写一个 interface | 待办 |
| 52 | **`roundsStarted` 已 9/256，像素签核一项都没关**。Round 84–102 共 19 轮，每一轮都能拿出代码层证据（测试 + 变异 + 真机 RPC），但 `docs/ACCEPTANCE.md` 里的 `DEVICE` 项只增不减，因为打开 QAM 需要真人按 `...`（CDP 四条路已证走不通，见 §B.7 末尾）。**这条不是待办，是当前工作的天花板** | 用户 |
| 53 | **`registry/loaders/smapi.json` 的 `external_manager` 整块没有任何读者**。引擎的标记来自**游戏描述符**的 `loader_detection.external_manager_markers`（`deckymod/smapi.py:155` `_external_markers()`），而 loader 目录里这一份（`markers` + 原 `on_detect`）只是 Round 53 留下的副本。Round 103 把 `on_detect` 的值改成了实际会被抛的 `E_EXTERNAL_MANAGER` 并加了 `on_detect_note` 说明，但**没有把它接上**。要不要让 loader 目录真的拥有标记名（那会变成第二个真相源）还是删掉这一块，是产品决定 | 产品决定 |
| 54 | **五条路里的 `table` 仍是启发式**：任何「值看起来像 `E_*`」的 dict 都会被算成一条路，哪怕那个 dict 没人读。它这次没出事只是因为唯一一个这样的地方（loader 的 `on_detect`）恰好被 `data` 路自己抓了出来——**是运气不是设计**。要根治得让 `table` 也知道「这个 dict 的键被谁读」，而那是 `data` 路已经做过的事，可以合并 | 代码 |

---

## 八、几条重要的历史教训

- **「出现过」不是「能到达」，而一个码写在注释里也算出现过**。Round 100 的错误码契约测试
  自己承认判据弱，Round 103 把它换成了五条路。换的过程里发现：`data` 这条路第一版是
  「JSON 里任何 `E_*` 形状的字符串」，于是把 `on_detect: E_EXTERNAL_MANAGER_READONLY` 数成了可达，
  而**那个键没有任何读者**。判据的强弱和它检查的东西一样重要——一个能通过注释的检查，
  通过之后什么都没证明。
- **前端不许发明错误码**。`src/uninstallFlow.tsx` 曾用 `E_NO_CONFIRM` 表示「后端答 ok 但没给
  confirm 载荷」。那个码不在表里、没有 `ERR_` 文案，`errorText()` 于是回落，用户看到裸串
  `E_NO_CONFIRM`。词表是后端的财产；走出词表的字符串在屏幕上是一个没翻译的标记，不是一条消息。
- **一个映射表没被行为测试过，就等于一行注释**。`deckymod/fsops.py` 的 `ERRNO_MAP` 是 6 个码的
  唯一生产者、被 9 处调用、13 条映射——而 `grep` 在 `tests/` 里零命中。一条指错的映射会静默变成
  `E_UNKNOWN`（`ModError` 会改写未声明的码），和自造码一样不报错。这轮补上了实测。
- **扫描器自己的正则也会被自己的重建步骤破坏**。`_strip_python_comments` 用 token 重建源码，
  `err("E_X")` 变成 `err ( "E_X" )`，于是 `err\(` 一个都匹配不上——direct 路找到 **0** 个码。
  抓住它的是一条「每条路都必须产出非空」的守卫，而那条守卫是照着这个失败模式写的。
  **守卫要冲着「我的工具怎么坏」写，不是冲着「被测代码怎么坏」写。**

- ~~`deckymod/root_merge.py` **不重写** `_rollback_inner`（只有 `deckymod/smapi.py` 定义），所以 handover 回滚语义必须与基类兼容：事件名 `MODS_HANDOVER`、字段 `quarantine`/`from_path`/`moved`。~~ **Round 90 起这条已不成立**：root_merge 现在有自己的 `_rollback_inner`，因为继承来的那个读的全是它不写的字段（见第 24 项）。handover 仍然是唯一一条**故意**委托给基类的分支（`MODS_HANDOVER` 的记录由 `_handover_inner` 写，三个引擎都实现），`tests/test_journal_contract.py` 把这条委托钉住了。
- **类型没声明就等于不可读**。`root_merge` 从 Round 87 起就在 `status()` 的每行里算 `present`（文件还在不在盘上），算得完全正确，但 `ModListEntry` 没这个字段，于是面板里**没有任何代码能问这个问题**——文件夹被 Steam「验证完整性」删掉的 mod 依然显示为已安装健康。后端"做对了"和用户"能看见"是两件事，中间隔着一个类型声明。`tests/test_rpc_row_contract.py` 现在把这条变成可检查的：引擎写出的每个字段，`ModListEntry` 必须能命名。
- **`t()` 的第二参数会在源码里冒充第一参数的契约**。`INBOX_SUB` 的字典写
  `{path}`、调用点传 `{roots}`，而 `grep` 命中的是第二参数（英文 fallback）里的
  `{roots}`——看着完全正常。但查找链是 `zh-CN → en → fallback → key`，**只要字典
  里有这个键，fallback 一个字都不会被用**。所以「源码里读到的文案」和「屏幕上出现
  的文案」可以是两个不同的字符串，而 TypeScript 连接不了「字典里的花括号」与
  「两个参数之后的那个对象」。`tests/test_i18n_placeholders.py` 现在把这条变成
  可检查的：每个调用点必须绑定它的文本要求的每个变量。
- **那条检查自己的第一版也被同一件事骗过**。守卫在原始参数字符串里搜
  `\bpath\s*:`，而 fallback 文本里就写着 `{roots}`，于是「把调用改回
  `{ path: ... }`」这个变异存活了。加了 `_strip_literals()`（清空字符串字面量内容、
  保留引号）才抓住。**变异检查第二次抓到的不是产品缺陷，而是检查本身**
  （第一次是 Round 93 的 `backend_writes` 漏下标赋值）。
- **审计脚本的作用域要先证明自己**。Round 92 的 AST 扫描第一版把模块里所有含 `dir`/`packageId` 的 dict 都算成 mod 行，报出 42 个"写出"字段（混进了 `inspect` 的 `ModMeta`），全是假阳性；必须用「函数名 + 只有那一行 dict 才有的键」双限定后才得到真实的 9 与 15。**范围错了的审计比没有审计更糟，因为它会给出一个可信的错数字。**
- **「引擎写出去了」和「类型声明了」是两个方向，要分别查**。Round 92 查到 `present` 写得出读不到（类型没声明）；Round 93 反向又查到 `LoaderLogData` 声明了 `counts`/`path` 两个**从没有任何分支发送**的字段，同时 `summarize()` 一直在发 `unknown`（「装了但游戏没报加载」的 mod 数）而类型没有它。同一次审计里两个方向都出问题，说明**只审一个方向会在下次换个方向再犯**。
- **审计脚本的启发式会自己制造假发现**。Round 93 第一版把「`state` 键所在的 dict 里最大的那个兄弟 dict」当成 `state`，于是在 xml_list 引擎上抓到的是 `paths`，报出 6 个「未声明字段」，全部是假的。正确做法是**按字面键名取值**（`zip(d.keys, d.values)` 里 `k.value == "state"` 的那个 `v`），而不是按大小猜。同一次里 `backend_writes` 只认字典字面量 `{"catalog": ...}`，漏了 `data["catalog"] = ...` 的下标赋值，把活字段报成「面板读了但没人写」。**每一条假发现都要先怀疑探测器。**
- **同一份数据可以有多个「声明它的类型」，比对的单位是接口而不是 RPC**。Round 94 的反向检查第一版按「每个 RPC vs 它自己的声明类型」比，`OpResultData` 被 `rollback` 单独拎出来比，于是 `packageId`/`phase`/`enabled` 等 21 个字段全报「声明了没人发」——它们由 `install`/`set_enabled` 发，`rollback` 只是共用同一个接口。改按接口聚合（每个 interface 取所有声明它的 RPC 的 payload 并集）后只剩 7 个真正的孤儿，逐个 grep 都找到了真生产者。**共享类型上的字段，由「任何一个用它的人」负责发；孤儿判定必须按这个粒度。**
- **`main.py` 拼装的信封是这个扫描器看不见的地方，要明说而不是假装没看见**。`data["catalog"] = Registry().catalog()`（`main.py:135`）、`quarantine.reclaim()` 的 `accepted`/`refused`/`removed`/`bytes`、`handover.py` 的 `explain`/`blocking`/`movable` 都不经过引擎的 `ok({...})`。把它们放进 `FROM_MAIN_OR_MODULES` 是诚实的做法，但**必须配一条「名单里每一项仍被某处声明」的断言**（`test_the_allow_list_names_real_fields`），否则这张名单会在几次重构后变成一段没人敢删的注释。
- **补类型声明不等于把信息送到用户眼前**。Round 94 补了 17 个字段，其中面板真正读的只有 `install_loader` 的 `dd.files`。把 `restored_from`/`removed_new`/`dependents`/`fomod_warnings` 之类补进类型是对的（不补的话下一个读它的人会撞上 `tsc` 报错，或者更糟——读一个 `as any` 绕过去），但要清楚这 17 个里有 16 个**还没有任何 UI 问过**。第 37 项记的就是这件事。
- 排查 Deck/手机连通性**不能信 Windows 开发机**：本机有链路但无出网（`curl` 全 000、`ping` 100% loss、沙箱拦 `Test-Connection`）。所有结论必须来自 Deck 侧 SSH。
- Deck 曾被全端口扫描后 reboot，已归因为**用户在 Konsole 手敲 `reboot`**（`reboot requested from client PID 1818626 ('reboot')`，conntrack 峰值仅 232/262144），不是扫描所致。
- 压缩服务在本会话长期不可用（反复 `t0:error` 超时），不要在同参上反复重试。**根因（2026-11-27 查清）**：`C:\Users\cheng\.config\billion-context\billion-context.json` 里 `compress.externalSummary` 指向的 `magpie` provider `baseUrl` 是 `http://127.0.0.1:3425/v1`，而该端口无进程监听（`curl` 返回 `000`；8787 网关同样无监听）。配置改成 `enabled:false` 后**必须重启宿主**才生效——进程只在启动时解析一次配置，会话持旧快照。重启后压缩恢复正常。
- **写测试要防"恒真断言"**：Round 83 首版 `test_the_arithmetic_holds_for_every_value_in_the_table` 拿表里的数字乘回 16 再和它自己比，从不读 `rem()` 实现——把 `rem` 改成 `(v*2)+"rem"` 它照样绿。任何"用输入验证输入"的测试都是零信息。同理，`assertIn("boxSizing", line)` 挡不住 `boxSizing: "content-box"`，子串匹配挡不住 `FONT.body` 被 `FONT.bodyLg` 满足。**验证方式是变异测试**：在副本里改坏代码，确认对应用例真的会红。
- **Windows 上编辑文件会把行尾改成 CRLF**，而 HEAD 是 LF，导致 `git diff` 变成上万行噪音、真实改动无法 review。改完先查 `git diff --stat`，若行数远超预期就用 `.decky-probe/r83_eol.py` 那样的脚本还原 LF。建议后续加 `.gitattributes`（`* text=auto eol=lf`）。
- 复制整个工作区做变异/试验时会撞上 `.tmp/mt_mode700`（`mode=0o700` 目录，`WinError 5` 拒绝访问）。只复制 `src/`、`tests/`、`.decky-probe/` 三目录，不要 `copytree` 整个仓库。
- **「tsc exit 0」不等于「前端干净」**。Round 84 就是这样漏掉五个死函数的：`tsconfig.json` 有 `strict: true` 但没有 `noUnusedLocals`/`noUnusedParameters`，而 `strict` 管的是类型不是可达性——没人调用的函数照样通过类型检查。打开这两个开关立刻报出 10 条诊断。教训有两条：① 报告里的"已完成"要回代码里数一遍再写（我当时是照着计划写的，没数）；② 任何"绿灯"都要问它到底检查了什么。
- **前置条件静默失败的「PASS」比 FAIL 更危险**。Round 89 的 V4 探针从 `configure_game` 的响应里取 `game_id`（它根本不返回这个字段），拿到空串，`switch_game("")` 被拒——**而后面两条断言仍然绿**，因为它们读的是仍然生效的 Stardew 状态。结论看起来是「用户自建游戏也有卸载按钮」，实际什么都没测到。修法：每条断言都要挂上「我真的在测那个东西」的前置条件（`active_now == appid`）。同一个探针还报了两次假 FAIL：把 `enable_disable=False` 当作缺陷（它就是 `false`，`canToggle=False` 才对），以及因为「候选目录都不存在」就放弃配置（`_clean_root()` 只校验路径形态，目录由安装时创建）。
- **探针/脚手架的断言错了要分清是"产品错"还是"断言错"**。Round 86–89 一共四次：拿 root_merge 的 `present`/`files` 断言 file_drop 的行、`status` 的 `strategy` 读 `data["game"]`（实际在 `data["state"]`）、`archive_mods` 在 root_merge 上期望 `E_PATH_ESCAPE`（能力检查在路径校验之前，按设计不可达）、以及上面 V4 的两条。每次先问「我是按哪个引擎/哪一层的契约写的断言」。
- **`hasattr(engine, "_set_enabled_inner")` 不是「这是不是 file_drop 引擎」的答案**。三个引擎（`Engine` / `FileDropEngine` / `RootMergeEngine`）**全都**实现这个方法，所以这个探针在三个类上都返回 True。Round 84 用它区分引擎能力，结果是 `RootMergeEngine._install_inner` 收到 5 个位置参数、抛 `TypeError`、被 `except Exception` 吞成 `E_UNKNOWN`——**每个 root_merge 游戏（含用户自建游戏）的安装都废了六个星期**，而 1073 个测试里没有一个调过 `RootMergeEngine.install()`。正确做法是显式能力标志（`SUPPORTS_FOMOD` / `SUPPORTS_MEMBER_ROOT` / `SUPPORTS_ARCHIVE_MODS`），并且**为「转发者与接收者的参数表必须一致」写一条测试**——缺陷 B 的本质就是基类转发 4 个、子类只收 3 个。
- **「没报错」和「做对了」是两件事**。缺陷 B 的 `except Exception as e: return err("E_UNKNOWN", ...)` 把 `TypeError` 变成了一句「An unexpected error occurred. See the log for details.」，用户和测试都只能看见这个笼统句。**宽泛的 except 会把编程错误伪装成运行时错误**，这是它能活六周的直接原因。
- **变异 harness 的基线必须自己先全绿**，否则每个「caught」都是假的。第一版副本漏了 `src/` 和 `docs/`，基线自带 55 个失败（前端/文档文本测试），全部「caught」都要作废。还有一个更隐蔽的：副本放在 `%TEMP%` 下时 `test_handover_multiroot` 的 4 个用例必失败——handover 的 quarantine 子目录名是**写根绝对路径的 slug**，副本根路径每深一层都会在目标路径里重复一次，跨过 `MAX_PATH` 后 `os.replace` 报 `WinError 3`。真仓根下实测目标 149 字符，`C:\ai\SD\.r86mut\baseline` 下 279 字符。**结论：变异副本要放在短路径下（`C:\ai\SD\b`、`C:\ai\SD\m01`），并把这件事写进 harness 注释。**
- **变异测试自己也会写错，而写错的变异看起来像「测试太弱」**。Round 87 想验证「剪枝必须尊重非空文件夹」，第一个变异写成 `os.rmdir(current) if not os.listdir(current) else os.rmdir(current)` —— 两个分支都调 `os.rmdir`，而 `os.rmdir` 对非空目录本来就会失败，所以变异体的行为与原代码**完全一致**（等价变异 / equivalent mutant），`caught=0`。差一点据此判定「`test_a_folder_holding_something_else_is_kept` 没用」。换成 `shutil.rmtree(current)` 后立刻 caught=2。**判据：变异之后必须先问「这行代码的行为真的变了吗」，而不是「测试怎么没红」。**
- **`status()` 的返回是双层的**：mod 表在 `data["state"]["mods"]`，不在 `data["mods"]`。Round 87 的第一版真机探针读错了层级、拿到空列表，差点报成「插件把装好的 mod 弄丢了」。**写探针时先打印一格结构（`sorted(data.keys())`），不要凭印象取字段。**
- **"复用相邻代码路径"是 root_merge 这一类缺陷的共同成因**（Round 90）。`RootMergeEngine` 继承了 `FileDropEngine` 的 `_rollback_inner` 与 quarantine 审计，但这两处都假设 journal 写着特定形状的记录——`MOD_UNINSTALLED` 带 `quarantine`/`from_path`、`MOD_INSTALLED` 带 `replaced_old`、quarantine 里的每个文件夹名都是 txn id。root_merge 一条都不满足：它逐文件 `os.remove`（没有 quarantine 目录可回滚）、`MOD_INSTALLED` 不带 `replaced_old`、而它的备份目录叫 `backup`（固定名字）。结果是①回滚必失败②那个备份目录被判成"孤儿"，面板的 Reclaim 会把它删掉——**用户的原始文件只剩这一份**。Round 86 加 `SUPPORTS_*` 标志时只审了 `install`/`inspect`/`archive_mods`，没把 `rollback` 与 quarantine 一起审。**教训：继承一个方法，就要继承它的全部数据前提；每加一个子类都要把"基类读了哪些 journal 字段"过一遍。**
- **"审计无法表达某个东西"时，它会被默认归进最坏的那一桶**。`quarantine.survey()` 只有三种答案（restorable / orphan / unknown），而 `backup/` 属于第四种——"我知道它是什么，它永远不该被删"。它没有对应的词，于是落进 `orphan`，而 `orphan` 正是 `reclaim()` 被授权删除的东西。**当我们发现数据结构缺一档时，补那一档比把它塞进最接近的现有档更安全**——尤其当现有档带着破坏性动作。
- **变异测试里"等价变异"和"测试太弱"看起来一模一样**（Round 87 一次、Round 90 一次）。Round 90 的 `held judged after the journal` 变异首轮存活，原因是探针里 `backup` 从不出现在 journal 中，两种顺序结果相同——它是**真正的等价变异**。正确的处理不是删掉变异，而是补一条能表达该规则的测试（`test_held_wins_even_if_a_journal_somehow_names_it` 人为让 journal 认领这个名字），之后同一变异立刻 caught。**判据：先问"这行代码的行为真的变了吗"，再问"测试为什么没红"。**
- **本机没有 `python` 命令**，必须用 `C:/Users/cheng/.dsh/dsh-runtimes/dsh-next-primary-runtime/dependencies/python/python.exe`。单模块测试要 `-m unittest discover -s tests -t tests -p "test_x.py"`，从 `tests/` 目录裸跑会 `ModuleNotFoundError: No module named 'deckymod'`。要在副本里跑整套，必须用 `.decky-probe/run_tests.py`（它把 `tempfile.mkdtemp` 换成无 mode 的 `os.mkdir`，否则每个 fixture 都 `PermissionError [WinError 5]`）。
- **「删掉文件」和「删掉文件夹」是两件事**。`_uninstall_inner` 从 Round 81 起就只 `os.remove(dest)`，所以每次卸载都在游戏目录里留一个空壳；`mods/` 下堆了 `R86Write/`、`R87First/`、`R87Second/`。这类残留不会让任何测试变红，只会让用户的 Mods 目录越来越脏——**只有真机 `ls` 看得见**。
- **数 i18n 孤儿键不能只数 `t("...")` 字面量**。`ERR_<code>`、`CAT_<category>`、`ERRR_<reason>` 三族是运行时拼出来的（`src/i18n.ts:62/68/88`），它们的键永远不会以字面量出现。按字面量数会得出 208 个"未使用"，其中 76 个是活的。正确判据是"这个名字除了字典以外，在前后端和 registry 里是否出现过"，剩下 104 个才是真孤儿。

- **「不做某个功能」有两种含义，代价差一个量级，必须问清**。用户说「不需要第 8 项了」，字面上可以是不填 key（0 行），也可以是把整套 key 功能删掉（约 1090 行 + 14 个 i18n 键 + 8 个 RPC 契约变更）。我给了三选一（不填 / 只摘界面 / 整套删）并推荐最轻的那个，用户选了最彻底的——所以**先量代价再问，别按自己的偏好替人省事**。
- **用户说「小字不要了」，量完之后结论可能是「删错东西了」**。真机截图实测：caption 字形带 12–13px、body 17–18px，11px 在 1280×800 上可读；垂直预算算下来「下载 MOD」区 600px 里 432px 是按钮、168px 是小字——小字从来不是空间问题，那个区的 key 输入框（4 个可聚焦行）才是。**用户描述的是一阶症状，测量才给得出一阶原因。** 于是照原计划删小字会省 24% 且仍挤，删 key 框省 48%。
- **「三文件共享的词表」要有一条双向断言**。`main.py` 发 `data={"reason": "<word>"}`，`reasonText()` 把它拼成 `ERRR_<WORD>`，两个字典里得有这个键。三处没有任何测试对齐，于是 Round 88 删 RPC 之后 `ERRR_NO_KEY` / `ERRR_KEY_REJECTED` 变成了「没有任何代码能发出的句子」——死翻译，看着还活着。`tests/test_wired_contract.py::TestEveryReasonWordHasASentence` 现在双向查（发出的都有句、有句的都被发），并且**先断言 regex 有命中**，否则正则坏了会静默通过。
- **删代码也要用行号切片，但必须先把所有断言做完**。Round 88 删 `main.py` 两段时连续三次 `AssertionError`：前一块 `del` 之后行号立刻偏移，而断言是拿偏移后的数组去比对原始行号。可行写法：断言全做完再删，且**从后往前删**。
- **docstring 里含 `"""` 时不能用字符串字面量做 replace**。用 `find` 定位起止索引、从原片段 `rindex('\"\"\"')` 取回结尾引号才写对。
- **一个声明和一个执行是两件事，而 JSON 里的 `true` 不会自己生效**。Round 90 的
  `capabilities.rollback` 声明为真、六周不能用；Round 99 的
  `capabilities.detection_only` 声明为真、**没有任何代码读它**（真正拒写的是另一个键
  `force_read_only`，而报错文案里写的却是 `detection_only`——那句话本身就在掩盖两把锁
  是两把）。`tests/test_capability_enforcement.py` 现在三向比对：声明、`_gate` 调用点、
  面板读取。**报错文案里点到某个名字，不等于代码读了那个名字。**
- **豁免名单需要配一条「这条豁免仍然成立」的断言，否则它就是杂物间**。
  `DESCRIPTIVE_ONLY` 的三条被断言「仍被声明、仍为真、仍未被执行」；`GATED_ELSEWHERE`
  的注释被断言「以 `<file>.py:<fn>()` 开头、文件存在、函数存在、**那个文件真的出现这个
  能力名**」。第一条是变异测出来的：原版那句 `why` 散文**从来没被任何测试读过**，于是
  「说 `main.py` 执行了它」也能过。**无人解析的散文不是文档，是装饰。**
- **测试污染的形状是「单独跑绿、进套件红」，而根因几乎总是环境变量**。Round 99 的
  helper 无条件 `os.environ.pop("DECKYMOD_GAME_ID")`，删掉了 `test_mvp.py` 在 **import
  时**钉的 `rimworld` → 全量跑 9 个失败。改成 `saved = dict(os.environ)` + `finally`
  全量恢复后又冒出 3 个 error：恢复得太早，`SecondTree` 的 registry 只有 `secondgame`，
  `single_enabled_game()` 报 `no enabled game descriptor`。**正确形状是「快照 → 按被测
  模块的需要改 → 结束后整体还原」，不是「改一个键、还那一个键」。**
- **部署脚本的比对路径必须与设备一致**。`os.path.join` 在 Windows 上给反斜杠，写进哈希清单后与设备 `sha256sum` 的正斜杠输出对不上，脚本报 `NO_REMOTE 49` 而部署其实完全成功——**误报比漏报更费时间**，你会去查部署，而问题在比对。
- **`tar` 解包永不删除文件**。删掉模块的那一轮，设备上会留着旧文件，它**仍然可以 import**。部署脚本必须显式 `rm -f` 并在事后断言不存在。这是「删功能」类改动最安静的失败模式。
- **reload 是异步的**。读一次日志正好会读到 `plugin unloaded`，把健康的加载判成失败。要轮询等 `plugin loaded` 出现在尾部。
- **部署前的「形状验证」值得单独写一个脚本**。Round 84 的错误（后端打到 `deckymod/` 而非 `py_modules/deckymod/`）**哈希比对永远抓不到**，因为哈希不问文件落在哪。把 tgz 解到模拟目录、只从该树 `import` 一次，才能证明可加载。这个验证脚本本身也要变异验一遍，否则它可能只是个恒真的计数器。
- **`| head -20` 之后的 `$?` 是 head 的退出码**。Round 88 第一次跑 `tsc --noEmit | head -20` 得到 `TSC_EXIT=0`，其实编译是失败的。单独跑命令再取 `$?`。
- **断言要检查「这件事存在」，而不是「这个域名字符串不出现」**。Round 88 的 `TestNexusModuleIsUrlOnly` 第一版禁掉整个 `nexusmods.com`，结果把必须保留的 `https://www.nexusmods.com/...` 模板也禁了。正确边界是：**API 子域名不许回来**（它才需要 key），网站域名必须在。同理 import 集合要排除 `__future__`（它是编译指令不是运行时 import）。
- **CDP 能连上 target ≠ 这个 target 里有东西**。`QuickAccess_uid2` 一直都在 `8081/json` 里，但它停在 `https://steamloopback.host/routes/login`、`body.innerText` 是空串，直到真人按 `...` 才被 Steam 挂载。**列表里有它不是证据，读到内容才是。** 同理不要用 `Page.navigate` 去「修复」它：那会让它落到 `http://error/`，之后只能 `systemctl --user restart steam-launcher.service` 才能重建。
- **`/dev/uinput` 打不进 Game Mode**。`steam` 进程持有 2 个 `hidraw` fd，物理控制器走 hidraw，虚拟手柄不在那条路径上；`xdotool` 也无效（gamescope 读 evdev 不读 X11）。**结论：想打开 QAM 只能真人按键。** 这个结论花掉 8 个键码的扫描才拿到，先写在这里，别再重复。
- **「用引擎名当游戏名」错了两层，动作层和文字层要分别修**。Round 89 修的是动作层（按钮按 `fd` 判断，导致 root_merge 游戏一个按钮都没有）；Round 89d 才发现文字层同样错——标题 `fd ? TITLE_FILEDROP : TITLE_XML` 让 Cyberpunk 和每个用户自建游戏的区块标题都读作 "RimWorld (MVP, selection A)"，两条副标题还教用户去按一个那个游戏没有的 Enable 按钮。**同一条错误假设会重复出现在不同类型的位置**，改完一处要顺着同一个谓词把「所有用它决定的东西」列一遍：动作、文字、可见性、排序。
- **「按集合比」和「按事件比」是两种不同的测试，弱的那种看起来一样绿**（Round 91）。守卫「引擎写什么 / undo 读什么」的第一版比较的是**这个类写过的所有字段**与**这个类读过的所有字段**。把一个字段从它该在的事件上删掉做变异——**活下来了**，因为同一个类在另一个事件上也写了个同名字段。并集分不清「哪个字段在哪个事件上」，而「字段在错的事件上」正是这批缺陷的定义。改成按事件比之后同一个变异立刻被抓。**判断测试是不是太弱，不要看变异活没活，要看它改坏的性质有没有测试在表达。**
- **重新定义「专门为这种缺陷写一条测试」的时机**：同一形状的缺陷出现第三次时就该写断言，而不是第六次。Round 86 到 90 的六个缺陷里有五个是「一边写、另一边按不同形状读」，前五次都是逐个修；第六次之后才写出 `tests/test_journal_contract.py`，而它第一次运行就抓到了第七个（`_undo_uninstall` 读一个从未写入的 `version`，导致回滚后的 mod 版本号变成 `"unknown"`——**之前 21 个行为测试全部通过**，因为它们只检查文件在不在、包在不在列表里）。

- **改 i18n 字典要么用规范形态断言，要么别用 JSON 重写**。Round 85 用 `sort_keys` 把 928 行全量重排，Round 89d 用 `json.dumps(..., ensure_ascii=False, indent=2)` 逐字节还原。可行做法：写前先断言「当前文件正好等于规范 dump」，不等就拒绝运行；写后做三项校验（删掉的键名不得再出现在 `src/` 里、新增的键必须被 `src/` 引用、en/zh 键集相等），任一项不过就 `SystemExit` 且已经写下的内容要能回滚。这样删错一个在用的键会当场炸，而不是等用户在界面上看见空白。

- **`as Promise<Envelope<...>>` 是编译器唯一能反对的地方，而 cast 的全部作用就是让它别反对**（Round 96）。`gh_download`/`download_url`/`fetch_dependencies` 三个 wrapper 都声明 `ConfirmData | OpResultData`，实际返回的 `phase` 是 `inspect`/`installed`，字段是 `downloaded`/`deps`/`warnings` 那一批。类型层没有一句真话，`tsc` 也永远不会响——因为 cast 把检查关掉了。**结论：凡是 `as` 包住的地方，都要有一条运行时或源码层的独立检查**，否则那里就是类型系统的一个盲区，而不是一个受保护的地方。
- **零调用点的代码没有运行时路径，所以它的类型错误可以永远不被发现**（Round 96）。`gh_download` 与 `download_url` 在 `src/` 里一个调用点都没有。就算有人把类型写错到荒谬，也不会有人报错——**不崩，只是错**。这和 Round 84 的死函数是同一类：可执行文件里没有它，测试里也没有它，于是它只在"看起来还在维护"这个意义上存在。
- **同一个词在两个接口里是两种东西时，分开比改名更安全**（Round 96）。`deps.run` 的 `installed` 是**数量**，`OpResultData.installed` 是**包 id 字符串**。合并成一个字段会让其中一个变成谎话；但不改名就意味着下一个读代码的人仍然会看错。本轮选了"分成两个接口 + 写一条只针对这件事的断言"，把诚实做到类型层，代价是名字仍然容易误读——**这是一次明知的取舍，不是遗漏**。
- **扫描器有能力做某件事，不等于有测试要求它做**（Round 96）。`_payload_keys` 支持第三种写法（`data["catalog"] = ...` 的下标追加，Round 93 的血泪），但本轮 7 个变异里「停掉下标追加」**存活**——因为没有任何用例问过它。同理「从 `MAIN_ASSEMBLED` 表里删一行」也存活：表少一行，所有断言只会变宽松。**给扫描器自己的每项能力各写一条用例，用合成输入，而不是指望被测代码恰好用到它。**
- **两处声明同一个事实时，必须断言它们一致**（Round 96）。`invoke<T>("x")` 与 `callableHandles.x` 是同一个 RPC 的返回类型，写成两份。本轮两个变异分别只改 `invoke` 那一半，都存活了——因为读取方偏好 `callableHandles`，两边可以永远不一致。补 `test_each_rpc_declares_the_same_type_in_both_places`（两边都读、解包 `Envelope<>`/`Promise<>` 后比对集合）之后立刻 caught。**同一条事实写在两个地方，就要有一条测试把两个地方缝上。**
- **一个审计报「0 个问题」时，先证明它能报出问题**（Round 97）。想查「面板读了后端从不发的字段」，最自然的写法是从 `main.py` + `deckymod/*.py` 收集**全部**字符串键、关键字参数与下标键，再看面板读的字段在不在里面。结果 `SUSPECTS 0`。这不是干净，这是**词表没有信封的概念**：`dir=` 是每条 journal 记录都有的关键字参数，`name=`、`txn=`、`packageId=` 同理，于是 `quarantine.py` 发的任何一个名字都能为 `status()` 信封上的一次读取背书。实测：`src/types.ts` 声明了 155 个可选字段，**155 个全部在某个后端文件里出现过**，所以这个判据永远为真。正确做法是把单位降到**信封**——Rounds 92/93/94/96 正是逐个信封做的（`status()` 五层、`ModListEntry`、18 个委托 RPC、11 个 `main.py` 自拼的）。**判据：凡是「查完是 0」的审计，都要先注入一个已知的坏样本，看它会不会红。**
- **「未验证」和「不存在」是两种状态，而文档最容易写成前者**（Round 98）。`docs/DOWNLOAD_SOURCES.md` 从 Round 19 起一直写着「the frontend is unverified until it is built and loaded」「NOT proven: The QAM panel showing the new `GH_SECTION`」——读起来像是「已经建好、只是没人看过屏幕」。实际上 `GH_SECTION` 在 `c124bda`（2026-11-21）就被整个删掉了，面板上从来没有这个区块。**「没验过」暗示工作还差最后一步；「不存在」说明要重做一遍。** 两者的代价差一个量级，而它们在一句话里可以长得一模一样。判据：凡是文档写「未验证 / 未签核 / 待目视」的地方，先用 `git log -S<那个符号>` 确认它**还在代码里**。
- **一个错一倍的计数，看起来和正确的计数一模一样**（Round 98）。可达性审计第一版用两个重叠的正则收集 wrapper，同一个 `export const foo = ... invoke<...>("rpc")` 被两处都匹配，于是每个调用点报 `n=2` 而实际只有 1 处。它**没有影响「0 还是非 0」的判断**，所以整个审计照样给出了正确的四个不可达项——错的地方恰好是没人看的那一列。修法是 `sorted(set(...))`，但更重要的是补一条 `test_no_rpc_is_wrapped_twice`：**当一个数只被用来做布尔判断时，它的量级错得再多也测不出来**，除非专门为「量级」写一条断言。

---

- **「声明了」和「被执行了」是两件事，第三次出现同一个形状**（Round 99）。`registry/games/factorio.json` 写着 `capabilities.detection_only: true`，`grep` 三个地方都找不到读取它的代码——真正拒写的是同一层另一个键 `force_read_only`，而**它的错误文案里写着 `detection_only`**，于是两把锁看起来像一把。Round 90 的 `capabilities.rollback` 也是这个形状（声明为真、六周不能用）。教训：能力表里的每一行都要能被指到一行代码；一个键的名字出现在另一键的报错文案里，是最容易骗过 grep 的伪装。
- **豁免名单如果不配断言，几次重构后就变成杂物间**（Round 99）。`DESCRIPTIVE_ONLY` / `GATED_ELSEWHERE` 两张名单本身不证明任何事——`test_the_exempt_list_is_honest` 必须逐条验证「它仍被声明、仍为真、仍没被执行」，否则有人把某个能力真的接上之后，名单会继续静静豁免它。
- **测试污染的症状是「单独跑绿灯、全量跑红灯」，而根因几乎总是环境变量**（Round 99）。helper 无条件 `os.environ.pop("DECKYMOD_GAME_ID")` 删掉了 `test_mvp.py` 在 **import 时**钉的 `rimworld`；修成快照+整体恢复后又冒 3 个 error，因为恢复得太早而 `SecondTree` 的 registry 只有 `secondgame`。正确形状：快照 → 按被测模块需要改 → **结束后**整体恢复。
- **一个审计报「0 个问题」时，先证明它能报出问题**（Round 97）。第一版「面板读了后端从不发的字段」审计把 `main.py` + `deckymod/*.py` 里**全部**字符串键与关键字参数收成一个词表，于是 155 个可选字段**全部**命中、`SUSPECTS 0`——判据恒真，不是干净。`dir=`/`name=`/`txn=` 是每条 journal 记录都有的 kwarg，它们已经"出现过"了。正确单位是信封，不是代码库。
- **「未验证」和「不存在」是两种状态**（Round 98）。`docs/DOWNLOAD_SOURCES.md` 一直写「the frontend is unverified until it is built and loaded」，而 `git log -S` 定位到 `c124bda` 早已把整个 `GH_SECTION` 删掉——真实状态不是"没验过"而是"前端被拆了、后端 921 行还在"。**文档写「没验」，代码里是「没有」，两者都会让人以为只差一次测试。**
- **一个错一倍的计数看起来和正确的计数一模一样**（Round 98）。RPC 可达性审计第一版用两个重叠正则收集 wrapper，每个都收两次，`n=2` 实际只有 1 处调用点；因为判据是「0 还是非 0」，它活过了第一次运行。
- **执行代码不必叫那个名字**（Round 99）。审计只找 `self._gate("<cap>")`，把 `network_download` 报成没人执行——它由 `main.py:_network_download_gate()` 执行，5 个网络 RPC 逐个调它。同一轮里 Round 100 又犯一次：扫 `_network_download_gate` 时只认 `ast.Attribute`（方法调用），而它是 `ast.Name`（普通函数调用），报出「5 个网络 RPC 一个都没被门控」——**假阳性比假阴性更容易让人去改一个没坏的东西**。
- **无人解析的散文不是文档，是装饰**（Round 99）。`GATED_ELSEWHERE` 的 `why` 字段首轮变异 SURVIVED：只要「`main.py`」这个名字在别处出现过就算过关。修法不是删变异，是让那句话变成承重的——必须以 `<file>.py:<symbol>()` 开头、文件存在、函数存在、**那个文件里真的出现这个能力名**。
- **前缀就是契约**（Round 100）。`ERR_TITLE` 是 Round 95 加的通用标题，却占着 `ERR_` 前缀——而 `ERR_<CODE>` 是「某个错误码的句子」。一旦有人按前缀枚举错误码（`tests/test_error_surface_contract.py` 正是这么做的），它就会被当成一个不存在的码。改名 `ERROR_TITLE` 后前缀只剩一种含义。**命名里复用一个前缀，等于承诺同一种语义。**
- **两列平行字段有第三个方向：每列自己**（Round 101）。`known_limitations`（散文）与 `known_limitation_keys`（键）是同一件事的两列，我写了对齐检查，5 个变异里 4 个当场被抓——第 5 个「把 `LIMIT_GH_COVERAGE` 的英文值从 GITHUB COVERAGE 改成 DIRECT URL」**存活**，因为没人比过「键名 vs 它自己的字典值」。三列（散文、键名、值）任意两列对齐都不蕴含第三列。**凡是"N 个地方写同一件事"，断言数是 N-1 条，不是 1 条。**
- **豁免就是欠账，而欠账没有到期提醒**（Round 101）。Round 95 的孤儿键检查把「来自数据的键」整批豁免了，因为字面量扫描确实看不见它们。豁免当轮是对的，但**它把一个可检查的集合变成了不可检查的集合，且没有任何东西记录这笔账**。代价：往 `registry/games/rimworld.json` 里塞一个两个字典都没有的键，1160 条用例全绿；描述符里三行键序轮转发布到用户机器上，没人发现。**判据：每次写下「这个跳过，因为它来自数据」，就欠了一条针对那个数据源的检查——要么当场写，要么记进开放事项并注明欠的是什么。**
- **同一个缺陷可以同时是"没检查"和"检查了但方向错了"**（Round 101）。我一开始记录成「字典值与键名也整组错位」，实测发现字典是对的、只有描述符的顺序错。**这个错误记录本身有代价**：它会让下一个人去改字典（把 `LIMIT_GH_COVERAGE` 的值改成「没有一键安装」），从而把正确的数据改坏。修一个错位之前，先确认**哪一列是真的**——用 `grep` 或者直接打印值，不要凭「名字对不上」推断。
- **模板与变量是两个文件里的两份声明，中间只有一个不报错的替换函数**（Round 102）。`t(confirm_key, confirm_text, confirm_vars)` 这一行把三处信息接在一起：字典里的模板决定要哪些变量、后端决定给哪些变量、`format()` 在缺变量时**渲染成空串**。三者从来没有被任何东西比对过。缺一个变量的样子不是报错，是 `'Install Some Mod (some.mod) to ? State file: '`——**名字没了、框住它的标点还在，看起来像错字，不像 bug**。判据：任何 `replace`/插值/模板函数，如果缺失键有"静默"行为（空串、`undefined`、原样保留），它就必须有一条把「模板要的」与「调用方给的」对上的检查。
- **嵌套对象是最容易逃掉审计的那一层**（Round 102）。Rounds 92/93/94/96/101 查的全是顶层形状（mod 行、status 五层、引擎信封、`main.py` 自拼信封、描述符平行列表），没有一轮查过 confirm 信封里的 `plan`。原因是审计脚本按「`ok({...})` 里有什么键」写——**嵌套 dict 的键不在那一层，而且 `Record<string, unknown>` 这种声明连名字都没有**。一次 AST 扫描就查出 14 个早就在发、类型一个都没命名的字段。
- **扫描器对"代码长什么样"的假设，比它想找的缺陷更容易出错**（第 5 次，Round 102）。这一轮审计脚本翻车四次：opener 只认一种写法、按变量名池化造出假字段、opener 与实现不符、漏掉下标追加。前四次都是「它自信地给出了一个错答案」。**每次写审计器都要先问：它凭什么认为这段代码是它以为的形状？** 而验证方式只有一个——**喂一个已知的坏案例，看它报不报**（`test_the_heuristic_can_still_fail` 就是这件事）。
- **正则里的 `\s*` 和 `[^\n]*` 在跨行贪婪匹配时会组合爆炸**（Round 102）。`"confirm_key"\s*:\s*([^\n]+?),\s*\n(?:[^\n]*\n)*?\s*"confirm_vars"` 在两分钟跑不完一个 100 KB 文件——两者各自都能吞掉同一批空行。**是 `job_kill` 掉的那个进程提示了我，而不是任何静态分析。** 跨行结构一律用逐行扫描 + 括号配对，不用正则。

## 九、Round 81/82/83 部署记录（2026-11-27 20:28–20:31 UTC）

提交 `d7cb6a8` 之后按 Round 78 的既有流程部署到 `deck@192.168.66.191`。

**打包**：`.decky-probe/r83_deploy.tgz`（53 条目，272167 B，sha256 `2089b112…4fcd51`）——`deckymod/*.py` 38 个 + `main.py` + `dist/index.js` + `registry/**/*.json` 14 个。同时生成 `.decky-probe/r83_local_hashes.txt`（53 行 sha256 基线）。

**备份**：`cp -a ~/homebrew/plugins/decky-mod-manager ~/DeckyModManager-Archive/backups/plugin-before-round83`（2.1M，`BACKUP_OK`）。

**解包**：`sudo tar -xzf /tmp/r83_deploy.tgz -C ~/homebrew/plugins/decky-mod-manager --no-same-owner`（插件顶层目录 root 属主，ZIP 安装所致；`--no-same-owner` 沿用 R78 做法）。注意 tar 的退出码是 1，但文件全部落位——`--no-same-owner` 对目录本身仍有告警，属预期。

**逐文件校验**：部署后对 `main.py`、`dist/index.js`、`py_modules/deckymod/*.py`（38）、`py_modules/registry/**/*.json`（14）共 **58 个文件**做 sha256 全量比对，结果 `NO_LOCAL=0 DIFF=0`。关键单点：

```text
0001bf08…2fe2a7  main.py
983601bd…8f0ced  dist/index.js            (257740 B)
243b24fa…075b3b  py_modules/deckymod/update_check.py   ← 新增文件，之前不存在
50d692c2…344d9   py_modules/deckymod/smapi.py          (含 _handover_roots ×2)
f01e4e99…0bda0   py_modules/deckymod/root_merge.py     (含 _handover_roots ×1)
```

**surface 标志**（本地基线对照）：`_handover_roots` smapi=2 / root_merge=1、`check_mod_updates` main.py=3、`MODAL_BODY_STYLE`=5、`0.6875rem`=1、`border-box`=3、`UPDATE_CHECK_LABEL`=5、`DIST_SIZE=257740`。全部一致。

**重载**：`sudo systemctl restart plugin_loader.service` → `active`；子进程 `Decky MOD Manager (/home/deck/homebrew/plugins/decky-mod-manager/main.py)`（PID 1652863）；日志 `2026-11-27T12:29:55Z [info] Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))` + `plugin loaded`，无 traceback。

**真机 RPC 冒烟**（`.decky-probe/r83_smoke.py`，经真实 Decky WS `127.0.0.1:1337` 的 `loader/call_plugin_method`，只读）：

| RPC | 结果 |
| --- | --- |
| `error_codes` | `ok:true`，52 码（与本地 `ERRORS` 一致） |
| `status` | `ok:true`，32024 B，Stardew Valley 413150 / SMAPI `file_drop` / 已识别 Automate、AutomaticGates 等 |
| `recovery` | `ok:true`，`pending:[] stuck:[]` |
| `check_mod_updates` | **`E_CAPABILITY_DISABLED`**，`detail` = `no usable stored key: …/data/nexus_api_key`，`data.configured=false` |

最后一项**不是部署缺陷**：RPC 存在、dispatch 正常、信封结构完整，返回的是设计好的前置条件应答（无 key 时不该去问 Nexus）。它证明 Round 82 的新 RPC 已上线；未证明的是「有 key 时」和「免费账号 403」两条分支，二者都需要用户提供 Nexus API key。

**后端自检**（Deck 侧 system python3）：`from deckymod import update_check` 成功，导出 `MAX_CHECKS`/`STATE_CURRENT`/`STATE_OUTDATED`/`STATE_UNKNOWN`/`STATE_ERROR`/`check`/`compare`；`from deckymod.errors import ERRORS` → 52。

**本轮未证明**：任何布局与交互的视觉效果。所有结论仍来自文件哈希与 RPC 返回值，`docs/ACCEPTANCE.md` §B.5 的 R1–R4 依旧 `DEVICE`/`OPEN`。

**补遗**：`dist/index.js.map` 首次打包时漏了（Deck 上仍是 11-21 的旧 map，291006 B，与 257740 B 的 bundle 行号错位）。已单独推送并校验：297991 B，sha256 `753edc76…74db97f`，与本地一致。补完后插件未重启——map 只被 devtools 读取，不参与运行。

**另**：`rollup -c` 重跑后 bundle 字节一致（257740 B / `983601bd…`），所以早前文档里的 257411 B 是一次过期测量，已在 `docs/PANEL_LAYOUT.md` 与本文修正为 257740 B。

## 十、Round 84（已完成；标题里的"未提交未部署"是当时的记录，后已提交 `9bebbbf` 并部署，见 §十一）

起因：用户 m01522「检查功能性是否需要补充」。不是加功能，是找「用户会撞到但没有
可用路径」的地方。审计方式是把 37 个 RPC 逐个对到面板上的控件，再派两个只读
subagent 交叉验证；它们报的 3 条结论被我回代码否掉了（cyberpunk loader 段、
`operable` 语义、Downloads READ ONLY 与 `delete_source_zip` 的矛盾），都不成立。

十项全部修完，明细见 `docs/NEXT_FEATURES.md` §「Round 84 — the ten gaps a
functional audit found」。最重的两项：

1. **Nexus API key 在面板里根本没有入口。** `src/api.ts` 有四个 key 函数，
   `src/` 下除 api.ts 自身零引用。后果是 `check_mod_updates` 唯一能成功的路径
   是那个文件存在，而用户无法通过面板创建它——按按钮永远得到
   `E_CAPABILITY_DISABLED`。新建 `src/components/ApiKeyBox.tsx` 接上。
2. **`E_MULTI_MOD_ARCHIVE` 是死胡同。** 它报了 mod 名字，然后停住；唯一出路是
   手工拆包，而 Game Mode 没有文件管理器。现在 `install` 仍拒绝，面板接住这个码
   调新 RPC `archive_mods` 列出所有根，用户选一个，`inspect`/`install` 带
   `member_root` 只装那一个。四层转发任何一层漏掉，功能就静默退回拒绝——
   `tests/test_multi_mod.py` 专门钉 RPC 层，因为引擎层测试在 RPC 丢参数时仍全绿。

**没有新增错误码。** 三处测试硬断言 `len(ERRORS) == 52`（`test_auto_import.py:183`、
`test_download_wiring.py:387`、`test_pending_gate.py:134`），六处文档也锁着这个数，
`deckymod/auto_import.py:28-31` 更写明了理由。改用 `data.reason` 十词表 +
`reasonText()` 走 `ERRR_*` i18n；未知词返回空串，旧后端自动回落到通用文案。

### 本轮修掉的两个套件缺陷（值得单独记）

全量套件开始间歇性失败，每次失败的模块都不同（`test_fomod`、`test_rollback_undo`、
`test_multi_mod`、`test_parser_pluggability`），而每个模块单跑全绿。

排查手段：`.decky-probe/trace_rm.py` monkey-patch `shutil.rmtree` / `os.rmdir`，
命中共享根时打印调用栈。**这是唯一有效的手段**——普通报错只说"文件不存在"，不说
是谁删的。两处根因：

- `tests/test_deps.py` 的 cleanup 写的是 `rmtree(os.path.dirname(self.inbox))`，
  而 `self.inbox` 就在 `.decky-test-tmp/` 下一层，于是 `dirname` 正好是**全套件共享
  的根**。一个测试跑完删掉了所有人的 fixture 树。
- `tests/test_parser_pluggability.py` 用固定名 `.decky-test-tmp/jsonc-scan` 且开头
  `rmtree`，第二次跑套件时复用同名目录、删掉上一次的树，结果取决于目录是否已存在。

两者都已修，并新建 `tests/test_suite_hygiene.py` 用 AST 钉住（正则不行：真实的
`join` 嵌在 `dirname(abspath(__file__))` 里，正则版对缺陷本身是通过的）。变异验证：
把两处缺陷还原，卫生测试各红一次。

### 本轮没证明的

- **`.7z` + `member_root`**：无测试，只读了代码。
- **归档选择器、ApiKeyBox 的视觉效果**：零像素验证，`docs/ACCEPTANCE.md` 的
  `DEVICE`/`OPEN` 一项未减。
- **真机**：本轮没连 Deck，全部结论来自本地测试与 RPC 契约。

## 十一、Round 84 部署与真机验证（2026-11-27 22:44–22:49 UTC）

**提交**：`9bebbbf Round 84: the ten gaps a functional audit found`，31 文件 / 1117 增 / 131 删。

**打包踩了一个坑，值得记**：第一次打的 tgz 把后端放进了 `deckymod/`（仓库根布局），
而插件运行时读的是 `py_modules/deckymod/`。解包后 `grep archive_mods main.py` = 6
（main.py 对了），但 `archive_mods` RPC 返回
`E_CAPABILITY_DISABLED "[archive_mods] this engine has no archive inspection path"`——
因为加载的是 `py_modules/` 下的旧引擎。**校验哈希时必须用远端路径**：把本地
`deckymod/*.py` 的哈希写成 `py_modules/deckymod/*.py` 再比对，否则比的是两个不存在的路径。
第二版 tgz（`ec2ba260…`，60 条目）才正确；同时删掉了第一版误建在插件根的 `deckymod/`
和 `registry/`（备份里没有这两个目录，可确认是误建）。

**备份**：`~/DeckyModManager-Archive/backups/plugin-before-round84`（1.6M）。

**校验**：54 个文件 sha256 全量比对 `NO_LOCAL=0 DIFF=0`。关键值：

```text
f1ef9b59…511c752  main.py
4bf99e7d…7e206d0  dist/index.js                      (285056 B)
254384f0…8a42895  dist/index.js.map
2d5cef53…875d27   py_modules/deckymod/smapi.py
900257ee…a28108   py_modules/deckymod/file_drop.py
```

Deck 上另有 5 个顶层 `py_modules/registry/*.json`（bepinex5/melonloader/smapi/ue4ss/xnvse），
Round 84 的备份里同样存在——是更早布局遗留，不是本轮产物。

**surface**（本地基线对照，全部一致）：`archive_mods` main.py=6、`member_root` main.py=9、
`list_mod_roots` file_drop=2、`only_root` manifest=8、`ERRR_` bundle=46、
`BTN_KEY_SAVE` bundle=5、`ARCHIVE_TITLE_N` bundle=5、`DIST_SIZE=285056`。

**重载**：`sudo systemctl restart plugin_loader.service` → `active`；
日志 `2026-11-27T14:47:44Z [info] Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))` + `plugin loaded`，无 traceback。

**真机 RPC 冒烟**（`.decky-probe/r84_smoke.py`，经真实 Decky WS）：

| RPC | 结果 |
| --- | --- |
| `error_codes` | `ok:true`，52 码——**本轮没有新增错误码**，契约未破 |
| `status` | `ok:true`，32024 B |
| `recovery` | `ok:true`，`pending:[] stuck:[]` |
| `check_mod_updates` | `E_CAPABILITY_DISABLED`，**`data.reason="no_key"`**（这是 Round 84 的新词汇表生效的证据），`detail` 与 `hint` 同前 |
| `archive_mods`（真实单 mod 包） | `ok:true`，`count:1`，`roots:[{root:"BetterRanching",name:"Better Ranching",version:"2.0.5",files:8}]` |
| `archive_mods`（`/etc/hostname`） | `E_PATH_ESCAPE`，`detail` 明确列出两个允许根 |

**多 mod 通路（真机，这一项本机测不了）**：12 个 inbox 归档全部 `count:1`，没有一个真实
多 mod 包，所以在 Deck 上用它的 `/usr/bin/7z` 现做了 `r84_twomod.zip` 与 `r84_twomod.7z`
（各含 `Pack/ModA`、`Pack/ModB`）：

| 调用 | 结果 |
| --- | --- |
| `archive_mods` zip | `count:2`，`roots:["Pack/ModA","Pack/ModB"]` |
| `archive_mods` 7z | `count:2`，同上——**.7z 分支与 ZIP 分支行为一致** |
| `inspect(zip)` 不带根 | `E_MULTI_MOD_ARCHIVE this archive holds 2 mods (Pack/ModA, Pack/ModB)` |
| `inspect(zip, "Pack/ModA")` | `ok`，`uniqueId=probe.mod.a`，`members=['A.dll','config.json','manifest.json']`，`install_relpath=Mods/probe.mod.a` |
| `inspect(7z)` 不带根 | 同样 `E_MULTI_MOD_ARCHIVE` |
| `inspect(7z, "Pack/ModA")` | `ok`，`uniqueId=probe.7z.a`，`members=['A.dll','manifest.json']` |

**写入路径（真机）**：`install(zip, true, null, "Pack/ModA")` → `ok`，
`dir=.../Mods/probe.mod.a`，`dir_name=probe.mod.a`，`enabled:true`，`txn=20261127T144859-c28cf9b1`。
随后读该目录实际内容：`['A.dll','config.json','manifest.json']`，
**`HAS_B_DLL False`、`MODS_DIR_HAS_MODB False`**——选中的根确实只装了那一个 mod。
`uninstall("probe.mod.a", true)` → `ok`，目录消失，`Mods/` 恢复 28 项、0 个 probe 残留。

**为什么第一次写入验证不算数**：第一次在 `uninstall` **之后**才 `ls` 目录，看到的「不存在」
证明不了写入时没写 ModB。第二次改成装完立刻 `os.walk` 读内容、再卸载，才真正闭合。
记这条是因为「验证顺序错了会得到正确答案」这类事最容易骗过自己。

**本轮仍未证明**：`ApiKeyBox`、归档选择器、四个确认框的**视觉效果**——零像素验证，
`docs/ACCEPTANCE.md` §B.6 的 K1–K5 全部 `DEVICE`/`OPEN`。RPC 契约与写入路径已验，
「按下去好不好看、D-pad 能不能走到」仍未验。

---

## 十二、Round 85（2026-11-28 01:0x–01:3x UTC+8；标题里的"未提交未部署"是当时记录，后已提交 `f7dbd2b` 并部署两个 bundle）

起因：Round 84 的报告里 item 10 写着「删 `openGameLibrary`/`openGameCatalog`/`openModsByGame`/死 import」，
实际一个都没删。用户 m03194 已授权「其余你可以开始改动」，本轮把这件事做完。

### 做了什么

| 项 | 内容 |
| --- | --- |
| tsconfig | 加 `noUnusedLocals: true` + `noUnusedParameters: true`（这两个开关是暴露问题的工具） |
| 删五个死函数 | `openModsByGame`(56) / `showModDetail`(28) / `doUninstall`(8) / `openGameLibrary`(115) / `openGameCatalog`(36)，`src/index.tsx` 2701→2438 行 |
| 删悬空注释 | 四段指向已删函数的段落标题（`§5.1 #4 details`、`§Goal item 2 game library`、`P0 (round 2) read-only game catalog`、Round 37 分组说明）；`§5.1 #6 uninstall` 保留，因为 `doUninstallDir` 还在 |
| 删组件 | `src/components/ModRow.tsx`（106 行，只被一行 import 引用，从未渲染） |
| 删 state | `nexusDomain`/`setNexusDomain`——唯一写入点在 `openGameLibrary` 内；`activeNexusDomain` 改为纯 catalog 派生 |
| 删 i18n | 104 个孤儿键，en/zh 各 575→471，键集保持一致 |
| 修报告 | `docs/ROUND84_REPORT.md` item 10 改为如实描述 + 加「更正」段 |
| 加测试 | `tests/test_suite_hygiene.py::TestTheCompilerStillLooksForDeadCode` 三个用例钉住 tsconfig |

### 级联（tsc 逐轮抓出，全部已修）

删 `confirmLoaderInstall` 的 `d` 参数后 → `openLoaderZipPicker(d)` 的 `d` 也失去用途 →
`GameSetupData` import 变成未用；同时 `ModalAction` 只被两个已删函数用。三个 import/参数
在删完死函数后才暴露，说明**这些删除必须分批跑 tsc**，不能一次删完再看。

### 为什么 `nexusDomain` 是删而不是搬

后端 `main.py:1244 open_mod_page()` 第 1267 行 `domain = self._nexus_browse_domain()`——
每个 Nexus URL 都由后端的活动描述符生成。前端另存一份 domain 只可能与插件实际打开的站点
不一致。所以删掉它，而不是把它挪到别的函数里保留一份副本。

### 验证

```
1073 用例全绿（skipped=18）
tsc --noEmit → exit 0（带两个新开关）
rollup -c    → exit 0，dist/index.js 263710 B（比 Round 84 小 21346 B）
validate_i18n.py → EN/ZH 各 471 键、parity 一致、USED_BUT_MISSING 空、DATA_KEYS 11 全在
validate_p0.py   → ALL_STATIC_CHECKS True
validate_api_arity.py → BAD 0
```

产物核查：`openGameLibrary`/`openGameCatalog`/`openModsByGame`/`showModDetail`/`ModRow`/
`CATALOG_TITLE`/`MODDETAIL_PID`/`LIB_NEXUS_BY_ID` 在 bundle 里均为 0 次；
`ERRR_` 46、`archive_mods` 3、`border-box` 3、`0.6875rem` 1（该留的都还在）。

`doUninstall`→2 与 `MODS_BY_GAME`→5 两个非零计数已核实：前者是 `doUninstallDir`（活的），
后者是 `MODS_BY_GAME_TRUNCATED`（`src/index.tsx:1526` 仍在用的键）。

### 没做到的

- **真机完全没碰**：本轮 `ssh` 超时、`ping` 100% loss，Deck 不在网段上。所有结论来自
  `tsc` + 1073 用例 + bundle 字符串计数，**没有一张截图**。
- 删 `ModRow.tsx` 后 mod 行改为在 `src/index.tsx` 内联构造，编译与测试都过，但视觉效果没人看过。

---

## 十三、Round 86（2026-11-28 09:0x–10:4x UTC+8）

### 起点：一个不该出现的错误码

Round 85 部署后的真机冒烟里，`archive_mods("BetterRanching.2.0.5.zip")` 返回
`E_MANIFEST_UNSAFE`，detail 是 `no manifest parser named 'path_map'`。Round 84 的冒烟里
没见过这个。查下去发现是**两个独立缺陷**，而且第二个比第一个严重得多。

### 缺陷 A：`path_map` 是一个从未实现过的解析器名

- `deckymod/manifest.py:495` 的 `PARSERS` 只有 `json_map` 和 `xml_about`
- 但 `registry/games/cyberpunk.json` 和 `deckymod/user_games.py:245` 都声明了 `"parser": "path_map"`
- `git log -S"PathMapParser"` 为空——这个名字从来没有对应的类
- 触发点只有一处：`archive_mods` → `deckymod/file_drop.py:353 parser = manifest.parser_for(mp)`

关键在于 **root_merge 根本不需要 manifest 解析器**：`deckymod/root_merge.py:278`
`_package_id()` 自己用 `zipfile` 读 `mods/*/info.json` 的 `name`/`version`；
`_plan_archive()` 纯按路径路由。所以正确的修法**不是**去实现 `path_map`，而是把两处
声明删掉，并让 `archive_mods` 在 root_merge 上明确回答「这个概念不适用」。

### 缺陷 B：`install()` 在所有 root_merge 游戏上完全失效

Round 84（`9bebbbf`）给 `FileDropEngine.install()` 加了 `fomod_choices` 和 `member_root`
两个参数，并把它们**位置化**转发：

```python
# deckymod/smapi.py:713
return self._install_inner(zip_path, after_confirm, fomod_choices, member_root)
```

但 `RootMergeEngine._install_inner` 只收 3 个参数（第三个还是 `fomod_choices`）：

```
TypeError: RootMergeEngine._install_inner() takes from 3 to 4 positional arguments
           but 5 were given
```

被 `install()` 的 `except Exception` 吞成 `E_UNKNOWN`，日志里只有一行
`install unexpected: TypeError: ...`。**每一个 root_merge 游戏（Cyberpunk 2077 + 所有
用户自建游戏）的安装都废了**，而且连不带 `member_root` 的普通导入也一样——因为
`FileDropEngine.install` 总是转发 4 个。

真机确认（`.decky-probe/r86_deck_install.py`，经真实 Decky WS）：

```
ACTIVE_GAME 1091500 | Cyberpunk 2077 | enabled
STRATEGY root_merge
INSTALL_DRYRUN_CODE   E_UNKNOWN
INSTALL_DRYRUN_DETAIL TypeError: RootMergeEngine._install_inner() takes from 3 to 4 ...
PLAIN_CODE            E_UNKNOWN   ← 普通导入同样失败
```

### 为什么六个星期没人发现（三条同时成立）

1. Round 84 冒烟时活动游戏是 Stardew Valley（`file_drop`），`path_map` 一次没走到
2. `r84_smoke.py` 只调 `error_codes`/`status`/`recovery`/`check_mod_updates`/
   `archive_mods`/`inspect`，**从未调过 `install`**
3. 1073 个测试里 4 个文件构造 `RootMergeEngine`，**没有一个调 `.install()`**

第 3 条是最要命的：套件覆盖了 root_merge 的路径路由、`_package_id`、handover 多根、
loader 安装，唯独没有「装一个 mod」这个最核心的动作。已用 AST 核过。

### 缺陷 C：`hasattr` 探针认错了引擎

`main.py` 用 `hasattr(engine, "_set_enabled_inner")` 当「这是不是 file_drop」的判据。
但三个引擎**全都**实现 `_set_enabled_inner`，所以这个探针永远为 True。三处受影响：

- `main.py:626` `inspect` 的 `member_root` 分支
- `main.py:632` `archive_mods` 的 `hasattr(engine, "archive_mods")`（RootMergeEngine 继承它）
- `main.py:696` `install` 的 `fd_engine`

### 修法

**能力标志代替 `hasattr`**（`main.py` 唯一诚实的问法）：

| 标志 | `Engine` | `FileDropEngine` | `RootMergeEngine` |
|---|---|---|---|
| `SUPPORTS_FOMOD` | False | True | False |
| `SUPPORTS_MEMBER_ROOT` | False | True | False |
| `SUPPORTS_ARCHIVE_MODS` | False | True | False |

`main.py` 的三处判据全改为 `getattr(engine, "SUPPORTS_X", False)`，`install()` 的
`fd_engine and (...)` 改成两条前置守卫，各自返回带 `reason` 的
`E_CAPABILITY_DISABLED`（`no_fomod` / `no_member_root`）。RimWorld 的 `xml_list` 路径
仍然走原来的 3 参调用，byte-identical。

**签名补齐 + 显式拒绝**：`RootMergeEngine._install_inner` 补上 `member_root` 参数，
并在函数体最前面拒绝：

```python
if fomod_choices:
    raise ModError("E_CAPABILITY_DISABLED",
                   detail="[root_merge] this engine has no FOMOD installer: "
                          "the package is installed file by file",
                   context={"reason": "no_fomod"})
if isinstance(member_root, str):
    raise ModError("E_CAPABILITY_DISABLED",
                   detail="[root_merge] this engine installs the whole archive: "
                          "it has no member-root selection",
                   context={"reason": "no_member_root"})
```

注释里记了原始 `TypeError` 文本，以及「静默忽略比 TypeError 更糟」的理由。

**`archive_mods` 覆盖为返回信封**（第一次写成 `raise` 是错的——所有调用者都当它返回
信封，不包 try，探针立刻报 `ModError` 未捕获）：

```python
def archive_mods(self, zip_path: str) -> dict:
    return err("E_CAPABILITY_DISABLED",
               detail="[archive_mods] this engine installs the whole "
                      "archive, so there is no mod root to pick",
               data={"reason": "no_archive_mods"})
```

**`smapi.py` 的 `except ModError` 补 `data`**——否则子类拒绝的理由词会在出口丢失，
UI 只能显示笼统句，正是本轮要修的东西。

**registry 加载期校验**：新增 `Registry._check_parser_declaration()`，描述符声明了
未注册的 parser 名就在加载时 `raise ModError`，detail 里列出全部已知名字。这是防
「缺陷 A 再发生一次」的根本手段——它让错拼的解析器名在**加载时**就炸，而不是等用户
点开某个文件才看见。

### 回归测试（`tests/test_engine_capabilities.py`，19 用例）

八组：hook 签名与基类一致 / 声明的能力标志与实际一致 / root_merge 装机真的成功且文件
落盘 / 三种不支持的参数各自被拒并带 reason / `archive_mods` 在 file_drop 上仍工作 /
registry 拒绝未注册 parser / RPC 边界用词句回答而不是异常。

写测试时踩的两个坑都记在这里：

- **独立继承链不能当子类比**。第一版要求所有引擎的 `_install_inner` 都是 4 参，把
  `Engine`（自己一条链，`install` 只转发 2 个）也算进去 → 误报。改为
  `if not issubclass(cls, FileDropEngine): continue`，另加
  `test_every_engine_hook_matches_the_wrapper_that_calls_it` 按各自链比较。
- **patch `main.Registry` 影响不到引擎内部**。`deckymod/smapi.py:52` 有
  `from .registry import Registry`，`FileDropEngine.__init__` 用自己模块命名空间的
  `Registry()`，而 `main.py:70 _make_engine()` 只传 `decky=`、不传 `registry=`。修法是
  测试里直接把 fixture 建好的引擎交给 `plugin.engine`。

### 验证

```
1101 用例全绿（skipped=18）
tsc --noEmit → exit 0
rollup -c    → exit 0，dist/index.js 264303 B
validate_i18n.py → EN/ZH 各 473 键、parity 一致、ERROR_CODES 52、USED_BUT_MISSING 空
```

### 变异验证（`.decky-probe/r86_mutate.py`）：10 个 mutation，零存活

| 改坏什么 | 谁抓到 |
|---|---|
| `_install_inner` 丢掉 `member_root` 参数 | `test_the_files_really_land_and_the_journal_records_them` |
| `member_root` 静默忽略而非拒绝 | `test_member_root_is_refused_not_ignored` |
| `ModError` 的 context 不再进 `data` | `test_auto_import` |
| root_merge 谎称支持 `archive_mods` | `test_file_drop_still_declares_support_and_answers_real_roots` |
| `archive_mods` 改抛异常而非返回信封 | `test_archive_mods_is_refused_with_its_own_envelope` |
| 描述符重新声明 `path_map` | `test_11_production_is_wired` |
| registry 停止校验 parser 名 | `test_an_unregistered_parser_name_fails_the_load` |
| `inspect` 恢复 `hasattr` 探针 | `test_no_engine_probes_another_engine_by_hasattr_in_main` |
| `install` 去掉 `member_root` 守卫 | `test_the_source_actually_asks_the_declared_flags` |
| `install` 去掉 `fomod` 守卫 | `test_the_source_actually_asks_the_declared_flags` |

harness 自己踩了三个坑，都写进了注释：① 第一版副本漏 `src/` 和 `docs/`，基线自带
55 个失败，所有「caught」作废 ② 仓库根的 `tmpg7_5o_1s` 是 ACL 锁定的崩溃残留，
`copytree` 直接 `WinError 5` ③ **副本路径必须短**——handover 的 quarantine 子目录名是
写根绝对路径的 slug，副本每深一层都会在目标路径里重复，跨过 `MAX_PATH` 后
`os.replace` 报 `WinError 3`（真仓根下 149 字符，`.r86mut\baseline` 下 279 字符）。

### 没做到的

- **真机一次没跑过**。修复有两个独立证据（1101 用例 + 10 个变异），但「Deck 上的
  `install` 到底恢复没有」只有真机能答。`cyberpunk.json` 的 `EnableDisable` 是 false，
  所以真机 dry-run（`after_confirm=False`）是零风险的第一步。
- **`E_CAPABILITY_DISABLED` 的 message 仍是「This action is not available in this
  version.」**，对「这个引擎不做这件事」是错的话术。没改是因为它被 52 个错误码表统一
  管理，改 message 会动到所有调用点；本轮靠 `data.reason` + `ERRR_*` 两层兜住措辞。
- **没加错误码**。新增一个 `E_NOT_APPLICABLE` 更准确，但会让错误码表从 52 变 53，
  影响 `error_codes` RPC 契约与三个校验脚本。留给后续轮次决定。

## 十四、Round 87（2026-11-28 10:46–11:0x UTC+8）

起点不是计划，是 Round 86 部署后的一次真机探针。`status` 报 `mods=[]`，我先误判成
「插件把装好的 mod 弄丢了」，实际是探针读错了层级（`data["state"]["mods"]`）。读对之后
暴露出两个真缺陷，**都是 Round 81 前后就存在的，不是 Round 86 引入的**。

### 缺陷 D — 重装之后 `files` 翻倍、`present` 撒谎

`deckymod/root_merge.py:523 _placed_for(package_id)` 返回该 packageId **历史上所有**
`FILE_PLACED` 行，不按 txn 过滤。于是一个两文件包装第二次报 `files=4`；`present` 遍历
全部历史行，旧 txn 的 target 早已不存在，所以**明明在盘上的 mod 报 `present=False`**，
面板提示用户重新安装。真机 journal 里 `r86.write` 有 6 条 `FILE_PLACED`（两个 txn 各 2
条 + 2 条 Round 78 的测试残留）。

修法：取该 id **最后一条 `MOD_INSTALLED` 的 txn** 作为「当前安装」，只认这个 txn 的行。
旧 journal 可能只有 `FILE_PLACED` 没有 `MOD_INSTALLED`（早期 loader 安装），那种情况
回退到全部行——**宁可多认几行，也不能丢掉用户再也删不掉的文件**。

### 缺陷 E — 卸载删了文件，留下空文件夹

`_uninstall_inner` 只 `os.remove(dest)`，从不删目录（全文件的 `grep rmdir` 只有
`_drop_staging` 与 quarantine 清理）。真机上卸载 `r86.write` 后 `Cyberpunk 2077/mods/`
下留着 `R86Write/`。

修法：新增 `_prune_empty_dirs(r, dest)`，从文件所在目录向上走。三重保护写在循环顺序里：

1. 只用 `os.rmdir`——非空目录必失败，所以任何还装着东西的文件夹天然不会被碰；
2. 永不删声明的 write root 本身、`_protected()` 里的路径、game root；
3. 只在 `game_root` 之内向上走，而 `_route` 当初就把每个 target 放进 write roots 了。

`_uninstall_inner` 的返回信封新增 `"pruned_dirs"`。

### 验证

- `Ran 1114 tests` / `OK (skipped=19)`；`tsc --noEmit` exit 0；`rollup -c` exit 0
  （`dist/index.js` 264303 B，**一个字节没变**——这轮只改后端）。
- 新建 `tests/test_reinstall_ownership.py`（14 用例）：当前安装只拥有自己的文件、重装
  从空列表开始、重装到新目录报 present=True、卸载找到全部当前文件、旧 journal 仍可卸载、
  文件夹被剪掉、write root 不被剪、装着别人文件的文件夹不被剪、`pruned_dirs` 有值。
- **变异验证**（两轮）：`_placed_for` 换回累加全部行 → 4 个用例失败；剪枝禁用 → 2 个；
  剪枝忽略 write roots → 1 个；剪枝改成 `shutil.rmtree` → 2 个。**第一条「忽略非空检查」
  的变异是等价变异（两个分支都调 `os.rmdir`），caught=0 是变异写错，不是测试弱。**
- **真机前后对比**（`.decky-probe/r87_deck_write.py`）：修复前 4 项 FAIL（`files=4`、
  `present=False`、confirm 数 4、两个文件夹残留）；修复后 14 项全 PASS
  （`files=2 present=True`、列表里消失、无残留文件、无残留空目录）。
- 部署：只改一个文件，`scp` + `sudo cp` 进 `py_modules/deckymod/root_merge.py`，
  sha256 `4cc61558…d454496d` 设备与本地一致，重载后 `active`，无 traceback。

### 没做到的

- **只在 Cyberpunk 的合成/真实目录树上验过**。`_prune_empty_dirs` 对 `bin/x64/plugins`
  这类多层 write root 没在真机跑过——逻辑上等价，但没有证据。
- **`status()` 里 `present` 的语义仍只对 root_merge 成立**。file_drop 引擎那边用的是
  `scan_installed_mods` 的目录扫描，两套判据并存，没有统一的「这个 mod 现在算不算装着」
  定义。这是结构问题，留给后续轮次。

---

## 十五、Round 88 — 删掉整套 Nexus key（2026-11-28 11:5x–12:2x UTC+8）

用户 m05103 逐字：「那就不需要第8项了，然后一些小字我认为也不要，你从多角度分析，
是否需要，也可以反驳」。我要的是决策依据，不是执行指令，所以按 spec-first 走 L2：
先量，再给三选一。用户 m05240 逐字回「B」——最彻底的那条。

### 决定依据（全部来自真机与算术，不是偏好）

| 事实 | 来源 |
| --- | --- |
| 免费 key 能读元数据（`mod info` / 文件列表 / 三个 feed 都 200） | Round 20 真机实测 |
| 但 `download_link` 对免费账号一律 403「this is for premium users only」 | Round 18 起多次实测 |
| Nexus API 没有关键词搜索端点（`mods/search.json` 把 `search` 当 mod id，422） | Round 20 |
| 网站 HTML 对非浏览器客户端一律 403 Cloudflare | Round 18 |
| 「下载 MOD」区占 QAM 700px 视口的约 86%，其中按钮 432px、小字 168px | 本次算术 |
| 该区里有 4 个可聚焦行属于 API key 输入框 | 代码计数 |

结论：**key 换不到任何一次真实下载**，只换来一个要保护的秘密和一个「没有可用 key」的
死胡同。留下来的是三个不需要 key 的网站打开器。

### 删了什么

| 类别 | 内容 |
| --- | --- |
| 后端 RPC | `api_key_status` / `set_api_key` / `delete_api_key` / `nexus_validate` / `nexus_recent` / `nexus_mod` / `nexus_download_link` / `check_mod_updates`（公开 RPC 38 → **30**） |
| 后端模块 | `deckymod/credentials.py`（整删）、`deckymod/update_check.py`（整删）、`deckymod/nexus.py` 395 行 → 98 行纯 URL 构造器 |
| 后端私有方法 | `_nexus_domain()`（只服务那 8 个 RPC）、`_nexus_key()` |
| 前端 | `src/components/ApiKeyBox.tsx`（整删）、`doCheckModUpdates`、`UPDATE_CHECK_*` 按钮、`src/api.ts` 7 个 wrapper、`src/types.ts` 12 个类型 |
| i18n | 473 → **447** 键（24 个孤儿 + `ERRR_NO_KEY` / `ERRR_KEY_REJECTED` 两个失联句子） |
| 小字 | `WRITE_GATE_NOTE`（与 `READ_ONLY_BANNER` 重复）、`IMPORT_OSK`（与 placeholder 重复） |
| 测试 | 删 `test_nexus_credentials.py`（446 行）、`test_update_check.py`（248 行）；`test_wired_contract.py` 整类重写为「凭证必须不在」 |

**保留**：`open_mod_page` / `open_search_page` / `open_browse_page`（从不需要 key）、
`_nexus_browse_domain()`、`deckymod/nexus.py` 的三个 URL 构造器与 `MAX_QUERY_CHARS`、
`ERRR_NO_NEXUS_DOMAIN` / `ERRR_SOURCE_DISABLED`（其余 RPC 仍在用这两个 reason）。

### 新增的守护

`tests/test_wired_contract.py` 新增四类：
- `TestRpcSurface`：30 个 RPC 的计数快照 + 8 个退休 RPC 必须缺席 + 3 个打开器必须存在
- `TestNoCredentialLeftBehind`：`credentials.py`/`update_check.py` 不存在、`main.py` 无那两行 import 且 `api_key` 零出现、没有 RPC 收 `api_key` 参数、`deckymod/*.py` 里无 `nexus_api_key` 字符串
- `TestNexusModuleIsUrlOnly`：`nexus.py` 只 import `urllib.parse`（排除 `__future__`）、代码里无 `api.nexusmods.com`（docstring 里写这个域名是**故意的**，它解释为什么删）、**必须有** `www.nexusmods.com`、三个构造器仍在
- `TestEveryReasonWordHasASentence`：`main.py` 发出的每个 `reason` 词在两个字典里都有句子，且每个 `ERRR_` 句子都有对应的发射者；先断言 regex 有命中，否则正则坏了会静默通过

变异验证：往 en.json 加回一条孤儿句子 → 2 例红；从 zh 删掉一个在用的键 → 2 例红；
只改值不改键 → 仍绿（正确）。

### 验证

```
Ran 1052 tests in 27.663s   OK (skipped=16)
tsc --noEmit                exit 0
rollup -c                   exit 0   dist/index.js 248544 B（-15759 B）
validate_i18n.py            EN 447 / ZH 447, parity [], EXIT=0
validate_p0.py              PUBLIC_RPC_COUNT 30, ALL_STATIC_CHECKS True
validate_api_arity.py       BAD 0
```

bundle 逐项：`ApiKeyBox` 0、`UPDATE_CHECK` 0、`api_key` 0、`check_mod_updates` 0、
`nexus_validate` 0；`ERRR_` 68 次、`archive_mods` 4、`border-box` 3、`0.6875rem` 1 全在。

### 部署（2026-11-29 01:2x UTC+8，Deck `deck@192.168.66.191`）

- 打包脚本 `.decky-probe/r88_pack.py`：52 条目（`main.py` + 2 个 dist + 36 个
  `py_modules/deckymod/*.py` + 13 个 registry JSON），335484 B，sha256
  `1a4e48a957707fbc2d280590ac7628d744c94eb33748409b752501cc389c64cc`。
  脚本自身拒绝已删模块混进产物（`STALE_IN_PAYLOAD []`）。
- **新增一节前验证** `.decky-probe/r88_verify_payload.py`：把 tgz 解到模拟的
  `~/homebrew/plugins/decky-mod-manager`，删掉两个已删模块，然后**只从该树**
  `import deckymod` / `import main`。结果：`TOP_DIRS ['dist','main.py','py_modules']`、
  `games ['cyberpunk','factorio','rimworld','stardew','valheim']`、
  `ENTRY_RPC_COUNT 30`、`nexus_has_api_host False`、
  `still_importable_credentials False`、`VERDICT LOADABLE`。
  **这条验证自己被变异验过**：把后端按 Round 84 的错误方式打到 `deckymod/`，
  它给出 `VERDICT BROKEN` + 45 条 `unexpected entry`，而不是抛 traceback。
- 部署 `.decky-probe/r88_deploy.py`：备份 → scp 校验 tgz 摘要 → `--no-same-owner`
  解包 → **`rm -f` 两个已删模块**（解包永不删除，设备从 R87 升上来会留着
  `credentials.py`，它还能 import，是这轮最安静的失败模式）→ 按**远端路径**
  逐文件比 sha256 → reload。
- 结果：`NO_REMOTE 0 / DIFF 0 / REMOVED_ON_DISK_GONE True`，`plugin_loader.service`
  active，日志 `2026-11-28T17:28:18Z [info] Decky MOD Manager loaded (Stardew Valley /
  SMAPI (detect-only))` + `plugin loaded`，无 traceback。
- 设备实测：`credentials.py` 与 `update_check.py` **GONE**，模块 36 个，
  `dist/index.js` 248544 B、map 286483 B；bundle 里 `ApiKeyBox`/`UPDATE_CHECK`/
  `api_key`/`check_mod_updates`/`nexus_validate`/`doCheckModUpdates` 全 **0**，
  而 `open_browse_page` 2 / `border-box` 3 / `0.6875rem` 1 / `archive_mods` 3 都在；
  11 个 `ERRR_` 键各 6 次出现。
- 真机冒烟 `.decky-probe/r88_deck_smoke.py`，**16 项全 PASS**：8 个退役 RPC 逐个
  返回 `type:-1` + `'Plugin' object has no attribute '<name>'`（不是「返回 not-ok」，
  是 dispatch 层就没有这个方法）；`open_search_page("")` 在 `openurl` 之前被
  `E_PATH_INVALID query is empty` 拒掉；`open_browse_page("trending")` 与
  `open_search_page("Automate")` 分别开出
  `https://www.nexusmods.com/stardewvalley/mods?sort=trending` 与
  `.../search/?gsearch=Automate`；`recovery`/`list_inbox`/`history` 仍答；
  `inspect("/nope")` 与 `install("/nope")` 都是 `E_PATH_ESCAPE`。

### 这轮踩的两个部署坑（都是老坑的新形态）

1. **哈希文件的路径分隔符**：`os.path.join` 在 Windows 上生成反斜杠，写进
   `r88_local_hashes.txt` 之后，与设备 `sha256sum` 输出的正斜杠路径对不上，
   脚本报 `NO_REMOTE 49` —— 而部署其实完全成功。**Python 其他部分是好的，
   只有比对方式错了。**打包脚本已改成 `.replace("\\", "/")`。
2. **reload 是异步的**：读一次日志正好读到 `plugin unloaded`，脚本判「没有干净加载」。
   改成轮询等 `plugin loaded` 出现在尾部三行内。

### 没做到的

- **面板没目视**：§B.7 的 X1–X5 仍全 `DEVICE`。「86% → 45%」是算术，不是测量。
  部署和真机 RPC 都通了，但**没有一张截图**证明那个区现在不用滚动。
- 音量键（第 3 项）、真机写入签核（第 2 项）都不在本轮范围内。

---

## 十六、Round 89 — file_drop 在真机上的第一次真实写入

### 起点：一个从来没有被真机验证过的引擎

项目里每一次「真机写入已验证」都是 `root_merge`（Cyberpunk 2077）：Round 86 的
`r86_deck_write.py`、Round 87 的 `r87_deck_write.py` 都是。而 `file_drop`——
Stardew Valley 用的那个、这个项目从第一天起就在开发的那个引擎——的写路径**只在
合成树上跑过**。`docs/ACCEPTANCE.md` 的 op #3/#5 因此长期停在 `DEVICE`。

Round 89 补的就是这一次。

### 做了什么

`.decky-probe/r89_deck_write.py`（进 git 之外的探针目录，跑在 Deck 上，经真实
Decky WS `127.0.0.1:1337`，不是模拟）。做九件事：

```
W1 无 Amethyst 共存标记          Mods/.mm_deployed / Mods_Core/ 都不在
W2 dry run 到 confirm 且不写盘    phase=confirm，目标目录仍不存在
W3 真实安装                       packageId=R89.Probe.Write
W4 文件落盘                       ['R89ProbeWrite.dll', 'manifest.json']
W5 status 读回 manifest           dir/uniqueId=R89.Probe.Write/version=9.9.9
W6 列表恰好 +1                    28 -> 29
W7 禁用挪到 .decky-disabled/      in_mods=False in_disabled=True
W8 启用挪回 Mods/                 in_mods=True in_disabled=False
W9 卸载 + 文件夹消失 + 列表回退     clean
```

**9 项全 PASS。** 设备留在原状：`Mods/` 28 项、0 个 R89 残留、quarantine 从 50
回到 48（探针自己造的两次卸载各留一个还原点，已删）。

### 两个自伤，都值得记

1. **拿 root_merge 的字段断言 file_drop 的行**。第一版探针断言
   `row["present"] is True` 与 `row["files"]`，第一次跑报了 2 个 FAIL。真实情况是
   两个引擎的 `state.mods` 行**不是同一个结构**：
   - `file_drop`：`dir` / `uniqueId` / `name` / `version` / `author` /
     `dependencies` / `missing_dependencies` / `update_keys` ……（manifest 解析出来的）
   - `root_merge`：`packageId` / `name` / `version` / `enabled` / `dir` / `files` /
     `present` / `txn` / `installed_at` ……（journal + FILE_PLACED 算出来的）

   面板两条路都读 `dir`，所以都能显示——**但那不意味着在 Stardew 上验收过的面板
   等于在 Cyberpunk 上验收过**。已作为开放事项第 19 项记下来。

2. **卸载把内容留在 quarantine 里，是设计不是 bug**。第一次跑完我 `find` 到
   quarantine 从 48 变 50，一度以为是残留；实际是 `uninstall_quarantine` 的正常
   行为（还原点）。探针的 `finally` 只清 `Mods/` 与 `.decky-disabled/`，不碰
   quarantine，所以我手工删了那两个 txn 目录。**下次写这类探针要一开始就想清楚
   「哪一层是可丢弃的」**。

### 顺带纠正一处过期文档

`docs/ACCEPTANCE.md` §B.1 顶部原本写着「op #5 enable/disable 在 file_drop 下
**不存在**（`enable_disable=false`；UI 隐藏 Toggle 按钮）」。这是 Round 39 时代的
描述，**早已不成立**：

- `registry/games/stardew.json` 的 `capabilities.enable_disable` 是 `true`；
- `src/index.tsx:1700` `const canToggle = fd ? !!caps.enable_disable : true;`
  因此会渲染开关；
- 设备实测（上面 W7/W8）禁用与启用都工作，且是零删除的目录换父。

已把那段改成「偏差与其撤销」并附三条证据。**这类「文档说没有、代码里有」的偏差
比 bug 更难发现**，因为它不会报错——它是靠真机跑一遍才撞出来的。

### 验证

`Ran 1052 tests` / `OK (skipped=16)`（本轮只改文档与探针，测试数不变）。

### 没做到的

- **面板仍然没目视**：§B.1 的 op #4/#5、§B.7 的 X1–X5 全 `DEVICE`。我验的是
  RPC 与磁盘，不是像素。
- 音量键（第 3 项）仍需用户关机重置 EC。

---

## 十七、Round 89 续 — 一个「mods 全是按钮盲区」的游戏

### 怎么发现的

查 `src/index.tsx` 里 mod 详情按钮的显示条件时撞见的。三条判据全都以「引擎是不是
file_drop」为前提：

```
const canToggle         = fd ? !!caps.enable_disable : true;
const canRemove         = fd && !readOnly;
const canToggleDisabled = fd && !readOnly && canToggle;
```

`fd` 是 `isFileDrop(status)`，只在 file_drop 上为真。所以 **Cyberpunk 2077
（root_merge）和每一个用户自建游戏（`deckymod/user_games.py` 全部是
`"engine": "root_merge"`）在 mod 详情里一个动作按钮都没有**——没有卸载，也没有
「打开 mod 页面」。

后端一直是通的：`deckymod/root_merge.py` 的卸载闸门是
`self._gate("uninstall_quarantine")`，`registry/games/cyberpunk.json` 写着
`uninstall_quarantine: true`；Round 87 还在真机上证明了 root_merge 的
install/uninstall 能用。**缺的只是那个按钮。**

`canRemove` 来自 `6ef64f6 Round 39`，`git log -L` 确认之后从未改过。更糟的是
`tests/test_manage_existing.py` 把这行源码**原文**当契约钉住了：

```python
self.assertIn("const canRemove = fd && !readOnly;", self.src)
```

也就是说，**测试在保护这个 bug**。

### 改法

三条判据改读 `capabilities`（每个引擎的 `status()` 都返回它），与后端闸门同源：

```tsx
const canToggle         = !!caps.enable_disable;
const canRemove         = !readOnly && !!caps.uninstall_quarantine;
const canToggleDisabled = !readOnly && canToggle;
```

`readOnly` 那一半保留——别人的 mod 管理器占着 `Mods/` 时仍然不写，能力标志不能
推翻这一条。

`openModList()` 是 file_drop 和 root_merge 共用的唯一列表路径，所以一处改动同时
覆盖两个引擎和所有用户自建游戏。

### 测试改成什么样

`test_detected_mod_detail_offers_uninstall` 改为断言新表达式 + `assertNotIn` 旧
表达式；新增 `test_no_action_button_is_gated_on_the_engine_name`，对三条旧判据
逐个 `assertNotIn`。

**新测试立刻咬到了我自己**：第一版在源码注释里逐字引用了旧表达式，而
`assertNotIn` 是纯子串匹配、分不清注释与代码，测试因此变红。把注释改成散文式
描述才过。这和上面「测试钉住 bug」是同一类错误的镜像——**对源码文本做子串断言，
永远无法区分代码与解说**。这一轮它咬了三次：`canRemove`、`canToggle`、然后是
新写的 `readOnly` 注释。

### 同一类问题的另外四处：`readOnly` 与只读三兄弟

顺着上面的审计往下查，`readOnly` 自己也带着引擎名前缀：

```tsx
const readOnly = fd ? !!status?.state?.read_only : false;   // 改前
const readOnly = !!status?.state?.read_only;                // 改后
```

**今天恰好不出错**，而这正是它值得记下来的原因：`root_merge.status()` 硬编码
`"read_only": False`（`deckymod/root_merge.py:895`），`xml_list` 的 `status()`
根本没有这个字段——缺失即 `false`，与旧行为一致。旧写法在两个被排除的引擎上
都「对」，但是它是对的**碰巧**。

读 `readOnly` 的渲染块有三个，全都写成 `fd && readOnly`：

```
只读横幅        READ_ONLY_BANNER
接管按钮        HANDOVER_BTN
为什么只读      LAYOUT_WHY_TITLE + foreignWhy()
```

在 root_merge 游戏上这三块永久不可能出现，**哪怕将来某个 `status()` 开始报
`read_only: true`**。而 `handover_mods` 本来就继承给了 root_merge，
`RootMergeEngine._handover_roots`（`deckymod/root_merge.py:814`）就是它的覆盖
——操作两边都有，只有面板拒绝提供。三块全部改成只判 `readOnly`。

### 真机上的价值层证据

`.decky-probe/r89b_caps2.py`（经真实 Decky WS，用与面板相同的判据算）：

```
stardew    file_drop   enable_disable=True   uninstall_quarantine=True  read_only=False
           -> canToggle=True   canRemove=True   canToggleDisabled=True    mods=28
cyberpunk  root_merge  enable_disable=False  uninstall_quarantine=True  read_only=False
           -> canToggle=False  canRemove=True   canToggleDisabled=False   mods=0
```

即 Cyberpunk 上「卸载按钮的条件」为真、「Disable 的条件」为假。V1/V2 要看的
两个条件都对，剩下的差别只有渲染本身。设备已切回 stardew。

### V4：现配一个用户自建游戏，验完就删

`deckymod/user_games.py:204 descriptor_for()` 给每个用户自建游戏都是
`"engine": "root_merge"`，所以它们和 Cyberpunk 一样曾被面板当成「无按钮」。
设备上 `data/games/` 是空的（没有现成的自建游戏可点），所以
`.decky-probe/r89c_usergame.py` 现配一个、验完删掉——**不装 mod、不动游戏文件**：

```
TARGET appid=1868140 name=DAVE THE DIVER
  configure_game accepted                    PASS
  switch to the user game                    PASS
USER_GAME DAVE THE DIVER / root_merge
           caps enable_disable=False uninstall_quarantine=True read_only=False
           -> canToggle=False canRemove=True canToggleDisabled=False
  status really is the user game             PASS  active=1868140
  V4 canRemove is True on a user game        PASS
  canToggle equals the descriptor            PASS  enable_disable=False canToggle=False
  canRemove is independent of canToggle      PASS
  forget_game cleaned up                     PASS  deleted=True
  device is back on stardew                  PASS  413150 / mods 28
FAILURES: []
```

三个坑，全是**探针自己写错**，产品没错：

1. **`configure_game` 不返回 `game_id`**。它返回保存的记录（appid/name/
   write_roots/engine/source…），id 是推导的：`deckymod/user_games.py:190` 的
   `game_id(appid)` = `"user_%d"`。第一版从响应里取 `game_id` 得到空串，
   `switch_game("")` 被 `E_CAPABILITY_DISABLED` 拒掉，**而后面两条断言仍然
   "PASS"**——因为它们读的是还活着的 Stardew 状态。**这种「前置条件静默失败、
   断言仍绿」比报红更危险**，现在两条都挂上了 `active_now == appid`。
2. **用户自建游戏的 `enable_disable` 本来就是 `false`**（`user_games.py:263`），
   所以 `canToggle=False` 是正确结果。第一版断言「应为 True」，报了一条假 FAIL。
3. `game_setup` 的 `candidates` 里 `exists` 全是 `false`（DAVE THE DIVER 没有
   `BepInEx/plugins` 目录）。**这不妨碍配置**：`user_games._clean_root()` 只校验
   写根是不是安全的相对路径，目录由 root_merge 在安装时创建。第一版因为
   「没有已存在的候选」直接放弃，是多余的限制条件。

V4 现在从「需要先配游戏、无法验证」变成「条件已证、只剩像素」。

### 验证

- `Ran 1055 tests in 21.497s` / `OK (skipped=16)`
- `tsc --noEmit` exit 0
- `rollup -c` exit 0，`dist/index.js` **249839 B**、`dist/index.js.map` 287658 B
- bundle 逐项：`uninstall_quarantine` 3、`enable_disable` 2、`isFileDrop` 4、
  `status?.state?.read_only` 1；旧判据 `fd ? !!caps.enable_disable` **0**、
  `fd && !readOnly` **0**、`fd && readOnly` **0**
- 变异验证：把两处 `{readOnly ? (` 改回 `{fd && readOnly ? (` →
  `test_manage_existing` 2 个用例失败；还原后全绿

### 部署

只改前端一个文件，所以只推两个 bundle。备份
`~/DeckyModManager-Archive/backups/dist-before-r89c`（249424 / 287346）→ scp
`/tmp` → `cp` 进 `dist/`。设备侧 sha256 `0e086f04…26a19fb`（`index.js`）与本地
一致。`systemctl restart plugin_loader.service` → `active`，日志
`2026-11-28T19:10:00Z [info] Decky MOD Manager loaded (Stardew Valley / SMAPI
(detect-only))` + `plugin loaded`，无 traceback。设备侧 surface 与本地同值。
真机 RPC 冒烟 16 项全 PASS（52 码 / 413150 file_drop / 8 个退役 RPC 均
`no attribute` / 三个 opener 可达 / `recovery`、`list_inbox`、`history` 仍答 /
坏路径 `E_PATH_ESCAPE`）。

### 没做到的

- **面板仍然没目视**。`docs/ACCEPTANCE.md` §B.9 的 V1–V5 全 `DEVICE`，其中 V2
  （Cyberpunk 详情里不该出现 Disable，因为 `enable_disable: false`）最容易做错，
  代码层有测试钉表达式、真机有价值层证据，但「屏幕上确实没有那个按钮」只有真人
  能确认。§B.7 的 X1–X5 同理。
- 用户自建游戏的 V4 无法验证：设备上 `~/homebrew/data/decky-mod-manager/data/games/`
  是空的，没有自建游戏可点。
- 音量键（第 3 项）仍需用户关机重置 EC。

---

## 十八、Round 89d — 面板标题写着别的游戏名

### 起点

HEAD = `35496fe`（Round 89c：V4 在真机上验完并 `forget_game` 清掉）。工作树干净。
Round 89 续修好的是**动作层**——三个写入判据不再按引擎名。这一轮发现**文字层**
还是同一套假设。

### 缺陷

一个 Cyberpunk 2077 玩家打开面板，区块标题读作：

> Decky MOD Manager — RimWorld (MVP, selection A)

标题是 `fd ? t("TITLE_FILEDROP") : t("TITLE_XML")`，`fd` = `isFileDrop(status)`，
只有 `file_drop` 引擎为真，而 `file_drop` 只有星露谷。Cyberpunk 是 `root_merge`，
每一个用户自建游戏也是（`deckymod/user_games.py:204` 写 `"engine": "root_merge"`）
——**除星露谷以外所有游戏的标题都是 RimWorld**，不是边缘情况。

同一形状还有三处：

| 位置 | 旧键 | root_merge 游戏被告诉什么 |
|---|---|---|
| `importSuccess` | `IMPORT_OK_XML` | 「NOT enabled yet (use Enable (A))」 |
| `showInfo` 副标题 | `SUBTITLE_XML` | 「enable it separately with Enable (A)」 |
| 加载器行 | `SMAPI_LINE` | 只对 file_drop 显示，但 factorio 也是 file_drop 却没有 SMAPI |

这个建议**做不到**：`root_merge` 的 `enable_disable` 是 `false`，没有 Enable 按钮
可按；它的 install 信封里也没有 `enabled` 字段（`xml_list` 有且为 `False`，
`file_drop` 有且为 `True`）。

### 修法

三个问题各有各的正确来源，都不是 `fd`：

| 问题 | 错的来源 | 对的来源 |
|---|---|---|
| 当前是哪个游戏 | `fd ? Stardew : RimWorld` | `status.game.name`（三个引擎都填） |
| 有没有启用步骤 | `fd` | `capabilities.enable_disable` |
| 这次安装启用了吗 | `fd` | 安装信封自己的 `enabled` 字段 |

`status.game.name` 的来源已核：`deckymod/smapi.py:538` 与
`deckymod/root_merge.py:871` 都写 `"name": ident.get("name") or self.game_id`；
`deckymod/engine.py:176` 为 xml_list 硬编码 `"RimWorld"`（那里确实只有这一个游戏）。

`importSuccess` 变成三段：信封说 `enabled === true` → 「已安装并启用」；否则看
`capabilities.enable_disable` → 「尚未启用（用启用 (A)）」；都不是 → 「这个游戏没有
单独的启用步骤」。加载器行去掉硬编码的「SMAPI」，改成 `Loader: {loader} · launcher
option: {lo}`。

### i18n

七个键退役（`TITLE_FILEDROP`、`TITLE_XML`、`SMAPI_LINE`、`IMPORT_OK_FD`、
`IMPORT_OK_XML`、`SUBTITLE_FD`、`SUBTITLE_XML`），八个新键进（`TITLE_APP`、
`TITLE_APP_NONE`、`LOADER_LINE`、`IMPORT_OK_ENABLED`、`IMPORT_OK_NOT_ENABLED`、
`IMPORT_OK_NO_TOGGLE`、`SUBTITLE_TOGGLE`、`SUBTITLE_NO_TOGGLE`）。447 → **448 键**，
en/zh 对齐。脚本 `.decky-probe/r89d_i18n.py` 写前断言字典处于规范 dump 形态，写后
三项校验（删掉的键名不得再出现在 `src/`、新增的键必须被 `src/` 引用、两字典键集
相等），任一项不过就 `SystemExit`。实测 `REMOVED_BUT_STILL_REFERENCED []`、
`ADDED_BUT_NEVER_REFERENCED []`、`VERDICT OK`。

### `fd` 仍然正确的地方（不动）

四处：`...(fd ? [] : [t("DETAIL_W1", …)])`（root_merge 无 ModsConfig.xml，没有 W1
可报）、`if (fd && badges.minimumApiVersion)`（`MIN_API` 是 SMAPI 概念）、`toggle`
的两阶段确认（file_drop 移动目录需要 dry run，root_merge 逐文件安装不需要）、以及
`isFileDrop` 本身用来选引擎专属细节。**判据：引擎差异是引擎决定的，能力差异是
描述符决定的；`fd` 可以回答前者，永远不能回答后者。**

### 测试

`tests/test_manage_existing.py::test_no_visible_text_names_a_game_the_engine_flag_cannot_identify`
断言七个退役键在 `src/index.tsx` 里不存在，再断言四处替换都在。静态文本断言，
与 Round 89 的 `test_no_action_button_is_gated_on_the_engine_name` 同一技术——也
继承同一个告诫（见 §八最后一条）：子串断言分不清代码与注释，所以这个测试自己的
docstring 也不逐字引用退役表达式。

### 验证

```
Ran 1056 tests in 22.693s   OK (skipped=16)
tsc --noEmit                exit 0
rollup -c                   exit 0    dist/index.js 251923 B / map 289681 B
sha256  0491d9ba3758bfb49eaf23c525a0bea6a37e89696d4e1be627c95466d7c6b4c9
       41c6c6727156c290abb846722ffc1ab689a97a20d0403a03fd8266587478df8f
```

产物逐键四数：退役七键各 **0**；`TITLE_APP` 14、`LOADER_LINE` 7、
`IMPORT_OK_NO_TOGGLE` 7、`SUBTITLE_NO_TOGGLE` 7。

验证器：`validate_i18n.py` → 448/448、`EN_MINUS_ZH []`、`ZH_MINUS_EN []`、
`ERROR_CODES 52`、`USED_KEYS 344`、`DATA_KEYS 11`、无 missing / empty；
`validate_p0.py` → `ALL_STATIC_CHECKS True`；`validate_api_arity.py` → `BAD 0`。
`CRLF_FILES []`。

### 部署

只改前端，两个 bundle。备份 `~/DeckyModManager-Archive/backups/dist-before-r89d`
（249839 / 287658）→ scp `/tmp` → `cp` 进 `dist/`。设备 sha256 与本地一致：
`0491d9ba…c6b4c9`（`index.js` 251923 B）、`41c6c672…8df8f`（map 289681 B）。
`systemctl restart plugin_loader.service` → `active`，日志
`2026-11-28T19:46:31Z [info] no migrations for schema 0.1.0-mvp` +
`Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))` +
`plugin loaded`，无 traceback。

设备侧 surface 与本地同值：退役七键各 0、`TITLE_APP` 14、`LOADER_LINE` 7、
`IMPORT_OK_NO_TOGGLE` 7、`SUBTITLE_NO_TOGGLE` 7、`uninstall_quarantine` 3。
真机 RPC 冒烟（`r88_deck_smoke.py`）**16 项全 PASS / `VERDICT ALL PASS`**。

**价值层证据**（`.decky-probe/r89d_names.py`，只两次 `status`、不写盘）：
```
stardew    game.name='Stardew Valley'   enable_disable=True
           TITLE    Decky MOD Manager — Stardew Valley
           SUBTITLE Import installs the folder; you can enable or disable it afterwards.
cyberpunk  game.name='Cyberpunk 2077'   enable_disable=False
           TITLE    Decky MOD Manager — Cyberpunk 2077
           SUBTITLE Import installs the folder. This game has no separate enable step.
restore ok=True
```
即 §B.10 的 Z1 / Z2 / Z3 / Z5 从 `DEVICE` 变成「条件 PASS、像素 DEVICE」——
设备上取到的名字与字段就是那两串文案的输入。**探针本身的坑**：`/auth/token`
返回的是裸 token 文本、不是 JSON，`json.load` 会 `JSONDecodeError`；照抄
`r88_deck_smoke.py` 的 `(await resp.text()).strip()` 才对。

### 没做到的

- **面板仍没目视**：`docs/ACCEPTANCE.md` §B.10 的 Z1–Z5 里 Z4 仍是 `DEVICE`/`OPEN`，
  其余四项是「条件 PASS / 像素 DEVICE」。最要紧的仍是 Z1（Cyberpunk 上标题该读
  Cyberpunk 2077）：设备上 `status.game.name` 已经是 `Cyberpunk 2077`，但「屏幕上
  确实是那行字」只有真人能确认。
- 音量键（§七 第 3 项）仍需用户关机重置 EC。

---

## 十九、Round 90 — 一个引擎的两处「声明了但没接上」（2026-11-29 03:5x–04:5x UTC+8）

### 起点

Round 89d 部署完之后继续做功能审计，方式是「把 `status()` 里的每个字段问一遍：
它到底是谁写的、谁读的」。问到 `state.quarantine` 和 `capabilities.rollback` 时就问不下去了。

### 缺陷 G：`rollback` 在所有 root_merge 游戏上都是坏的

`registry/games/cyberpunk.json` 的 `capabilities.rollback` 是 `true`，`deckymod/user_games.py`
生成的每个用户自建游戏也是。面板 `HISTORY_LABEL` 无条件显示，`describeTxn()` 对每行都追加
`HIST_RESTORE_HINT`（「A = restore」），点下去调 `rollback` RPC。

而 `RootMergeEngine` 没有覆盖 `_rollback_inner`，继承的是 `FileDropEngine` 那一份，它的三个分支
各读一个 root_merge 从不写的字段：

| 分支 | 读什么 | root_merge 写了什么 | 结果 |
| --- | --- | --- | --- |
| 撤销卸载 | `uninst["quarantine"]`、`uninst["from_path"]` | 只有 `packageId`/`dir`/`files`/`restored` | `KeyError: 'quarantine'` → `E_UNKNOWN` |
| 撤销升级 | `MOD_INSTALLED.replaced_old` | 只有 `packageId`/`name`/`version`/`dir` | 「nothing to roll back」 |
| 撤销 handover | `MODS_HANDOVER.quarantine/from_path/moved` | 继承，字段齐全 | **唯一能用的** |

真机探针（`.decky-probe/_r90_probe.py` / `_r90_probe2.py`，用 `MultiRootTree` 合成树）复现：

```
ROLLBACK ok=False code=E_UNKNOWN detail=KeyError: 'quarantine'
ROLLBACK ok=False code=E_UNKNOWN detail=nothing to roll back for txn ... (state=COMMITTED)
```

**修法**（`deckymod/root_merge.py`）：
1. 卸载从「删除」改为「park」——`shutil.move(dest, <quarantine>/<txn>/<target>)`，journal 记
   `quarantine` 与 `parked` 列表。这是能回滚的前提：没删掉才有东西可放回。
2. 重写 `_rollback_inner`，按本引擎自己的记录形状分派到 `_undo_uninstall` / `_undo_install`；
   **含 `MODS_HANDOVER` 的事务一律 `super()._rollback_inner(txn)` 委托基类**（第一版忘了委托，
   `tests/test_handover_multiroot.py` 的回滚用例立刻红）。
3. `_undo_install` 写 `MOD_ROLLBACK_RESTORED` 时必须带 `unmanaged=True`：不带的话
   `deckymod/journal.py` 会把包重新塞回 managed 表，面板上会列出文件已经不存在的 mod。
4. Round 90 之前的旧卸载记录没有 `parked`，`_undo_uninstall` 要明确回答
   「this uninstall cannot be undone: its files were deleted, not parked」，
   而不是抛一个 `KeyError` 让人猜。

### 缺陷 H（会删用户数据）：`backup/` 被判定为孤儿

`deckymod/root_merge.py` 的 install 在覆盖用户已有文件之前，把它们 `shutil.copy2` 到
`<quarantine>/backup/<原始相对路径>`。`backup` 是**固定文件夹名**，不是 txn id。

`deckymod/quarantine.py:survey()` 的分类规则是「journal 里有这个名字吗」：
有 → `restorable`，没有 → `orphan`。`backup` 永远不会出现在 journal 里，所以它是 `orphan`。
而 `_reclaimable()` 允许删的正是 `orphan`；面板 `doReclaim()` 筛的也是
`state === "orphan" && bytes > 0`。探针（`.decky-probe/_r90_probe3.py`）复现到底：

```
SURVEY dirs=1 restorable=0 orphans=1
   entry name='backup' state='orphan' children=1
RECLAIM ok=True removed=['backup']
backup dir still exists: False
!!! THE BACKUP WITH THE USER'S ORIGINAL BYTES IS GONE
```

**设备上此刻没有数据损失**（Stardew 的 48 个 quarantine 目录里没有 `backup`；Cyberpunk 从没装过
mod），但只要在 Cyberpunk 上装过一个会替换既有 `.archive` 的 mod，`backup/` 就会出现，
然后面板会主动提议删掉它。

**修法**：
1. `quarantine.py` 新增第四种状态 `HELD`——「已知、有名、永远不该被回收」。它不是 `unknown`
   （我们精确知道它是什么），所以面板可以对它**保持沉默**而不是提问。
2. 由引擎声明：`HELD_QUARANTINE_NAMES`（`Engine` 为 `()`，`RootMergeEngine` 为 `(BACKUP_DIR,)`），
   经 `_quarantine_cfg()` 传进 `survey()`。
3. **`held` 的判定必须排在 journal 查询之前**——「journal 优先」正是产生这个 bug 的顺序。
4. `_reclaimable()` 仍然只认 `ORPHAN`，没有放宽。这是整个 reclaim 的安全论据，不能因为
   加了一档就把它变成「除了 restorable 都能删」。
5. `BACKUP_DIR` 提成常量，`"backup"` 字面量从 4 处路径用法降到 3 处（全是 journal 字段名）。

### 两处缺陷的共同点

`RootMergeEngine` 复用了 `FileDropEngine` 的相邻代码路径，却写不出对方预期的 journal 形状。
Round 86 加 `SUPPORTS_*` 标志时只审了 `install`/`inspect`/`archive_mods` 三个，
`rollback` 与 quarantine 审计从来没被一起审过。**已写进 §八 教训。**

### 验证

```
python -m compileall -q deckymod main.py   → COMPILE=0
python .decky-probe/run_tests.py           → Ran 1077 tests in 23.890s   OK (skipped=16)
tsc --noEmit                               → exit 0
rollup -c                                  → exit 0（dist/index.js 251923 B，与 Round 89d 相同）
validate_i18n.py                           → USED_KEYS 344、两字典对齐、DATA_KEYS 11
validate_p0.py                             → ALL_STATIC_CHECKS True
validate_api_arity.py                      → BAD 0
CRLF_FILES                                 → []
```

新增 `tests/test_rollback_ownership.py`（21 用例）：撤销卸载（文件回原位、包重新 managed、
parking 树不残留、二次回滚被拒、冲突不覆盖、旧记录说明原因）、撤销安装（文件消失、
离开 managed 表、被替换的用户文件回来）、`backup/` 永不被提供回收（`status()` 报 held 不报 orphan、
面板筛选得空、`reclaim_quarantine(["backup"])` 被拒、原字节仍在、卸载仍能从它还原、
held 优先于 journal）、file_drop 的 orphan 桶未受影响、覆盖版 `_rollback_inner` 仍保留
`_gate("rollback")` / `_check_not_running()` / handover 委托。

**变异验证：7 个变异全部被抓住**（`.decky-probe/r90_mutate.py`，副本在 `C:\ai\SD\b` 与
`C:\ai\SD\m01`…`m07` 这种短路径下，基线先自证全绿）：

| 改坏什么 | 谁抓到 |
| --- | --- |
| `held` 判定移回 journal 之后 | `test_held_wins_even_if_a_journal_somehow_names_it` |
| `reclaim()` 重新接受 `held` | `test_reclaim_refuses_it_even_when_asked_directly` 等 2 个 |
| `root_merge` 不再声明备份目录 | 5 个用例 |
| `_undo_install` 的 `unmanaged=True` 去掉 | `test_the_package_leaves_the_managed_table` |
| 清空 parking 树的循环去掉 | `test_the_parking_folder_does_not_outlive_the_rollback` |
| handover 不再委托基类 | `test_a_handover_transaction_is_delegated_not_reimplemented` 等 2 个 |
| 卸载改回 `os.remove` | 4 个用例 |

### 没做到的

- **面板仍未目视**：`docs/ACCEPTANCE.md` §B.11 的 Z1–Z5 全 `DEVICE`。held 在前端是「沉默」
  （只筛 orphan），沉默对不对只有真人看一眼才知道。
- **未部署、未提交**。
- **旧卸载记录不可回滚**是设计选择（文件真的已经删了），不是遗漏；`tests` 里有一条用例
  把这句话钉在 detail 文案上。

### 部署与真机验证（2026-11-29 04:49–04:52 UTC+8）

只改后端四个模块 + 一个前端注释，产物字节数不变，所以**不重新打包 tgz**，直接
`scp` 四个 `.py` 进 `py_modules/deckymod/`：

| 文件 | 设备与本地 sha256 |
| --- | --- |
| `quarantine.py` | `2243e852…efe6e3c` |
| `smapi.py` | `fea811fb…17b50e56` |
| `root_merge.py` | `3f476977…184555d4` |
| `engine.py` | `e00546c2…a8c754f9` |

四个全对。备份 `~/DeckyModManager-Archive/backups/deckymod-before-r90`。
重载后 `plugin_loader.service` active，日志 `2026-11-28T20:50:18Z [info] Decky MOD Manager
loaded (Stardew Valley / SMAPI (detect-only))` + `plugin loaded`，无 traceback。

`.decky-probe/r90_deck_verify.py` 真机 21 项 20 PASS（见 `docs/ACCEPTANCE.md` §B.11）。
唯一 FAIL 是探针自己的错：从 `list_games` 每行读 `active`，那个字段不存在。

**这个错还留下一个副作用，值得单独记一笔**：`finally` 里「切回原来的游戏」依赖那个变量，
变量为空就跳过了，于是设备停在 Cyberpunk 上。发现时已手工切回星露谷。
**教训：清理路径不能依赖主流程算出来的变量——它恰恰在主流程出错时才最需要工作。**

设备清理：探针造的 `.decky-quarantine/`（含 `backup/`）、`journal/cyberpunk.jsonl`、
空 `mods/` 全部删除（Cyberpunk 在本轮之前这三样都不存在），`mods/` 已重建为空目录。
星露谷未受影响（`Mods/` 28 项、quarantine 48 个 txn）。

---

## 二十、Round 91 — 把「写了什么」和「按什么形状读」变成一条能检查的规则（2026-11-29 04:55–05:0x UTC+8）

### 起点

Round 86 到 Round 90 一共修了六个真缺陷，形状完全一样：**一边写了一条记录，
另一边读一个从来没写进去的字段**。

| 轮次 | 写的一方 | 读的一方 | 症状 |
| --- | --- | --- | --- |
| 86 | `RootMergeEngine._install_inner` 3 个形参 | 基类 `install` 转发 4 个 | `TypeError` → `E_UNKNOWN` |
| 86 | 描述符声明 `path_map` | `PARSERS` 里没有 | `no manifest parser named 'path_map'` |
| 90 | root_merge 的 `MOD_UNINSTALLED` 无 `quarantine` | `_rollback_inner` 下标取它 | `KeyError: 'quarantine'` |
| 90 | root_merge 的 `MOD_INSTALLED` 无 `replaced_old` | upgrade 分支要找它 | `nothing to roll back` |
| 90 | `backup/` 是固定名 | 审计只认 txn id | 被标成 orphan，Reclaim 删掉 |
| 90 | `MOD_ROLLBACK_RESTORED` 无 `unmanaged` | `journal.installed()` 据它决定是否收养 | 文件没了但 mod 还在列表 |

Round 86 修了**签名**那一半（`_install_inner` 元数一致性 + `SUPPORTS_*` 标志）。
**数据那一半一直没有守卫。**

### 做了什么

新建 `tests/test_journal_contract.py`（5 个用例）。它从源码里把两边都算出来：

- `keys_written_per_event(rel, cls)`：AST 扫这个类里所有 `journal.record("EVENT", ...)`，
  收集每个事件带哪些关键字字段。
- `keys_read_per_event(rel, cls)`：AST 扫这个类里所有 undo 路径
  （`_rollback_inner` / `_undo_uninstall` / `_undo_install`），把 `uninst["x"]` /
  `inst.get("x")` / `hand.get("x")` 收集成「哪个事件缺哪个字段」。
- 五个用例：两边都非空（防扫描坏掉静默通过）、**读的字段必须在同一个事件上写过**、
  undo 分支的事件必须真被这个类写过、没有引擎继承别人的 undo 路径、
  root_merge 对 handover 的委托还在。

### 这一轮抓到的第七个同类缺陷

测试写完第一次跑，`RootMergeEngine` 就红了：

```
MOD_UNINSTALLED: undo reads ['version'] but that event only carries
['dir', 'files', 'packageId', 'parked', 'quarantine', 'restored']
```

`_undo_uninstall` 用 `uninst.get("version")` 重建被恢复的那一行，而卸载记录从来没写过
`version`。后果不是崩溃——`MOD_ROLLBACK_RESTORED` 照样落盘、包照样回列表，
**所以之前 21 个行为测试全部通过**——而是版本号变成 `"unknown"`。
即：一个装的是 1.0.0 的 mod，卸了再回滚，面板上会显示「unknown」。

修法：卸载记录补 `name` 与 `version`（取自 `journal.installed()` 里那一行），
`_undo_uninstall` 改成读它们并兜底 `"unknown"`。

### 一个被我自己加压的测试

第一版是按**类**比的（「这个类写过的所有字段」vs「这个类读过的所有字段」）。
拿 `file_drop` 的 `MOD_UNINSTALLED` 去掉 `quarantine` 做变异测试——**活了下来**，
因为同一个类的 `MODS_HANDOVER` 也写了一个叫 `quarantine` 的字段。并集分不清
「哪个字段在哪个事件上」，而「字段在错的事件上」正是这批缺陷的定义。

改为按事件比（变量名 `uninst`/`inst`/`hand` → 事件名），同一个变异立刻被抓住。
**这是第二次遇到「测试太弱」和「等价变异」长得一样**：判断依据不是它活没活下来，
而是这个变异改坏的性质是否真有测试在表达。

### 变异验证（4 个，全抓）

| 改坏什么 | 谁抓到 |
| --- | --- |
| root_merge 的 `MOD_UNINSTALLED` 去掉 `parked` | 合约测试（per-event） |
| root_merge 的 `MOD_UNINSTALLED` 去掉 `version` | 合约测试 + 行为测试（两条独立的路） |
| file_drop 的 `MOD_UNINSTALLED` 去掉 `quarantine` | 合约测试（per-event 版本） |
| `RootMergeEngine` 不再定义 `_rollback_inner` | 「没有引擎继承别人的 undo 路径」+「委托还在」 |

### 验证

```
1083 用例全绿（skipped=16）
python -m compileall -q deckymod main.py  → 0
tsc --noEmit                              → 0
rollup -c                                 → 0，dist/index.js 251923 B（未变）
validate_i18n.py   → USED_BUT_MISSING_* 空、DATA_KEYS 11 全在、EMPTY_* 空
validate_p0.py     → ALL_STATIC_CHECKS True
validate_api_arity.py → BAD 0
```

### 没做到的

- **像素**：与 §B.7 / §B.9 / §B.10 / §B.11 同一个原因，需要真人按 `...`。
- 合约测试只能看见「字段不存在」，看不见「字段存在但值是错的」。后一半靠
  `test_rollback_ownership.py` 的行为用例，两边不重叠。
- 三个引擎现在各自重写 `_rollback_inner`，**重复本身没有被消除**。这一轮只是把
  「重写时必须写全字段」变成可检查的，没有去合并它们——合并要动的是能回滚什么、
  什么算冲突，那是另一轮的事。

### 部署与真机验证（2026-11-29 05:05–05:06 UTC+8）

只改 `deckymod/root_merge.py` 一个生产文件，产物字节数不变（`dist/index.js` 仍 251923 B），
所以**没有重新打包 tgz**，直接传那一个文件。

- 本地 sha256 `3752baae09913861ef8eb49a60a10b97fb5578377297a21daf6e9d39e3b74d79`（56005 B），
  设备原为 Round 90 的 `3f476977ab5a30309d3cd2e2d44342e6074fce8071150a59d3165db0184555d4`。
- 备份 `~/DeckyModManager-Archive/backups/deckymod-before-r91/`。
- `scp` 到 `/tmp/root_merge_r91.py` → `sudo cp` 进 `~/homebrew/plugins/decky-mod-manager/py_modules/deckymod/root_merge.py`
  → 远端 sha256 与本地一致。
- 重载后 2 秒内 `plugin loaded`，`plugin_loader.service` active，日志
  `2026-11-28T21:05:06Z [info] no migrations for schema 0.1.0-mvp` +
  `Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))` + `plugin loaded`。
  日志里另有 2 处 `Traceback`，**已核为历史**（`2026-11-16T10:11:19Z ValueError: invalid literal for int()`、
  `2026-11-20T15:38:03Z ModError: E_CAPABILITY_DISABLED`），非本轮产生。

真机验证 `.decky-probe/r91_deck_verify.py`，7 项全 PASS（值层：`status()` 报回的
`version` 从 `9.9.9` 经过装-卸-回滚之后仍是 `9.9.9`，名字也还在）。原始输出见
[ACCEPTANCE.md](ACCEPTANCE.md) §B.12。

探针自己踩到的两个坑，值得记：

- **Deck 上是 Python 3.14**，`asyncio.get_event_loop()` 抛
  `RuntimeError: There is no current event loop in thread 'MainThread'`，必须 `asyncio.run()`。
- **`switch_game` 收描述符 id 字符串**（`"cyberpunk"` / `"stardew"`），不是 appid。
  传 `1091500` 得到 `E_CAPABILITY_DISABLED` + `detail "unknown game id: 1091500"`。
  这和 Round 90 那个「从 `list_games` 读 `active`」是同一族：**探针假设了 RPC 的参数形状**。

另一个仍然有效的 SSH 坑：`ssh deck@host "PL=~/homebrew/..."` 里的 `~` 会被**本地**
shell 展开成 `C:/Users/cheng/homebrew/...`，报 `No such file or directory`。远端命令要
整段用单引号包住，内部写 `PL="$HOME/homebrew/..."`。


---

## 二十一、Round 92 — 引擎一直在回答一个没人能问的问题（2026-11-29 05:1x–05:2x UTC+8）

### 起点

Round 91 把「引擎写了什么」和「undo 按什么读」变成了可检查的规则（journal 事件层）。
Round 92 问同一个问题往外一层：**RPC 边界**——引擎在 `status()` 里给每一行写什么，
`src/types.ts` 声明这一行能有什么。这两者此前从无对比。

### 发现

`root_merge` 从 Round 87 起就算 `present`（「这个安装放下的文件还在不在盘上」）。
设备探针 `.decky-probe/r92_deck_probe.py`（8/8 PASS）证明后端一直是对的：

```
row reports present=True while files exist     PASS  True
row carries files=2                            PASS  2
files deleted outside the plugin               PASS  2
the mod is still listed after its files vanish PASS  listed
row now reports present=False                  PASS  False
row still claims files=2 (what it placed)      PASS  2
```

但 `ModListEntry` 从没声明 `present`，所以**面板里没有任何代码能读它**。文件夹被
Steam「验证游戏文件完整性」或手动清理删掉的 mod，照样渲染成「已安装、健康」。

审计出的完整缺口：两个引擎的行字段并集里 **8 个未声明**——`badges`、
`dependency_minimums`、`enabled`、`files`、`installed_at`、`packageId`、`present`、`txn`。

### 改了什么

| 文件 | 改动 |
| --- | --- |
| `src/types.ts` | `ModListEntry` 补 8 个字段。`present` 的注释写明「absent ≠ false，面板不得对 absent 报警」——`file_drop` 的行根本不带这个字段 |
| `src/index.tsx` | `openModList` 在 parked 徽标之后加 `if (m.present === false) notes.push(t("MODLIST_BADGE_GONE"));`。**严格相等是有意的**：写成 `if (!m.present)` 会让 28 个健康的 Stardew mod 全部报缺失 |
| `src/i18n/{en,zh-CN}.json` | `MODLIST_BADGE_GONE` = "files missing" / "文件已丢失"，插在 `MODLIST_BADGE_DISABLED` 之后。448 → **449** |
| `tests/test_rpc_row_contract.py`（新） | 10 例，用 `ast` 读字面量 dict 而不是跑引擎——问的是声明的形状，不是某一次安装 |

### 审计脚本自身的两次翻车（都记进 §八 教训）

1. **作用域太宽**：第一版把模块里所有含 `dir`/`packageId` 的 dict 都算成 mod 行，报出
   42 个「写出」字段（混进 `inspect` 的 `ModMeta`：`entry_count`/`install_relpath`/
   `strip_single_root`/`supportedVersions`…）。必须用「函数名 + 只有那一行 dict 才有的
   键」双限定（`("deckymod/root_merge.py","status","packageId")`、
   `("deckymod/manifest.py","scan_installed_mods","dir")`）后才得到真实的 9 与 15。
2. **`assertRegex` 默认不是多行**：`assertRegex(block, r"^\s{2}present\?:")` 里 `^` 只匹配
   整个字符串开头，断言必红。改成 `assertIn("\n  present?: boolean;", block)`——精确子串
   反而更能说明规则。

### 变异验证（`.decky-probe/r92_mutate.py`，4 个形状，零存活）

| 改坏什么 | 谁抓到 |
| --- | --- |
| 从 `src/types.ts` 删 `present` | 3 例 |
| 把 `m.present === false` 改成 `!m.present` | 1 例（`test_the_panel_reads_it_as_strictly_false`） |
| `deckymod/root_merge.py` 停写 `"present"` | 2 例 |
| 从 `ModListEntry` 删 `packageId` | 2 例 |

两个 anchor 首轮报 `SKIP`（`"present": bool(placed) and all(` 命中 0 次；
`  packageId?: string;` 命中 4 次，因为五个 interface 共用这个拼写），改成上下文唯一
切片后命中。**连续第三轮出现「harness 报 SKIP 而不是 SURVIVED」——SKIP 不是通过。**

### 验证

`Ran 1093 tests in 22.372s` / `OK (skipped=16)`；`tsc --noEmit` → 0；`rollup -c` → 0，
`dist/index.js` **252707 B**（251923 → +784）、`dist/index.js.map` 291879 B；
`validate_i18n.py` → `EN_KEYS 449 / ZH_KEYS 449`、parity 空、`ERROR_CODES 52`、
`USED_KEYS 345`、`DATA_KEYS 11`、无 missing/empty；`validate_p0.py` →
`ALL_STATIC_CHECKS True`、`STRICT_LOOSENERS []`；`validate_api_arity.py` → `BAD 0`；
`CRLF_FILES []`；审计复跑 `MISSING: none`。

### 没做到的

- **像素**：那一行小字是否真的出现在面板上、中文是否显示「文件已丢失」、28 个健康
  Stardew mod 是否一个都不误报——三件事都要真人按 `...` 打开 QAM（`docs/ACCEPTANCE.md`
  §B.13 W1–W4）。
- **只审了一个 RPC 形状**：其余 29 个 RPC 的载荷与 TypeScript 类型是否一致没有任何检查。
  同一类缺陷（后端写、类型没声明、面板读不到）在别处仍可能存在，只是这次没有受害证据。
- 8 个新声明字段里有 6 个（`badges`/`dependency_minimums`/`enabled`/`files`/
  `installed_at`/`txn`）只是「被声明了」，**没有任何 UI 读它们**——声明是可读的前提，
  不是可读本身。

### 部署与真机验证（2026-11-29 05:25–05:27 UTC+8）

本轮改前端，`dist/index.js` 从 251923 B 变成 **252707 B**，两个 bundle 都要换；
后端零改动。

- 本地：`dist/index.js` sha256 **`ccfc17b212fc53dcc9ae0e70a492bcfab1a3a2b4db09fb13cb308cba8428bc6f`**、
  `dist/index.js.map` **`b45481bd8876524fd55abe7a137d077cb58c630aa80221ad38f50857c8a41753`**（291879 B）。
- 备份 `~/DeckyModManager-Archive/backups/dist-before-r92`（旧 251923 / 289681）。
- 装好后设备两个 sha256 与本地**完全一致**，`DIST_SIZE 252707`。
- surface：`MODLIST_BADGE_GONE` 5 处（en 值、en 字典、zh 值、zh 字典、`notes.push` 调用各一次）、
  `"files missing"` 1、`"文件已丢失"` 1、守卫 `if (m.present === false)` 在 `dist/index.js:4126`、
  `notes.push(t("MODLIST_BADGE_GONE"))` 在 `:4127`。
- 重载 → `plugin_loader.service` active，日志
  `2026-11-28T21:25:26Z [info] no migrations for schema 0.1.0-mvp` +
  `Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))` + `plugin loaded`，
  **`Traceback` 计数 0**。
- 新 bundle 上复跑 `r92_deck_probe.py` → **8/8 PASS**（值层与部署前的测量一致：
  外部删文件后 `present=False`、`files` 仍 2）。
- 清理：`R92Gone` 空目录已删、`journal/cyberpunk.jsonl` 已删、`mods/` 恢复为空、
  活动游戏 `"active_game": "stardew"`；星露谷 `Mods/` 28 项、`.decky-quarantine/` 48 个
  目录未受影响。`/tmp/index.js*` 与 `/tmp/r92_deck_probe.py` 留在 Deck 的 `/tmp`（重启即清）。

**sudo 的坑**：`ssh ... 'sudo cp ...'` 不带 `-t` 时报
`sudo: a terminal is required to read the password`；要写 `echo 1234 | sudo -S cp ...`。
本会话前面几轮都是这么做的，这次漏了，多绕一轮。

---

## 二十二、Round 93

### 起点

Round 92 审了 `ModListEntry` 一个形状，并留下开放事项第 33 项：其余 RPC
载荷与 TS 类型一致性**没有检查**。这一轮把同一问法推到 `status()` 的三层：
顶层载荷、`state`、以及嵌在里面的 `paths` / `game` / `loader_log`。

### 审计（三个脚本，`.decky-probe/r93_*.py`，只读）

- `r93_status_audit.py` —— 三个引擎 `status()` 的顶层与 `state` 键集 vs
  `StatusData` / `StateInfo`。结果：**两边都干净**，唯一未写的是 `catalog`，
  它由 `main.py:135` 的 `data["catalog"] = Registry().catalog()` 在下标赋值里
  挂上，引擎侧看不到。
- `r93_nested_audit.py` —— `paths` / `game` / `loader_log` 三个嵌套块。
  抓到 **`write_roots`**：`RootMergeEngine.status()` 发它，
  `StatusPaths` 没声明。
- `r93_readaudit.py` —— 反方向：面板读、后端从不写。零命中。
- 另外用真机探针 `r93_ll_probe.py` 读了一次真实 `loader_log`：
  ```json
  {"available": true, "loaded": 23, "content_packs": 4, "skipped": 1,
   "patched": 13, "unknown": 0, "truncated": false}
  ```
  `unknown` 就在里面，而 `LoaderLogData` 没有它。

### 两个方向的缺陷

1. **写得出、读不到**（Round 92 的同构）：`loaderlog.summarize()` 从 Round 40
   起就返回 `unknown` —— 「装了但游戏日志里没有它」的 mod 数。这是整个
   loader-log 块**唯一存在的理由**，而类型没声明，于是面板从来没显示过。
2. **声明了、没人发**：`LoaderLogData` 有 `counts`、`path`，两个从没有任何分支
   发送的字段。`counts` 是 `report` 内部的形状，`path` 只在
   `loaderlog.read_log` 的内部记录里出现，都没进过 `status()`。
3. **加一个漏一个**：`StatusPaths.write_roots`。

### 改了什么

- `src/types.ts` 的 `LoaderLogData`：删 `counts` / `path`，加 `unknown?: number`；
  给 `detail` 补注释说明只有失败分支发它。
- `src/types.ts` 的 `StatusPaths`：加 `write_roots?: string[]`，注释写明
  「另外两个引擎整个省略这个键，而不是发空列表——『这个引擎没有写根』和
  『它一个都没配』是不同的事实」。
- `src/index.tsx` 的 loader-log 行：加 `ll.unknown` 的显示，
  `LOADER_LOG_UNKNOWN` = "{n} not loaded"，**为 0 时不显示**（健康的包不该带
  一行 "0 not loaded"）。
- i18n 449 → **450** 键（`src/i18n/{en,zh-CN}.json`，插在
  `LOADER_LOG_TRUNCATED` 之后；保序 + 写前 roundtrip 断言）。

### 新增测试 `tests/test_status_shape_contract.py`（9 用例）

`_top_and_state(rel, cls)` 用 AST 找 `status()`，取含 `state` 字面键的那个 dict
为载荷、它下面 `k.value == "state"` 的值为 `state`。四个类：

- `TestTheScanFindsRealShapes`（2）—— 每个引擎都得产出 ≥8 个顶层键，四个
  interface 的声明都得 ≥4 个字段。**没有这两条，两个空集比较永远相等。**
- `TestTheStatusPayloadMatchesItsType`（3）—— 顶层、`state`、嵌套块三处都
  `assertEqual(set(), written - declared)`。
- `TestTheLoaderLogTheBackendActuallySends`（4）—— `summarize()` 里确有
  `unknown`、类型里确有 `unknown`、面板确实读 `ll.unknown`、**且类型不得声明
  任何没被发送的字段**（`decl - summary - {"available","reason","detail"}` 必须空）。

### 变异验证 `.decky-probe/r93_mutate.py`（6 个，零存活）

基线 `rc=0 ran=1102 failed=0`（副本放 `C:/ai/SD/b`，各变异 `C:/ai/SD/mNN`，
跑 `.decky-probe/run_tests.py`，`PYTHONPATH` 含副本根与副本 `tests/`）。

| 改坏什么 | 结果 |
|---|---|
| 从 `src/types.ts` 删 `unknown` | caught（1 例） |
| 从 `summarize()` 删 `unknown` | caught（3 例） |
| 面板不再读 `ll.unknown` | caught（1 例） |
| 把 `counts` 加回类型 | caught（1 例） |
| 从 `StatusPaths` 删 `write_roots` | caught（1 例） |
| `status()` 不再发 `loader_log` | caught（4 例） |

### 验证

`Ran 1102 tests in 24.882s` / `OK (skipped=16)`（1093 → 1102，新增 9 例）；
`tsc --noEmit` exit 0；`rollup -c` exit 0，`dist/index.js` **252978 B**
（Round 92 是 252707，+271；sha256
`19c51091e1202914cba8a4bac3ab3c7e27358e8aea38245b39f2ca48bcbe0e6e`）、
`dist/index.js.map` 293434 B（sha256
`8532dc784c4e277bfa158c3a2a78fc5ef2284ada8e875fbe4e8144b28ad000b0`）；
`validate_i18n.py` → `EN_KEYS 450 / ZH_KEYS 450`、parity 空、
`ERROR_CODES 52`、`USED_KEYS 346`、`DATA_KEYS 11`、无 missing/empty；
`validate_p0.py` → `PUBLIC_RPC_COUNT 30`、`ALL_STATIC_CHECKS True`、
`STRICT_LOOSENERS []`；`validate_api_arity.py` → `BAD 0`；`CRLF_FILES []`。

### 没做到的

- **像素仍然没验**。`ll.unknown` 那半行字在真机上看不见，因为打开 QAM 需要
  真人按 `...`（§B.7 末尾记了四条失败路径）。
- **只审了 `status()` 一个 RPC 的三层**。其余 29 个 RPC 的载荷与类型一致性
  仍然没有任何检查——第 33 项只完成了一小半。
- `unknown` 现在只显示数量，点不进去看是哪几个 mod。逐 mod 的
  `load_status` 已经在行里（`MODLIST_BADGE_*`），但从 loader-log 行到那个列表
  没有通道。

### 部署与真机验证（2026-11-29 05:45–05:47 UTC+8）

只改前端（`src/types.ts` / `src/index.tsx` / 两个 i18n 字典），后端零改动，
所以不打包 tgz，只传两个 bundle。

- 设备原为 Round 92 的 `252707` B / `ccfc17b2…`。备份
  `~/DeckyModManager-Archive/backups/dist-before-r93`（252707 / 291879）。
- `scp` 到 `/tmp` → `echo 1234 | sudo -S cp` 进
  `~/homebrew/plugins/decky-mod-manager/dist/`。设备
  `sha256sum` 与本地逐字节一致：`index.js 19c51091e1202914cba8a4bac3ab3c7e27358e8aea38245b39f2ca48bcbe0e6e`
  （252978 B）、`index.js.map 8532dc784c4e277bfa158c3a2a78fc5ef2284ada8e875fbe4e8144b28ad000b0`
  （293434 B）。
- `sudo systemctl restart plugin_loader.service` → `active`，日志
  `2026-11-28T21:45:31Z plugin unloaded` → `no migrations for schema 0.1.0-mvp`
  → `Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))` →
  `plugin loaded`。日志里 `Traceback` 计数 2，均为历史
  （`2026-11-16T10:11:19Z ValueError: invalid literal for int()`、
  `2026-11-20T15:38:03Z ModError: E_CAPABILITY_DISABLED`），不是本轮。
- 产物 surface：`LOADER_LOG_UNKNOWN` 5、`"not loaded"` 5、`未被加载` 1、
  `ll.unknown` 1；`write_roots?` 0（类型声明不进 bundle，符合预期）、
  `counts?: Record` 0（已删）。
- **真机探针 `.decky-probe/r93_deck_ll.py` 10/10 PASS**（经真实 Decky WS，
  走的是面板自己加载的那个插件）：`loader_log` 键集是
  `['available','content_packs','loaded','patched','skipped','truncated','unknown']`
  ——`unknown` 在、`counts` 与 `path` 两个幽灵字段确已消失；
  `unknown = 0` 且类型是 `int`；`paths` 7 键、`game` 4 键、活动游戏仍是
  `Stardew Valley`。

这一步只证明**信封里有这个字段**，不证明屏幕上那半行字长对了——后者仍属
§B.14 的 X1–X4，全部 `DEVICE / OPEN`。

---

## 二十三、Round 94

### 起点

第 33 项留下的问题：Round 92 只审了 `status()` 的 mod 行，Round 93 审了
`status()` 的五层，**其余 RPC 的载荷与 TypeScript 类型之间没有任何检查**。

Round 86–93 的六个真缺陷是同一个形状：一边写记录，另一边读一个从没写进去的
字段。前几轮各修一处，Round 91 把 journal 事件这一层变成规则
（`tests/test_journal_contract.py`），Round 92 把 `status()` 的 mod 行变成规则
（`tests/test_rpc_row_contract.py`），Round 93 把 `status()` 的五层变成规则
（`tests/test_status_shape_contract.py`）。**这一轮把这把尺子推到 30 个 RPC 全体。**

### 审计脚本先写错了三次

`.decky-probe/r94_surface_audit.py`（只读，不进 git）第一版就报出 22 个
「no engine call found」。四个错误一个套一个：

1. **`main.py` 的 RPC 有两种委托写法**——`engine.X(...)` 与
   `self._engine().X(...)`（后者通常在 `_guard(lambda: ...)` 里）。只认前者，
   30 个 RPC 里 22 个看起来什么都不委托。
2. **`callable<[string[], boolean], ...>` 的参数表里有 `]`**，非贪婪的
   `<\[(.*?)\]` 在错误的括号处截断，payload 类型取到空串。改按括号深度扫。
3. **`ok({...})` 不在公开方法里**。每个 op 都是薄壳（`install` →
   `return self._install_inner(...)`），payload 在内层。不跟这一跳，11 个 RPC
   报「no ok(dict)」。加了 `forward_target()`，并在输出里打印实际查过的链路
   （`FileDropEngine.install / FileDropEngine._install_inner`）。
4. **`OpEnvelope` 是联合类型**，不是 interface：
   `export type OpEnvelope = Envelope<ConfirmData | OpResultData>;`。
   只按 `OpResultData` 比，`confirm_key`/`confirm_vars`/`confirm_text`/`plan`/
   `targets` 五个字段在 install/set_enabled/uninstall/handover_mods 上全报
   「类型没有」——**七个假发现**。

修完后：`AUDITED 11   PROBLEMS 4   NOT-AUDITED 12`。

### 四个 PROBLEM 里，只有两个是真的

| RPC | 缺的字段 | 判定 |
|---|---|---|
| `install_loader` | `files`/`installed`/`replaced`/`replaces`/`total_bytes` | **真缺陷**：`src/index.tsx:456` 的 `{ n: String(dd.files ?? 0), pid: ... }` 一直在读 `files`，而 `OpResultData` 没声明它 |
| `handover_mods` | `confirm_key`/`confirm_text`/`confirm_vars`/`log_path`/`plan`/`targets` | **真缺陷**，但根因不同：`src/api.ts:280` 的 wrapper 返回 `Promise<OpEnvelope>`，同一文件 `:315` 的 `callableHandles` 却声明 `Envelope<HandoverData>`，`HandoverData` 只写了成功那一半 |
| `inspect` | `files`/`ignored`/`replaces` | 只有 root_merge 发，面板零读取 → 补声明，不是运行期缺陷 |
| `rollback` | `removed_new`/`restored_from` | `grep -rn "\.restored_from\|\.removed_new" src/` **0 命中** → 补声明，同上 |

**这里有个方法论上的收获**：「后端写了、类型没声明」有两种后果，一种是
「面板读它时读不到」（真缺陷，`dd.files` 就是），另一种是「面板还没想起来读」
（补声明是预防，不是修复）。审计脚本分不出这两者，`grep` 才分得出。

### 改了什么

`src/types.ts`：

- `InspectData` 补 `files?: InspectFile[]`、`replaces?: string[]`、
  `ignored?: Array<[string, string]>`；新增
  `export interface InspectFile { member: string; target: string; bytes: number }`。
  **形状都是读构造点读出来的，不是从调用形式猜的**：我第一次把 `replaces` 写成
  `number`（因为看到 `len(...)`），实际是 `[f["target"] for f in collisions][:50]`；
  `files` 的行也不只是 `{target, bytes}`，而是
  `{"member": raw, "target": target, "bytes": info.file_size}`
  （`deckymod/root_merge.py:306-307`）。
- `ConfirmData` 补 `files?: number`、`total_bytes?: number`、`replaces?: string[]`、
  `ignored?: Array<[string, string]>`、`dependents?: DependentMod[]`。
- `OpResultData` 补 `files?: number`、`installed?: string`、`replaced?: number`、
  `uniqueId?: string`、`dir_name?: string`、`parked?: boolean`、
  `fomod_warnings?: string[]`、`restored_from?: string`、`removed_new?: boolean`、
  `restored_uid?: string`、`expected_uid?: string`、`note?: string`。
- **删掉两个死接口** `HandoverData` 与 `ReclaimData`：它们只描述成功那一半，
  而 `OpEnvelope` 的两半已经覆盖，留着就是第二个真相源。

`src/api.ts`：两行 `callableHandles` 改成与它自己的 wrapper 一致
（`OpEnvelope`），**而不是反过来改 wrapper**——wrapper 返回什么由后端决定。

`src/autoImport.tsx`：`let ins: OpEnvelope;` → `let ins: Envelope<InspectData>;`。
这一处**不是本轮引入的错**，是被新声明照出来的：`inspectZip()` 一直返回
`Envelope<InspectData>`，以前靠结构类型碰巧兼容；`OpResultData` 一旦有了
`files: number`，就与 `InspectData.files: InspectFile[]` 冲突，`tsc` 立刻报
`TS2322: Type 'Envelope<InspectData>' is not assignable to type 'OpEnvelope'`。

### 新测试 `tests/test_rpc_payload_surface.py`（13 例）

扫描器本身也有四个坑，每个都有对应的自检用例：

- `_public_rpcs()` 必须正好是 **30** 个（RPC 数量变了要显式改，不能悄悄漏扫）。
- `_engine_call()` 同时认两种委托写法。
- `_forward_target()` 跟薄壳 hop，否则 11 个 RPC 看起来什么都不发。
- `_ok_keys()` **除了字典字面量，还要收集 `result["x"] = ...` 这种下标追加**
  ——这正是 Round 93 读审踩过的同一个盲区（`main.py:135` 的
  `data["catalog"] = ...`）。
- `_resolve_aliases()` 必须展开 `OpEnvelope` 这个 **type alias**（不是 interface）。
- `_declared()` 按 `|` 取并集。

反向检查（`TestNoTypePromisesWhatNoEngineSends`）的设计是本轮最费劲的一处：
**第一版按 RPC 比，`OpResultData` 被 `rollback` 单独拎出来比，21 个字段全报孤儿。**
改成按 interface 聚合后剩 7 个，逐个 grep 都找到了真生产者：

```
accepted / refused / removed / bytes  <- deckymod/quarantine.py
explain / blocking / movable          <- deckymod/handover.py
ignored / replaces / total_bytes      <- root_merge 的 plan
catalog                               <- main.py:135 的下标赋值
```

这 10 项（连同 `files` 一度被我加进去又删掉——它是引擎真发的，放进去等于自己
豁免自己）进 `FROM_MAIN_OR_MODULES`，并配一条
`test_the_allow_list_names_real_fields` 断言名单里每一项仍被某处声明。

### 变异验证（6 个，零存活）

| 改坏什么 | 抓到它的用例 |
|---|---|
| 从 `OpResultData` 删 `files` | 1 例 |
| 删 `restored_from`+`removed_new` | 2 例 |
| 把成功专属 handle 放回 `Envelope<HandoverData>` | 4 例 |
| 停止跟随薄壳 hop | 2 例 |
| 停止展开 union 别名 | 3 例 |
| 声明一个没人发的字段 | 1 例 |

前两次跑都有 survivor，**两个都不是产品问题**：

- `stop expanding the union alias` 报 `SKIP anchor found 0 times`——我的 anchor
  缩进写成 8 空格，实际是 4 空格（`    return (mm.group(1).strip() if mm else ret)`）。
- `promise a field no engine sends`（`nothing_sends_this`）第一次**真的存活**——
  那时还没有 `TestNoTypePromisesWhatNoEngineSends`，反向方向完全没被检查。
  这不是 anchor 问题，是测试缺口，补完类之后立刻 caught。

### 验证

```
Ran 1115 tests in 24.569s / OK (skipped=16)   ← 1102 → 1115
tsc --noEmit → exit 0
rollup -c    → exit 0
  dist/index.js      252978 B  sha256 19c51091e1202914cba8a4bac3ab3c7e27358e8aea38245b39f2ca48bcbe0e6e
  dist/index.js.map  295265 B  sha256 aea356874a213324f76eab7f15c53ef87524c37cdd264b4554bdf99fc87bd43e
validate_i18n.py      → 450/450、parity 空、ERROR_CODES 52、USED_KEYS 346、DATA_KEYS 11、无 missing/empty
validate_p0.py        → ALL_STATIC_CHECKS True、STRICT_LOOSENERS []、STATUS_WITH_CATALOG True、TYPES_CATALOG_FIELD True
validate_api_arity.py → BAD 0
CRLF_FILES []
```

**`dist/index.js` 与 Round 93 已部署的那份逐字节相同**——本轮改的全是类型声明，
类型不进 bundle。所以设备上不需要重新部署；`.map` 变了只影响调试符号。

### 没做到的

- **像素还是没验**。Round 94 没有新增任何可见文案，所以也没新增目视项；但
  §B.14 X1–X4、§B.13 W1–W4 等一长串仍全是 `DEVICE`，都卡在同一件事上（真人按
  `...` 打开 QAM，CDP 四条路已证走不通，见 §B.7 末尾）。
- **12 个 RPC 的载荷仍未检查**：`archive_mods`/`download_url`/`fetch_dependencies`/
  `gh_download`/`gh_releases`/`gh_search`/`open_mod_page`/`open_search_page`/
  `open_browse_page`/`reclaim_quarantine`/`refresh`。它们的信封在 `main.py` 自己拼
  或用 `envelope.ok` 别名，扫描器跟不进去。其中 `reclaim_quarantine` 的
  `accepted`/`refused`/`removed`/`bytes` 是被 `FROM_MAIN_OR_MODULES` 显式豁免的
  ——**豁免不等于检查过**。
- **补的 17 个字段里 16 个还没有 UI 读**（第 37 项）。补进类型是预防下一个读它
  的人撞墙，不是让信息到得了用户眼前。

---

## 二十四、Round 95（两句话从未说出本意）

### 起点

HEAD = `8827dc9`（Round 94 已提交已推送，产物与 Round 93 逐字节相同，设备无需重部署）。
这一轮不在 plan 里，是在做别的时候顺手问了一句「`t()` 传的变量和字典里的花括号
对得上吗」。

### 两个缺陷，都是静默的

**一、`INBOX_SUB` 的字典写 `{path}`，调用点传 `roots`。**
`format()` 只替换模板里出现的名字，对不上的变量静默留空——弹窗读作
「Inbox: 」加一行空白。设备上 inbox 与 downloads 两个根、十二个归档，
那一行本该把它们逐条列出来。两个字典都已改成 `Looking in:\n{roots}` /
`正在查找：\n{roots}`。

**二、`src/index.tsx:1094` 是 `t("STATUS_FAILED", "Failed")`，没有第三个参数。**
`STATUS_FAILED` 是 `"Failed: {msg}"`；`format(template, undefined)` 直接返回模板，
所以失败行显示 `Failed: {msg}`——连花括号。改成 `t("ERR_TITLE")`（无占位符）。
另两处调用都传了 `{ msg }`。

### 为什么三轮都没被抓到

- `tsc` 连接不了「字典里的花括号」与「两个参数之后的对象」；
- `validate_i18n.py` 只查键是否存在、两字典键集是否相同、值是否为空，**从不比较
  值里的花括号与调用点的对象**；
- 而 `grep INBOX_SUB` 会命中第二参数里的 `{roots}`，看上去完全正常——但字典里
  有这个键时，fallback 永不生效。

### 改了什么

| 文件 | 改动 |
| --- | --- |
| `src/i18n/en.json` | `INBOX_SUB` 的 `{path}` → `{roots}`（文案同时改为 `Looking in:`） |
| `src/i18n/zh-CN.json` | 同上，中文改为「正在查找：」 |
| `src/index.tsx:1094` | `t("STATUS_FAILED", "Failed")` → `t("ERR_TITLE")` |
| `tests/test_i18n_placeholders.py` | 新建，9 例 |

### 三层守护

1. **跨语言**：每个键的 en/zh 占位符集合必须相同。
2. **跨边界**：每个 `t("KEY", ...)` 调用点必须绑定该键文本要求的每个变量
   （两种写法都认：`name: value` 与 ES2015 简写 `{ name }`）。
3. **自检**：扫描器必须真的找到东西——实测 420 个调用点、60+ 带花括号的键、
   两字典各 450 条。

外加两个命名回归（`INBOX_SUB`、`STATUS_FAILED`）：只写通用规则的测试可以被
「把规则放宽」满足，真正发生过的两次事故各留一条。

孤儿键检查改用**负判据**（键名除字典外在 `src`/`deckymod`/`registry`/`main.py`
全域都搜不到才算死键）。第一版按字面 `t("KEY")` 数报了 28 个假孤儿，
`CONFIRM_*`/`LIMIT_*`/`CP_LIMIT_*`/`USER_LIMIT_*`/`HIST_*` 全部来自运行时拼接
——**这是第三次用同一个错误判据**（Round 85 学过）。

### 变异 5 个

| 改坏什么 | 结果 |
| --- | --- |
| 英文文本改回 `{path}` | caught（3 例） |
| 中文文本改回 `{path}` | caught（2 例） |
| 调用点改回传 `path` | caught（2 例）——**首轮存活** |
| `STATUS_FAILED` 不带变量渲染 | caught（2 例） |
| 破坏调用点扫描器 | caught（1 例） |

**首轮 survivor 是真漏洞**：`_supplies()` 在原始参数字符串里搜 `\bpath\s*:`，
而第二参数（英文 fallback）里就写着 `{roots}`，于是「改回 `{ path: ... }`」
被误判为提供了 `roots`。加 `_strip_literals()` 后抓住。**成因与缺陷一是同一个：
第二参数的内容冒充了第一参数的契约。**

### 验证

```
Ran 1124 tests in 27.089s / OK (skipped=16)      (1115 -> 1124)
tsc --noEmit -> exit 0
rollup -c    -> exit 0
  dist/index.js      252974 B  sha256 b2fb6b9e...eb9232a2   (252978 -> -4)
  dist/index.js.map  295249 B  sha256 067d350a...24818b7d
validate_i18n.py      -> 450/450, parities empty, ERROR_CODES 52
validate_p0.py        -> ALL_STATIC_CHECKS True
validate_api_arity.py -> BAD 0
CRLF_FILES []
```

产物核验：`Looking in:\n{roots}\n...` 出现 2 次、`正在查找：\n{roots}\n...` 1 次、
`Inbox: {path}` / `导入目录：{path}` **0 次**。少 4 字节正是旧串更短、
且在产物里内联了两份。

### 没做到的

- **像素**。两处都会出现在需要用户主动打开的弹窗里（inbox 列表、最后结果行），
  一项都没在屏幕上见过，§B.16 Z1–Z4 全 `DEVICE`。
- **守卫只管占位符**，不管语法、长度、语气。一个不含花括号的句子仍然可以整句错。
- **只覆盖 `t()`**。`errorText()`/`categoryText()`/`reasonText()` 是拼键名，
  它们今天恰好不收变量，所以这条检查管不到它们——将来若收了，要一起扩。

### 部署与真机验证（2026-11-29 06:25–06:27 UTC+8）

两个 bundle 已传，设备与本地 sha256 逐字节一致：

```
dist/index.js      252974 B  b2fb6b9e...eb9232a2
dist/index.js.map  295249 B  067d350a...24818b7d
```

备份 `~/DeckyModManager-Archive/backups/dist-before-r95`（252978 / 293434）。
重载后 `plugin_loader.service` active，日志尾部：

```
2026-11-28T22:25:45Z [info] no migrations for schema 0.1.0-mvp
2026-11-28T22:25:45Z [info] Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))
2026-11-28T22:25:45Z plugin loaded
```

新尾部零 traceback。

**surface 核查（含一条差点被我当成失败的）**：

| 串 | 设备上次数 |
| --- | --- |
| `Inbox: {path}` | **0** |
| `导入目录：{path}` | **0** |
| `Looking in:` | 2（字典 + 调用点的 fallback） |
| `正在查找：` | 1 |
| `"STATUS_FAILED", "Failed"` | **0** |
| `t("ERR_TITLE")` | 2 |

`Failed: {msg}` 仍有 **3** 次，全部正确：两处是**传了** `{ msg: ... }` 的调用点，
一处是字典条目本身。**靠打印每处前后 45 个字符确认，不是靠计数**——
`grep -c` 会把「合法使用」和「坏调用」算成同一个数。

**Z1 的数据侧证据**：我打不开弹窗，但弹窗渲染的是 `list_inbox` 的返回，
所以「有没有东西可列」是可以回答的：

```
ROOTS: 2
  inbox      exists=True  /home/deck/homebrew/data/decky-mod-manager/data/inbox
  downloads  exists=True  /home/deck/Downloads
ITEMS: 13
MORE_THAN_ONE_ROOT True
EVERY_ROOT_HAS_A_PATH True
```

`{roots}` 有两条真实的行可渲染。**一个根会让这次修复在这台设备上等于没做。**

**探针自己又踩两个坑，都与本轮主题同族（读了一个 RPC 不用的字段名）**：
`list_inbox` 返回的是 `items` 不是 `files`——第一版打印 `ARCHIVES: 0`，而
`ls` 数出 inbox 12 个、Downloads 1 个；以及 aiohttp 要 `ws.send_str(...)` 与
`(await ws.receive()).data`，`ws.send` 不存在、`json.loads(WSMessage)` 抛 TypeError。

清理：`/tmp/r95_deck.py`、`/tmp/index.js`、`/tmp/index.js.map` 已删；inbox 仍 12 个
归档；插件数据目录未动。

---

## 二十五、Round 96：`main.py` 自己拼的 11 个信封

### 起点

Round 94 的尺子覆盖了 18 个「委托给引擎」的 RPC。剩下 12 个被显式列在
`NOT_FROM_AN_ENGINE` 里——**列名不是检查**。这一轮把那 11 个（`refresh` 转调
`status`，payload 已由后者覆盖）也量了。

### 为什么它们跳过了

payload 不出自 `engine.X()`：来自模块函数（`deckymod/auto_import.py`、
`deckymod/deps.py`、`deckymod/file_drop.py`）、`main.py` 内联的 `ok({...})`，
或者两者在不同分支。写一个只看 `engine.` 调用的扫描器，它们必然是空的。

### 结果：11 个里 3 个错，且是同一个错

```
download_url       OpEnvelope   keys=9   missing=['downloaded','inspect','install_allowed','mod','source']
gh_download        OpEnvelope   keys=9   missing=同上
fetch_dependencies OpEnvelope   keys=16  missing=['asset','attempted','deps','detail','fetchable',
                                                 'install_allowed','reason','still_missing',
                                                 'total','warnings']
```

三个都声明 `ConfirmData | OpResultData`，**都不返回这两种形状**：

* `deckymod/auto_import.py:113 download_and_import` 发 `phase="inspect"`
  （`install_allowed:false`、`source`、`downloaded`、`mod`、`inspect`、`note`）
  与 `phase="confirm"`（`confirm_text`、`plan`、`downloaded`、`note`——
  **没有 `targets`，也没有 `plan.confirm_key`**），只有第三阶段转发
  `engine.install()` 才是真的 `OpResultData`。
* `deckymod/deps.py:376 run` 发 `phase="installed"` + `deps`（每行来自 `:478`
  的 `uniqueId/installed/reason/repo/asset/detail/round`）+ `installed`/
  `attempted`/`rounds`/`max_rounds`；`:435` 的 `base` 带 `deps`/`fetchable`/
  `total`/`install_allowed`，`:450` 追加 `warnings`，`:560` 追加
  `still_missing` 与 `note`。

### 为什么没人发现

**两件事叠在一起**：

1. 声明被 `as Promise<Envelope<...>>` 压住。那个 cast 是编译器唯一能反对的地方，
   而 cast 的全部作用就是让它别反对。
2. `gh_download` 与 `download_url` **在 `src/` 里零调用点**。没有调用点就没有
   运行时路径，没有运行时路径就没有人报错。

`fetch_dependencies` 有调用点（`src/depsFlow.tsx`），但它自己声明了一份本地
`DepPlanRow`/`DepPlanData`，于是两侧各自漂移、彼此不校验。

### 一处真的类型冲突

`deps.run` 的 `installed` 是**数量**（`len(installed_deps)`），
`OpResultData.installed` 是**包 id 字符串**。把三个 wrapper 的类型说实话之后，
`tsc` 立刻反对：

```
src/depsFlow.tsx(131,9): error TS2322: Type 'DepPlanData' is not assignable to
  type 'OpEnvelope'... Types of property 'installed' are incompatible.
  Type 'number | undefined' is not assignable to type 'string | undefined'.
```

两个不同的事实用了同一个名字。合并它们会让其中一个变成谎话，所以分成两个
interface，并加一条只针对这件事的断言。

### 改了什么

`src/types.ts` 新增三个接口：

* `DownloadFlowData`——`phase`/`install_allowed`/`source`/`downloaded`/`mod`/
  `inspect`/`confirm_text`/`plan`/`note`。
* `DepRow`——`uniqueId`/`name`/`nexusID`/`repo`/`resolvable`/`candidates`/
  `reason`/`installed`(boolean)/`detail`/`asset`/`round`。
* `DepResultData`——`phase`/`deps`/`fetchable`/`total`/`install_allowed`/
  `confirm_text`/`warnings`/`attempted`/`installed`(**number**)/`rounds`/
  `max_rounds`/`still_missing`/`note`。

`src/api.ts` 三个 wrapper 改 `invoke<ConfirmData | OpResultData | DownloadFlowData>`
（`fetch_dependencies` 用 `DepResultData`），`callableHandles` 三行同步——**两处
必须一致，否则它们可以各自漂移**。

`src/depsFlow.tsx` 删掉本地的两个接口，改 `type DepPlanRow = DepRow;` /
`type DepPlanData = DepResultData;`；`const list = d.list || d.deps || []` 改
`const list: DepRow[] = d.deps || []`——**后端从不发 `list`，那一半是猜的**。

### 测试：`tests/test_rpc_payload_surface.py` 的四处加固 + 一个新类

Round 94 的三个扫描器对单行接口有同一个隐藏缺陷，只是那些 RPC 当时被跳过，
所以从没暴露：

* `export interface X \{(.*?)\n\}` 只匹配多行接口体。`BrowsePageData`、
  `SearchParamData`、`ArchiveModRoot` 都是单行——**6 个假 GAP**。改成花括号配对。
* `invoke<T>("name")` 与 `callableHandles` 两种写法，只读后者会让三个只有前者的
  RPC 报「没有类型」。改为两边都读，**并且必须一致**。
* `_declared` 的深浅分离。`deep=True` 跟随嵌套接口（"写了没声明"方向需要：
  `archive_mods` 的 `manifest`/`version` 在 `ArchiveModRoot` 里）；`deep=False`
  是反向需要的（深查会把 `ConfirmData` 记上 `plan` 与 `mod` 背后的所有字段，
  让停发字段藏进同名嵌套声明）。
* `(\w+)\??\s*:` 会把注释散文当字段（`ConfirmData` 抽出 `'94'`、`core_first`、
  `free_w1`）。加 `_strip_comments`。缩进锚点也不行——`OpResultData` 跨八十行、
  `BrowsePageData` 一行，缩进法对后者返回空集，所以改成深度跟踪。

新类 `TestTheElevenMainAssembledEnvelopes`（4 例）+ `TestTheRulerItself`（3 例）。

### 变异：第一轮 7 个里 4 个存活，全是真缺口

```
SURVIVED claim the download flow is an OpEnvelope      src/api.ts
SURVIVED claim the dependency flow is an OpEnvelope    src/api.ts
SURVIVED stop reading subscript appends                tests/...
SURVIVED lose one main-assembled rpc                   tests/...
```

两条 `src/api.ts` 的存活说明：我把「读者偏好 callable 表」写进了扫描器，于是
改 `invoke<T>` 那一半永远不会被看见。补 `TestTheRulerItself.
test_each_rpc_declares_the_same_type_in_both_places` 之后立刻 caught。

`stop reading subscript appends` 的存活更直接：`_payload_keys` 支持第三写法
（`data["catalog"] = ...`），但**本轮没有任何用例问过这件事**。补
`test_the_scan_reads_subscript_appends`（构造一个合成 AST 函数）后 caught。

`lose one main-assembled rpc` 的存活说明表本身没有守护——删一行就少量一个 RPC，
而所有断言只会变得更宽松。补 `test_the_table_names_all_eleven`（同时钉住 11 这个
数和每个名字）后 caught。

修完 7 个全抓：

```
caught claim the download flow is an OpEnvelope      FAILED (failures=1)
caught claim the dependency flow is an OpEnvelope    FAILED (failures=1)
caught let the dependency count be a package id      FAILED (failures=1)
caught stop reading subscript appends               FAILED (failures=1)
caught lose one main-assembled rpc                  FAILED (failures=1)
caught stop following nested interfaces             FAILED (failures=1)
caught stop reading inline object payloads          FAILED (failures=1)
SURVIVORS: []
```

### 验证

```
Ran 1131 tests in 28.004s
OK (skipped=16)

tsc --noEmit        exit 0
rollup -c           exit 0
dist/index.js       252954 B  ee0f9b1b0c77cb07ea8b68478c950543d2c1cf5ca274ee2789b53df047a0e9f4
dist/index.js.map   299277 B

validate_i18n.py    450 / 450, 无 missing
validate_p0.py      PUBLIC_RPC_COUNT 30, ALL_STATIC_CHECKS True
validate_api_arity.py  BAD 0
CRLF_FILES          []
```

### 没做到的

1. **没有一张屏幕截图。** 三个 RPC 里两个零调用点、一个有调用点但界面只在依赖
   下载时才走，本届验收全是类型层与测试层的。
2. **`installed` 这个名字仍然一物两义**（`OpResultData` 是 id、`DepResultData`
   是数量）。分成两个接口是诚实的，但取名本身还是容易看错。
3. **`_payload_keys` 仍只认三种写法**。四种以上的写法（比如 `ok(dict(...))`）
   会被静默漏掉，而它漏掉时的表现是「这个 RPC 没有字段」——与「真的没有字段」
   长得一样。


### 部署与真机验证（2026-11-29 06:52–06:54 UTC+8）

设备可达（`deck@192.168.66.191`），本轮之前设备上是 Round 95 的
`b2fb6b9e…eb9232a2` / 252974 B。

备份 `~/DeckyModManager-Archive/backups/dist-before-r96`（index.js 252974 /
map 295249）→ `scp` 两个 bundle 到 `/tmp` → `echo 1234 | sudo -S cp` 进
`~/homebrew/plugins/decky-mod-manager/dist/`。**设备与本地 sha256 完全一致**：

```
dist/index.js      252954 B  ee0f9b1b0c77cb07ea8b68478c950543d2c1cf5ca274ee2789b53df047a0e9f4
dist/index.js.map  299277 B  a1b5cfb876b9c7598b9a737837be6a60f6c078ea94b976d5e55e53f790caca0b
```

`sudo systemctl restart plugin_loader.service` → `active`，新日志文件
`~/homebrew/logs/decky-mod-manager/2026-11-29 06.53.40.log`：

```
[2026-11-29 06:53:40,408][INFO]: no migrations for schema 0.1.0-mvp
[2026-11-29 06:53:40,420][INFO]: Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))
```

**该文件的 `Traceback` 计数 0。**

真机探针 `.decky-probe/r96_deck.py`（拷到 Deck `/tmp`，经真实 Decky WS
`127.0.0.1:1337`）**9/9 PASS**：

```
status answers at all                          PASS
active game present                            PASS  Stardew Valley
loader_log keeps Round 93 field 'unknown'      PASS
loader_log dropped 'counts'                    PASS
loader_log dropped 'path'                      PASS
mods list is non-empty                         PASS  n=28
strategy reads from state                      PASS  file_drop
paths has w2_mod_root                          PASS
error_codes still enumerates                   PASS  n=52
RESULT 9/9
```

**这一轮的探针只问「没坏」，不问「新东西」**——因为本轮没有任何新东西。它守着
三件曾经出过事的事实：`loader_log` 的 `unknown` 还在（Round 93 补的）、
`counts`/`path` 没有回来（Round 93 删的两个幽灵字段）、`state` 层级没变
（Round 87/89 各踩过一次）。

清理：`/tmp/r96_deck.py`、`/tmp/index.js`、`/tmp/index.js.map` 已删；inbox
仍 12 项（5 个真 mod + 7 个历史测试残留，含 1 个 `.7z`）；Stardew `Mods/` 28 项
未动。

---

## 二十七、Round 99：一个声明为真、却没有任何代码读它的能力

### 起点

第 42 项（Round 97）记下了「面板读没人发的字段」这个方向没有便宜的自动化。本轮换一个
方向问同一类问题，这个方向**有**便宜的自动化：`registry/games/*.json` 里的
`capabilities` 是一个 JSON 布尔值，`_gate("<cap>")` 是一行 Python，`caps.<cap>` 是一行
TSX。三者从来没有被互相比过，而 Round 90 的缺陷（`rollback` 声明为真、六周不能
用）恰好是这个形状。

### 做了什么

`.decky-probe/r99_capability_audit.py`（只读）三向比对 21 个能力名：声明（5 个描述符
的 `capabilities`）、执行（`_gate("x")` 调用点）、读取（`src/**/*.tsx` 里的
`capabilities.x` / `caps.x`）。

结果 `DECLARED_TRUE_BUT_NOT_GATED` 报了五个：`atomic_state_write`、`detection_only`、
`gamepad_only`、`history_refresh`、`network_download`。

**审计的第一版本身是错的**：它只找 `self._gate("<cap>")`，所以把
`network_download` 也算成没人执行——而这个能力是由 `main.py:_network_download_gate()`
执行的，五个下载入口逐个调它。**执行代码不必叫 `_gate`。** 这一条现在写进了
`tests/test_capability_enforcement.py` 的 `_enforced_capability_names()`：它同时认
`_gate("x")`、`caps.get("x")`、`caps["x"]`、`capabilities["x"]`。

修正后剩四个，逐个核实：

| 能力 | 判定 |
|---|---|
| `network_download` | **误报**，由 `_network_download_gate()` 执行 |
| `gamepad_only` | 描述性：说明这个游戏只能用控制器玩，没有任何操作因它被拒 |
| `history_refresh` | 描述性：历史 RPC 无条件可调 |
| `atomic_state_write` | 描述性：说明这个游戏没有原子状态文件可写（rimworld 用 staging 文件写 `ModsConfig.xml`，所以这个标志讲的是游戏，不是闸门） |
| `detection_only` | **真缺陷**，见下 |

### 真缺陷：`detection_only` 是一个没有任何代码读取的承诺

`factorio.json` 声明 `capabilities.detection_only: true`。`grep -r 'get("detection_only"'
main.py deckymod/*.py` **零命中**——这个键从来没有被任何代码读过。

真正拒绝写入的是 `deckymod/smapi.py:_check_write_allowed()` 里的另一个键：

```python
if d.get("force_read_only"):
    raise ModError("E_CAPABILITY_DISABLED",
                   detail="descriptor is read-only; writes are disabled (detection_only)")
```

注意报错文案写着 `detection_only`，而代码读的是 `force_read_only`——**这句话本身就在
暗示两把锁是同一把**。

`.decky-probe/r99_probe_detect.py` 在合成树上把两种组合各驱动一次：

```
neither               detection_only=None  force_read_only=None  -> ok=True   files=2
detection_only only   detection_only=True  force_read_only=None  -> ok=True   files=2   ← 承诺无效
force_read_only only  detection_only=False force_read_only=True  -> ok=False  E_CAPABILITY_DISABLED  files=0
```

第二行是缺陷：一个描述符说「只检测」，装进去两个文件。

**探针自己也错过一次**：第一版的第三个用例想「删掉 `force_read_only` 再看」，
而 `SecondTree.DESCRIPTOR` 根本没有这个键——于是它删了个不存在的东西，那次运行等于
基线跑了两遍。改成**显式设成 `True`** 才把两把锁分开。

### 修法

`_check_write_allowed` 两个键都认：

```python
caps = d.get("capabilities") or {}
if d.get("force_read_only") or caps.get("detection_only"):
    raise ModError("E_CAPABILITY_DISABLED",
                   detail="descriptor is read-only; writes are disabled (detection_only)")
```

理由写在代码注释里：两个键对**读 JSON 的人**是同一个承诺，所以一个说「只检测」的描述符
不该因为忘了另一个键就能接受写入。

### 影响面：没有已发布行为改变

`factorio` 同时有 `force_read_only: true`，所以它在修复前后都拒写。`cyberpunk` 与
`stardew` 的 `detection_only` 都是 `false`。9 个 `_check_write_allowed` 调用点
（`smapi.py` 的 install/uninstall/set_enabled/rollback/handover 等）全部走同一个守卫，
所以修复对三个已启用描述符**逐字节无变化**。这是**潜伏**漏洞，不是线上故障。

### 新增 `tests/test_capability_enforcement.py`（9 例）

- `TestTheAuditFindsSomething`（3）：21+ 个能力名、**恰好 9 个**在某处为真（阈值不是
  等式——加一个游戏带新能力是常态）、`_gate` 扫描 ≥20 次调用点、
  `test_the_broader_scan_sees_more_than_the_gate_scan`（如果两者相等，
  `network_download` 那个盲点就没有被测到）。
- `TestEveryTrueCapabilityIsEnforced`（3）：`test_no_capability_is_true_and_unread`、
  `test_the_exempt_list_is_honest`（每条豁免必须仍被声明、仍为真、仍未被执行——否则
  豁免名单变成杂物间）、`test_the_gated_elsewhere_list_is_honest`。
- `TestDetectionOnlyActuallyRefusesAWrites`（3）：**行为**，不是令牌——`detection_only`
  单独拒写、`force_read_only` 单独拒写、两个都不设仍然允许（控制组；这条一旦失败，
  前两条什么都没证明）。

### 两条自己的错，都是测试污染

1. **第一版单独跑 9/9 绿，进全量套件 9 个 `test_mvp` 失败。** 我的 helper 无条件
   `os.environ.pop("DECKYMOD_GAME_ID")`——而那是 `tests/test_mvp.py` 在 **import 时**
   钉的 `rimworld`。改成 `saved = dict(os.environ)` 快照 + `finally` 全量恢复。
2. **修好快照后 3 个 error。** 我在测试期间把 `DECKYMOD_GAME_ID` 恢复成了 `rimworld`，
   而 `SecondTree` 的 registry 只有 `secondgame` → `single_enabled_game()` 报
   `no enabled game descriptor`，引擎根本建不起来。**这个键必须在测试期间缺席**（正是
   `test_second_game.py` 自己的 `setUpModule` 做的事），只在结束后恢复。

### 变异验证（6 个，零存活）

```
BASELINE rc=0 OK
caught revert detection_only, keep force_read_only     FAILED (failures=3)
caught stop reading the capabilities block at all      FAILED (failures=147, errors=15)
caught forget one of the four descriptors is exempt    FAILED (failures=1)
caught claim detection_only is enforced by main.py     FAILED (failures=1)
caught name a symbol that does not exist               FAILED (failures=1)
caught narrow the enforcement scan back to _gate only  FAILED (failures=2)
SURVIVORS: []
```

**第四与第五条来自一次真实的存活**：第一轮的 `claim detection_only is enforced by
main.py` **SURVIVED**。原因是 `GATED_ELSEWHERE` 的第二个元素（那句 `why` 散文）**从来没
被任何测试读过**——名字在别处出现过就算过关。修法不是删变异，是让那句话变成承重的：
它必须以 `<file>.py:<symbol>()` 开头，文件必须存在、必须定义那个函数、**必须真的在
那个文件里出现这个能力名**。**无人解析的散文不是文档，是装饰。**

### 验证

```
Ran 1148 tests in 26.627s   OK (skipped=16)
tsc --noEmit → exit 0
rollup -c    → exit 0（dist/index.js 252954 B / dist/index.js.map 299277 B —— 与 Round 96 逐字节相同）
validate_i18n.py   → USED_BUT_MISSING_ZH []  DATA_KEYS 11  EMPTY_EN/ZH []
validate_p0.py     → ALL_STATIC_CHECKS True  STRICT_LOOSENERS []  STATUS_WITH_CATALOG True
validate_api_arity.py → BAD 0
```

产物不变的理由：本轮只改 `deckymod/smapi.py` 的一个 boolean 表达式，**`src/` 一字节没
动**，所以两个 bundle 不需要重新部署；需要传的是那一个 `.py`。

### 部署与真机验证（2026-11-29 07:28–07:29 UTC+8）

只改一个后端文件，`src/` 未动 → **两个 bundle 不需要重传**（设备上仍是
252954 B，与 Round 96 一致）。传的是 `py_modules/deckymod/smapi.py`：

- 备份 `~/DeckyModManager-Archive/backups/deckymod-before-r99/smapi.py`（旧
  `fea811fb…17b50e56`）
- 新文件 sha256 **`567af4a921d355d9eb9a4935701b0f9074668496e0fa9aa70ef1c1f97c87ae96`**（103557 B），设备与本地一致
- 重载 → `plugin_loader.service` active，日志 `2026-11-28T23:29:07Z plugin unloaded`
  → `2026-11-28T23:29:10Z [info] no migrations for schema 0.1.0-mvp` →
  `[info] Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))` →
  `plugin loaded`
- 真机探针 `.decky-probe/r99_deck.py`：`status ok=True`、`error_codes n=52`、
  活动游戏 `Stardew Valley`
- **守卫在设备上的实际文本**：`smapi.py:280-281` 是
  `caps = d.get("capabilities") or {}` / `if d.get("force_read_only") or caps.get("detection_only"):`，
  旧形式 `if d.get("force_read_only"):` **出现 0 次**——这一条才是「部署的是新代码」
  的证据，哈希对得上只证明传输没坏（Round 84 曾把后端打进错误目录而所有哈希照样对）
- 清理：`/tmp/r99_deck.py`、`/tmp/smapi_r99.py` 已删

### 没做到的

- **像素**：这一轮的后端行为没有可见面（拒写会走到已有的错误弹窗），所以
  `docs/ACCEPTANCE.md` 没有新增条目，只登记了一个不变量。
- **三个描述性能力仍然没有执行**。它们被写进豁免名单并附理由，但「描述性」是**我的
  判断**，不是代码事实。如果将来有人让 `history_refresh` 变成真正影响某个操作，豁免名单
  会静静地继续豁免它——`test_the_exempt_list_is_honest` 只能证明「仍未被执行」，证明
  不了「不该被执行」。
- **`network_download` 的五个入口是逐个手写的**。如果将来加第六个下载入口而忘了调
  `_network_download_gate()`，没有检查会发现——`_enforced_capability_names()` 看到的是
  「这个名字在某处被读」，不是「每个网络入口都读了它」。

---

## 二十六、Round 98：四个够不着的 RPC，和一个说反了的文档

### 起点

第 41 项写着「`gh_download`/`download_url` 零调用点，待决定」。要「决定」先得
知道一共有几个、为什么、以及这是不是有意的。这一轮把「哪些 RPC 面板够得着」
变成可检查的东西。

### 量出来的数

```
PUBLIC_RPCS 30        （`async def name(self` 且不以 `_` 开头）
WRAPPERS 30           每个 RPC 都有 wrapper
UNREACHABLE 4
  download_url   wrapper=['downloadUrl']
  gh_download    wrapper=['ghDownload']
  gh_releases    wrapper=['ghReleases']
  gh_search      wrapper=['ghSearch']
REACHABLE 26
```

**四个，不是一个两个。** 第 41 项当初只点了 `gh_download`/`download_url`，因为
Round 96 改的是那几个的类型；`gh_search` 和 `gh_releases` 同样零调用点，从没被
数过。

### 扫描器自己错了两处（都在第一版）

1. **把 4 个私有方法算成公开 RPC**：`_main`、`_migration`、`_uninstall`、`_unload`
   是 Decky 生命周期钩子与内部 helper，`async def ... (self` 这个模式照样命中。
   报出 `PUBLIC_RPCS 34`，`assert len == 30` 当场炸——**这个断言是写对了才有用的
   那一类**：没有它，34 会被当成新事实写进文档。
2. **wrapper 被收集两次**：两个重叠的正则把同一个简单单行形式都匹配到了，于是
   每个调用点计数翻倍（`n=2` 实际只有 1 处）。**这个错不影响「0 还是非 0」，
   所以它活过了第一次运行**——一个错一倍的计数，看起来和正确的计数一模一样。
   修法不是改正则而是 `sorted(set(js))`，并加一条
   `test_no_rpc_is_wrapped_twice` 把「一个 RPC 一个 JS 标识符」钉住。

### 更重要的发现：文档说反了

`docs/DOWNLOAD_SOURCES.md` 第 8–10 行到现在还写着：

> Nothing in this file is a claim that the feature was seen working in the QAM
> UI. The backend is proven by tests and by device probes; **the frontend is
> unverified until it is built and loaded.**

以及第 209 行：

> **NOT proven — do not claim otherwise:** The QAM panel showing the new
> `GH_SECTION`. The bundle compiles and type-checks, but …

**`GH_SECTION` 已经不存在了。** `git log -S` 定位到 `c124bda`（2026-11-21，
「支持 root_merge 引擎、用户自定义游戏与依赖本地回退」）把这个区块整个删掉：

```
-  ghSearch,
-  ghDownload,
-      const r = await ghSearch(q, page);
-      const r = await ghDownload(owner, repo, assetId, filename, false, false);
-      (afterConfirm) => ghDownload(owner, repo, assetId, filename, true, afterConfirm),
-              {t("GH_SECTION_DESC")}
```

所以真实状态不是「前端没验过」，是「**前端被拆掉了，后端 921 行还在**」
（`deckymod/github_source.py` 333 行 + `deckymod/download.py` 588 行），
而且还有 5 个测试模块在驱动它（`test_github_source.py`、`test_download_wiring.py`、
`test_auto_import.py`、`test_integration.py`、`test_wired_contract.py`）。

「未验证」和「不存在」是两种完全不同的状态，而文档里写的是前者。**这是本轮
真正的收获**：那 4 个 RPC 不是忘了接 UI，是 UI 被有意删了而文档没人跟着改。

### 新增 `tests/test_rpc_reachability.py`（8 例）

不是「死代码必须删」——是「够不着的那个集合是一个写下来的固定数字」。

* `TestTheScanFindsBothSides`（3）：公开 RPC 恰好 30 且不含 `_main`；每个 RPC
  都有 wrapper；前端扫描看到 ≥8 个文件、>100_000 字符。**三条都是防「扫描器
  瞎了但所有断言都绿」**。
* `TestTheUnreachableSetIsKnown`（5）：`UNREACHABLE` 常量（四个）与实测集合相等；
  四个都仍然有 wrapper（**够不着不等于废掉**——wrapper 是将来接 UI 的接口，
  删了 `src/types.ts` 里给它们命名的类型也就悬空了）；四个在 `main.py` 里仍然
  有方法（**wrapper 指向不存在的方法会在运行时炸桥接层，而这里所有测试照样绿**
  ——Round 88 半途而废的删除就是那个形状）；可达的恰好 26 个且与
  `UNREACHABLE` 不相交；没有 RPC 被 wrap 两次。

### 变异：5 个，全抓

```
caught wire gh_search into the panel          src/index.tsx | FAILED (failures=2)
caught stop filtering private methods         tests/...    | FAILED (failures=3)
caught stop deduping wrapper names            tests/...    | FAILED (failures=1)
caught forget one of the four                 tests/...    | FAILED (failures=1)
caught stop walking the frontend              tests/...    | FAILED (failures=3)
SURVIVORS: []
```

第一条（真的把 `ghSearch` 接进面板）最重要：它证明这套检查不是「记录现状」，
而是会在有人接线时立刻要求更新 `UNREACHABLE`——**集合变小必须是一次有意的编辑**。

`stop deduping` 首轮 SURVIVED，因为重复项只让计数翻倍、不把 0 变成非 0，是
**真正的等价变异**。处理方式不是删变异，而是补
`test_no_rpc_is_wrapped_twice` 让「一 RPC 一 wrapper」成为可表达的规则。

### 验证

```
Ran 1139 tests in 26.461s
OK (skipped=16)

tsc --noEmit        exit 0
rollup -c           exit 0
dist/index.js       252954 B  ee0f9b1b…  （与 Round 96 逐字节相同）
validate_i18n.py    10 个空列表（无 missing / 无 empty）
validate_p0.py      PUBLIC_RPC_COUNT 30, ALL_STATIC_CHECKS True
validate_api_arity.py  BAD 0
```

**产物没变**（本轮只加测试与文档，`src/` 一个字节没动），设备无需重新部署。

### 没做到的

1. **没有把 `GH_SECTION` 装回去。** 那是一个产品决定（要不要这个下载路径），
   不是缺陷修复。本轮只把「它已经不在了」这件事从「未验证」里纠正出来。
2. **`docs/DOWNLOAD_SOURCES.md` 只改了状态说明，没重写那 600 行。** 它的测量
   记录（GitHub Releases 可用、CurseForge 403、moddrop DNS 不解析……）仍然
   有效且有用，作废的只是「前端未验证」这一句。
3. **没有判断这 921 行后端该留还是该删。** 现在它有一份会过期的账（4 个 RPC、
   5 个测试模块），但账本身不是决定。

## 二十八、Round 100：错误码的三个面向，从来没人对齐过（2026-11-29 07:31–07:4x UTC+8）

### 起点

Round 99 的形状是「声明 / 执行 / 读取三方比对」。这一轮把同一问法换到**错误码**上：
一个码在 `deckymod/errors.py` 里声明了，就该有人抛出它，也该在两个字典里有句子。
52 个码，三条路，从来没有一条测试同时看过它们。

### 第一版审计报了 8 个码「从未被抛出」

扫描器只找两种直接写法：`ModError("E_X")` 和 `err("E_X")`。结果：

```
DECLARED 52
RAISED DISTINCT 44
DECLARED_BUT_NEVER_RAISED 8
  E_BACKEND_UNREACHABLE, E_BRIDGE, E_FS_NO_POSIX, E_LOADER_MISSING,
  E_LOADER_REQUIRED, E_NO_SPACE, E_PROTON_PREFIX_MISSING, E_READONLY_FS
```

### 其中五个是扫描器的错

一个码可以走至少四条旁路到达面板，一条都不是直接调用：

| 旁路 | 例子 |
| --- | --- |
| errno 表 | `errno.ENOSPC: "E_NO_SPACE"`（`deckymod/fsops.py:37`） |
| reason 表 | `"DL_RATE_LIMIT": "E_BRIDGE"`（`deckymod/auto_import.py:39`） |
| 默认参数 | `det.get("on_missing_launcher", "E_LOADER_MISSING")`（`deckymod/smapi.py:305`） |
| 前端自己合成 | `code: "E_BACKEND_UNREACHABLE"`（`src/api.ts:53`） |

### 剩下三个是设计里就够不着的，而且文档早就写了

`registry/games/rimworld.json:36` 原文：“`E_LOADER_REQUIRED` and
`E_PROTON_PREFIX_MISSING` are retained in the error table only as wording for
planned games.” `E_BACKEND_UNREACHABLE` 由前端合成，后端本来就不该抛。

**所以这一轮没有找到产品缺陷。** 它找到的是一条从来没被写下来的规则，以及
`ERR_TITLE` 这个名字。

### 一个真的命名问题：`ERR_TITLE` 占着 `ERR_` 前缀

Round 95 为了给「`STATUS_FAILED` 没传变量」那个缺陷找个没有占位符的兜底文案，加了
`ERR_TITLE`。它是个**通用标题**（“Something went wrong.”），不是任何错误码的句子——
而 `ERR_<CODE>` 这个前缀的含义恰恰是「`<CODE>` 这个码的文案」。

新测试按前缀枚举的那一刻就撞上了：`TEXT_FOR_NOTHING ['TITLE']`。改名 `ERROR_TITLE`
（两个字典 + `src/index.tsx:1094` + `src/components/ErrorView.tsx:28` 两处调用点），
前缀只剩一种含义。

### 新测试 `tests/test_error_surface_contract.py`（12 例）

四个类：

- `TestTheScanFindsSomething`（4）：表里 ≥40 个码、后端字面量 ≥30 个、两字典各 ≥40 条，
  以及**`test_the_scanner_sees_more_than_the_two_direct_call_forms`**——如果字面量扫描
  塌回「只认直接调用」，这条立刻红。它是这一轮那个 bug 的专属守卫。
- `TestEveryCodeHasASentence`（2）：每个码在两语言里都有句子；没有句子描述不存在的码。
- `TestEveryDeclaredCodeExistsSomewhere`（2）：每个码在前后端都作为字面量出现过；没有
  字面量指向表里没有的码。
- `TestEveryCategoryHasAWording`（2）+ `TestTheTwoDictionariesAgree`（2）：13 个分类各有
  `CAT_<NAME>` 文案且没有多余；两字典的码集与分类集一致。

**判据的强度是故意的，并且写在文件里**：断言的是「作为字面量出现过」，不是「可达」。
弱一点才诚实——三个码按设计不可达，硬要断言可达就得给它们开豁免，而豁免名单
（如 Round 99 学到的）容易变成杂物间。

### 变异验证 `.decky-probe/r100_mutate.py`（6 个，零存活）

```
BASELINE rc=0
caught  drop a sentence for a real code
caught  describe a code the table lacks
caught  rename a code in the table only
caught  drop a category wording
caught  make zh-CN disagree with en
caught  narrow the scan back to call sites
SURVIVORS: []
```

**前两条首轮是 SKIP 不是 caught**：anchor 从记忆里抄的文案（“There is no room left on
the device…”）和文件里的实际值（“Not enough free space to complete the operation.”）不符，
命中 0 次。按 Round 92 立下的规矩，SKIP 记作 survivor，改从文件里现取字符串后 caught。

### 我自己的两次错

1. **扫描器只认 `ast.Attribute`**：查网络门控覆盖时，`_network_download_gate()` 是普通
   函数调用（`ast.Name`），报出「5 个网络 RPC 一个都没被门控」。**这是假阳性**——它们
   全都在 `_run()` 里调了。改认 `ast.Name` 后 `GATED (5)`，与 `main.py:837/853/876/930/972`
   五处对齐，`NETWORK-CAPABLE BUT NOT GATED: []`。第 44 项因此确认为**测试覆盖缺口，
   不是产品缺陷**。
2. **`ERR_TITLE` 少改一处**：先改了 `src/index.tsx`，`validate_i18n.py` 报
   `USED_BUT_MISSING_EN ['ERR_TITLE']`，才发现 `src/components/ErrorView.tsx:28` 还有一处。
   **同一个键的两个调用点分在两个文件里，改一个不会报错，只会在校验器里露出来。**

### 验证

```
Ran 1160 tests in 25.429s -> OK (skipped=16)          (1148 -> 1160)
tsc --noEmit -> exit 0
rollup -c    -> exit 0
  dist/index.js      252970 B  ca500cb0449c4526ef2e882af3feff9dd223c2d29c7824618f680e1c6cbbb738
  dist/index.js.map  299281 B
validate_i18n.py   -> EN_KEYS 450 / ZH_KEYS 450, USED_BUT_MISSING_EN [], ERROR_CODES 52
validate_p0.py     -> ALL_STATIC_CHECKS True, STATUS_WITH_CATALOG True
validate_api_arity.py -> BAD 0
CRLF_FILES []
```

### 没做到的

- **像素**：这一轮改的是一个键名和两处调用点，屏幕上不会有任何变化（除非有人正好看见
  一个没有 code 的失败行，那里从「Something went wrong.」变成同一个句子）。不新增
  `ACCEPTANCE` 条目。
- **可达性没被检查**（第 46 项）：断言的是「作为字面量出现过」。
- **只看了错误码**。`CAT_*` 分类文案这一步做了，但 `DATA_KEYS` 那 11 个键与后端的对应
  关系是 `validate_i18n.py` 已有的检查，这一轮没有重新推敲。

### 部署与真机验证（2026-11-29 07:47–07:48 UTC+8）

这一轮改了前端 → **两个 bundle 必须重传**。设备原为 Round 96 的 `ee0f9b1b…` / 252954 B。

- 备份 `~/DeckyModManager-Archive/backups/dist-before-r100/`（旧 `index.js` 252954 B、`index.js.map` 299277 B）
- scp 到 `/tmp` → `echo 1234 | sudo -S cp` 进 `~/homebrew/plugins/decky-mod-manager/dist/`
- 设备 sha256 与本地**完全一致**：
  `index.js` **`ca500cb0449c4526ef2e882af3feff9dd223c2d29c7824618f680e1c6cbbb738`**（252970 B）、
  `index.js.map` **`30b32589709d7f73f01ffe7866a7a87750c7fbeb1ec6a23ae5b0e6f96b93670b`**（299281 B）
- 重载 → `plugin_loader.service` active，日志 `2026-11-28T23:47:55Z plugin unloaded`
  → `23:47:58Z [info] no migrations for schema 0.1.0-mvp`
  → `[info] Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))`
  → `plugin loaded`
- 日志里 **2 处 Traceback，都是历史**：`2026-11-16T10:11:19Z`（`main.py:174 _guard` → `:447 _run`）
  与 `2026-11-20T15:38:03Z`（`main.py:208 _guard` → `:428 _run`），日期早于本轮 9 天
- 设备 bundle surface：`"ERR_TITLE"` 独立出现 **0** 次、`ERROR_TITLE` **8** 次、
  `Something went wrong` 1 次、`出了点问题` 1 次、`DIST 252970`
- 真机探针 `.decky-probe/r100_deck.py`：`status ok=True game=Stardew Valley`、
  `error_codes n=52`、`E_OP_FAILED` 的 message 仍是
  `'The operation failed and was rolled back where possible.'`——**改名没碰到任何一句真实文案**
- 清理：`/tmp/r100_deck.py`、`/tmp/index.js`、`/tmp/index.js.map` 已删

## 二十九、Round 101：一个缺陷在两列里各说了一句话，第三列里说的却是另一句（2026-11-29 07:5x UTC+8）

### 起点：两条被豁免的键

Round 95 的孤儿键检查必须豁免两组「来自数据而不是来自 `t("...")` 字面量」的键：
`known_limitation_keys`（描述符里写的）与 `USER_LIMIT_*`（`deckymod/user_games.py` 写的）。
豁免是必要的——它们确实不在 `src/` 里出现。**但豁免也意味着没人验证它们。**

这一轮就是去验。两个问题：

1. 描述符声明的每个键，两个字典里都有吗？
2. 描述符的 `known_limitations`（散文，进日志）与 `known_limitation_keys`（键，面板按
   下标查字典）——**这两列说的是同一件事吗？**

第 1 问的答案是好消息：11 个描述符声明的 `LIMIT_*`/`CP_LIMIT_*` 与 3 个 `USER_LIMIT_*`
全部存在于 en 与 zh，一个不缺。

第 2 问的答案是缺陷。

### 缺陷：`registry/games/stardew.json` 的最后三行整组错位

```
prose[3]  GITHUB COVERAGE: downloads come from GitHub Releases ...
keys[3]   LIMIT_NO_UNIVERSAL        ← 说的是「没有一键安装」

prose[4]  DIRECT URL: a user-supplied https link ...
keys[4]   LIMIT_GH_COVERAGE         ← 说的是 GitHub 覆盖

prose[5]  No universal one-click install, no Workshop ...
keys[5]   LIMIT_DIRECT_URL          ← 说的是直连 URL
```

**字典本身是对的**——我一开始记成「键名与字典值也整组错位」，那是错的，实测
`LIMIT_GH_COVERAGE` 的英文值就是 `"GITHUB COVERAGE: ..."`、`LIMIT_DIRECT_URL` 就是
`"DIRECT URL: ..."`、`LIMIT_NO_UNIVERSAL` 就是 `"No universal one-click install ..."`。
错的只有描述符里的顺序。三个键像换座位一样轮转了 3→4→5。

### 面板确实按下标用

`src/index.tsx:1720-1725`：

```tsx
const limitationKeys = status?.known_limitation_keys || [];
const limitations = limitationKeys.length
  ? limitationKeys.map((k) => t(k))
  : (status?.known_limitations || []);
```

所以用户在 Stardew 的「已知限制」里看到的是：一句关于「没有一键安装」的小标题，
配一句关于 GitHub 覆盖的正文；一句关于 GitHub 的小标题，配一句关于直连 URL 的正文；
一句关于直连 URL 的小标题，配一句关于「没有一键安装」的正文。**三行里标题与正文全对不上。**

### 为什么从来没人发现：注入实验

往 `registry/games/rimworld.json` 的 `known_limitation_keys` 里塞一个两个字典都没有的
`LIMIT_THIS_KEY_DOES_NOT_EXIST`，然后跑全量：**1160 条用例，全绿。**

这就是 Round 95 那次豁免的代价——`t(k)` 是变量键，字面量扫描永远看不见它，而当时把
它归进「数据声明所以豁免」之后，就再没有第二道检查接住。

### 修法

只重排 `registry/games/stardew.json` 的 `known_limitation_keys`（`2 增 2 删`）：

```python
["LIMIT_DETECT_ONLY", "LIMIT_COEXISTENCE", "LIMIT_FILEDROP_NO_ORDER",
 "LIMIT_GH_COVERAGE", "LIMIT_DIRECT_URL", "LIMIT_NO_UNIVERSAL"]
```

脚本用 `object_pairs_hook=OrderedDict` 保序、写前断言原文件等于
`json.dumps(..., ensure_ascii=False, indent=2) + "\n"` 的规范形态、并 `assert` 旧值
逐字等于记录下来的旋转顺序——**断言旧值是为了让这次修复本身可复核**：如果别人重跑
这个脚本而文件已经被改过，它会拒绝而不是默默再转一次。

### 新增 `tests/test_descriptor_key_alignment.py`（11 例）

三个类，各对应一种错法：

- `TestTheScanFindsBothSides`（4）：找得到 ≥3 个带键的描述符、每个描述符 ≥2 个键、
  每个键都有实义词、两个字典各 ≥400 条——**加上 `test_the_heuristic_can_still_fail`**：
  拿那对真实错位的（`LIMIT_NO_UNIVERSAL` vs 「GITHUB COVERAGE」）喂给 `_shared()`，
  断言它返回空集；再断言正确的配对返回非空。**没有这条，整组检查可能恒真。**
- `TestTheTwoColumnsDescribeTheSameThing`（2）：两列等长；每一行主题相同。
- `TestEachKeyNameDescribesItsOwnSentence`（3）：三个键族都非空；**每个键名与它自己的
  英文值主题相同**；两个语言里三个键族的键集相等。
- `TestEveryKeyTheDataNamesExists`（2）：数据声明的每个键在两个字典里都存在；
  `USER_LIMIT_*` 同样覆盖。

判据是**词重叠启发式**：键名去掉族前缀与虚词后的词，与散文里的词取交集（允许
`GH` ⊂ `GITHUB` 这种子串匹配）。它故意松——它的职责是发现「两件不相干的事被排到了
同一行」，不是评判措辞。最松的失败（交集为空）正是抓住这次轮转的那个信号。

### 变异验证（`.decky-probe/r101_mutate.py`，5 个，零存活）

```
BASELINE (0, 'OK')
caught   rotate the stardew keys back           FAILED (failures=1)
caught   name a key no dictionary carries       FAILED (failures=1)
caught   drop a key but keep its sentence       FAILED (failures=2)
caught   swap two subjects in the dictionary    FAILED (failures=1)
caught   rename a user-game key                 FAILED (failures=1)
SURVIVORS: []
```

**第 4 条首轮 SURVIVED，而且是真的存活**：把 `LIMIT_GH_COVERAGE` 的英文值从
`"GITHUB COVERAGE` 改成 `"DIRECT URL`，其它 10 条用例全绿——因为当时只比了「描述符
散文 vs 键名」，没人比「键名 vs 它自己的字典值」。**这是第三个方向。** 处理方式不是
删变异，是把 `TestEachKeyNameDescribesItsOwnSentence` 加进来让它承重。

**harness 本身也翻过一次车**：`subprocess.run(text=True)` 在 Windows 上按 GBK 解码，
而测试输出里有中文，抛 `UnicodeDecodeError` 让第 5 条看起来像「未执行」。加
`encoding="utf-8", errors="replace"` 并改用 `(proc.stdout or "")` 修。

### 验证

```
run_tests.py  -> Ran 1171 tests in 25.571s / OK (skipped=16)      (1160 -> 1171)
tsc --noEmit  -> exit 0
rollup -c     -> exit 0
  dist/index.js      252970 B  ca500cb0449c4526ef2e882af3feff9dd223c2d29c7824618f680e1c6cbbb738
  dist/index.js.map  299281 B
validate_i18n.py      -> USED_BUT_MISSING_EN [], DATA_KEYS 11, EMPTY_* []
validate_p0.py        -> ALL_STATIC_CHECKS True, STRICT_LOOSENERS []
validate_api_arity.py -> BAD 0
CRLF_FILES []
```

**产物字节数没变**（252970 / `ca500cb0…`，与 Round 100 逐字节相同）：这一轮改的是
`registry/` 与测试，`src/` 一字节没动，registry 是运行时读的数据不是打包进去的常量。
所以 **bundle 不需要重传，但 registry 文件必须传**——这一点和 Round 89/90/99 那几次
「只改后端」不同：那几次改的是 `.py`，这次改的是一个被 `Registry()` 在启动时读的 JSON。

### 部署与真机验证（2026-11-29 07:57–07:58 UTC+8）

设备上的 `py_modules/registry/games/stardew.json` 原本仍是**旋转过的顺序**——
`['LIMIT_DETECT_ONLY', 'LIMIT_COEXISTENCE', 'LIMIT_FILEDROP_NO_ORDER',
'LIMIT_NO_UNIVERSAL', 'LIMIT_GH_COVERAGE', 'LIMIT_DIRECT_URL']`，sha256
`8334854fe3fa9a74df3a9e3a23c52337b0107f51319e102c30708f734714f5d8`。
所以这个缺陷是**真的发布在用户机器上**的，不是只在源码里。

- 备份 `~/DeckyModManager-Archive/backups/registry-before-r101/stardew.json`
- scp 到 `/tmp/stardew_r101.json` → `echo 1234 | sudo -S cp` 进
  `~/homebrew/plugins/decky-mod-manager/py_modules/registry/games/stardew.json`
- 设备 sha256 == 本地 **`7734fc2c0673d73c7fa1fc0b7a7001cc0ad6fb529034e94e4ca2f9f4e52308c5`**
- `sudo systemctl restart plugin_loader.service` → `active`
- 设备上重新读该文件：`KEYS ['LIMIT_DETECT_ONLY', 'LIMIT_COEXISTENCE',
  'LIMIT_FILEDROP_NO_ORDER', 'LIMIT_GH_COVERAGE', 'LIMIT_DIRECT_URL',
  'LIMIT_NO_UNIVERSAL']`，`PROSE0 GITHUB COVERAGE: downloads come from Git` ——两列重新对齐
- 真机探针 `.decky-probe/r101_deck.py`（经真实 Decky WS `127.0.0.1:1337`，
  `asyncio.run` + aiohttp）：
  ```
  status answered         PASS
  keys shipped            6
  prose shipped           6
  columns are equal length PASS
  every row is one subject PASS []
  EXIT=0
  ```
- **探针本身也验过会失败**：把旧顺序喂给同一套 `_shared()` 逻辑 →
  `offenders=[(3,'LIMIT_NO_UNIVERSAL'), (4,'LIMIT_GH_COVERAGE'), (5,'LIMIT_DIRECT_URL')]`，
  新顺序 → `offenders=[]`。即它精确圈出那三行，不是恒真。
- 清理：`/tmp/r101_deck.py`、`/tmp/stardew_r101.json` 已删

### 没做到的

- **像素**：屏幕上的变化是「三行限制的标题与正文从错配变成匹配」，这需要真人按 `...`
  打开 QAM 看 Stardew 的「已知限制」。已登记 `ACCEPTANCE.md §B.19` 的 A1–A3。
- **启发式是启发式**：两件真的同义但用词完全不同的（比如键叫 `LIMIT_SIZE`、散文写
  「bytes are capped」）会被误报。目前 13 个键没有这种情况；加新键时若遇到，正确做法
  是**改键名让它可读**，而不是给检查加白名单。
- **只覆盖了 `known_limitation_keys` 这一种「数据里的键」**。`data.confirm_key` 那 9 个
  `CONFIRM_*`（后端挑的）与 `ERRR_*`（`reasonText()` 拼的）仍靠 Round 95 的负判据，
  没有下标对齐问题（它们不带平行列），但也没有「键名 vs 文案」这一层检查。

### 部署记录补记（2026-11-29 07:57–07:58 UTC+8）

已提交 `8ce6f5f`，已推 `b22673e..8ce6f5f`。设备上 `py_modules/registry/games/stardew.json`
由 `8334854fe3fa9a74df3a9e3a23c52337b0107f51319e102c30708f734714f5d8`（旋转过的旧顺序）
替换为 `7734fc2c0673d73c7fa1fc0b7a7001cc0ad6fb529034e94e4ca2f9f4e52308c5`（修正后），
备份在 `~/DeckyModManager-Archive/backups/registry-before-r101/stardew.json`。
两个 bundle **没有重传**（`src/` 未动，产物 252970 B / `ca500cb0…` 与 Round 100 逐字节相同）。

---

## 三十、Round 102：模板说它要什么，变量说它给了什么，而没人比过（2026-11-29 08:0x–08:2x UTC+8）

### 起点

HEAD = `a843706`（Round 101）。第 47 项写着「`CONFIRM_*` 仍只靠 Round 95 的负判据
活着——没有『键名 vs 文案』这一层检查」。这一轮就是去补那一层。

### 面板怎么渲染确认文本

```tsx
// src/components/ConfirmModal.tsx:48-50（src/uninstallFlow.tsx:80-82 同形）
const text = data.confirm_key
  ? t(data.confirm_key, data.confirm_text, data.confirm_vars)
  : data.confirm_text;
```

`confirm_key` 是后端挑的字典键，`confirm_vars` 是后端给的变量。**模板决定必须有哪些
变量，而没有任何东西比过这两者。** Round 95 的孤儿键检查只能证明「这个键有人在用」，
证明不了「用它的那句话拿到了它要的东西」。

### 为什么没人比会出事：`format()` 的行为

```ts
export function format(template, vars) {
  if (!vars) return template;
  return template.replace(/\{(\w+)\}/g, (_m, k) => {
    const v = vars[k];
    return v == null ? "" : String(v);   // ← 缺变量渲染成空串
  });
}
```

缺的变量变成空串，不抛错、不回落。实测：

```
CONFIRM_INSTALL_XML 缺 target / state → 'Install Some Mod (some.mod) to ? State file: '
CONFIRM_HANDOVER    缺 what           → 'Move  deployment entr(y/ies) into the quarantine? ...'
```

**名字没了、框住它的标点还在**，所以屏幕上看起来像错字，不像 bug。

### 审计结论：当前是干净的（`MISSING 0`）

10 个确认分支（8 个不同键）逐一比对模板占位符与该分支的 `confirm_vars`：

```
PAIRS FOUND 10   DISTINCT KEYS 8   MISSING 0   NO_TEMPLATE 0
EXTRA 4          VARIABLE_KEY 1
```

- **`EXTRA`（4 处）是 `CONFIRM_HANDOVER` 的 `what`**，`deckymod/engine.py:809` 与
  `deckymod/smapi.py:1794` 各算一个。它是**死载荷**：两个模板的占位符只有 `{n}`；
  `grep -rn '"what"\|\.what\b' src/` 零命中；`git log -S'{what}'` 空；
  `git show 3930bfa:src/i18n/en.json` 里从 Round 55 起就是这个不带 `{what}` 的文本。
  `handover.describe()` 输出的是英文散文（`"2 symbolic link(s): Automate, StardewUI"`）。
  **判定不修**——塞进中文弹窗会破坏本地化，而 `plan.moved` 已带结构化名字。已登记为
  **产品决定**（开放项第 49 项），不是遗留缺陷。
- **`VARIABLE_KEY`（1 处）是 `deckymod/smapi.py:1066` 的 `key` 变量**，三行前按
  `dependents` 赋值成 `CONFIRM_ENABLE` / `CONFIRM_DISABLE` /
  `CONFIRM_DISABLE_WITH_DEPENDENTS`。三个模板的需求全部满足，只是 `extra=['n','who']`。
  不是缺陷。
- `CONFIRM_TITLE` **不由后端发**，是面板自己在 `ConfirmModal.tsx:59` 与
  `uninstallFlow.tsx:94` 直接 `t("CONFIRM_TITLE")`——Round 95 的负判据本来就能看见它。

### 真正的发现：`plan` 这个嵌套对象

Rounds 92/93/94/96/101 查的**全是顶层形状**（mod 行、status 五层、引擎信封、
`main.py` 自拼信封、描述符平行列表）。`plan` 是 confirm 信封里的嵌套 dict，
`src/types.ts` 的 `ConfirmPlan` 从来没被双向比对过。

AST 审计（按函数作用域解析三种写法：`"plan": {...}` 字面量、`plan = {...}` 再
`"plan": plan`、`plan["k"] = v` 下标追加）：

```
SENT (28)   DECLARED-BUT-UNSENT: none（原有 14 个全都被某个分支发送）
SENT-BUT-UNDECLARED (14):
  bytes, dir, files, fomod_selected, fomod_warnings, moved, note,
  parked, previously_managed, refused, strategy, txn, txns, uniqueId
```

**14 个键引擎早就在发，类型一个都没命名。** 面板目前只读 `plan.packageId`
（`src/index.tsx:132`）；`plan.moved` 也不读（`:1834` 读的是信封顶层的 `d.moved`）。
所以这一轮补的 14 个声明**不改变任何可见内容**——它只让「后端发了」和「读者能看见」
这两件事第一次同时成立。

### 审计脚本翻了四次车（同一个病）

| 版本 | 错在哪 | 症状 |
|---|---|---|
| 1 | opener 只有 `'"plan": {'` | 漏掉别名写法 → 8 个正确发送的字段报成「声明了没发」 |
| 2 | 加了别名后按变量名池化 | `plan` 是 6 个方法里的局部变量、4 种形状 → 凭空造出 5 个字段 |
| 3 | opener 是 `'{"root":'` | `root` 本身永远收不到 → `ArchiveModRoot` 报缺 `root`（实际 `file_drop.py:333` 5 字段全发） |
| 4 | opener 与实现不符 | `InspectFile`/`ArchiveModRoot` 报 `NOTHING SENT` |
| AST | 按函数作用域 + 三种写法 | 两边都干净 |

**四次都是同一个病**：扫描器对「代码长什么样」有假设，假设错了它会给一个自信的错答案。
这是 Round 93（最大兄弟 dict）、Round 94（没展开的 union 别名）、Round 96（跨行正则
匹配到泛型定义）、Round 101（把两列当一列比）以来的**第五次**。

另外第一版审计脚本还有一个**灾难性回溯**：正则 `"confirm_key"\s*:\s*([^\n]+?),\s*\n
(?:[^\n]*\n)*?\s*"confirm_vars"` **两分钟跑不完 100 KB 文件**——`\s*` 也匹配换行，与
`[^\n]*` 各自都能吞掉同一批空行，组合爆炸。`job_kill` 掉后改成逐行扫描 + 括号配对。

### 新测试 12 例

`tests/test_confirm_placeholder_contract.py`：

- `TestTheScanFindsTheBranches`（4）——含「每个分支至少解析出一个键」，它**首跑就抓到
  两个 `IfExp` 分支没被展开**（`"CONFIRM_ENABLE" if enabled else "CONFIRM_DISABLE"`
  在 `deckymod/engine.py:424`，`"CONFIRM_UNINSTALL_WITH_DEPENDENTS" if dependents else
  "CONFIRM_UNINSTALL"` 在 `deckymod/smapi.py:1233`）
- `TestEveryTemplateFitsTheBranchThatSendsIt`（2）——核心；**两语言都查**，因为中文
  Deck 先查 `zh-CN`，译者可以加英文没有的占位符
- `TestThePlanObjectInsideTheConfirmEnvelope`（4）
- `TestThisCheckerCanStillFail`（2）——拿真实数据喂，证明它报得出问题；
  `test_a_substitution_really_does_render_empty` 镜像 `format()` 语义，断言
  `'Install Some Mod (some.mod) to ?'`，并注明「名字没了、框住它的标点还在」

**建文件时两个错**：① 三个类忘了继承 `unittest.TestCase` → `Ran 0 tests`；
② `assertIn("to  ?")` 写错（`format` 只删名字不删空格，实际是 `"to ?"`）。

### 6 个变异，零存活

```
caught  A template asks for a name the branch never sends   placeholder test
caught  one language asks for a name the other does not     placeholder test
caught  a plan key is sent but never declared               plan test
caught  a plan key is declared but nothing sends it         plan test
caught  a plan key is appended with subscript syntax        plan test
caught  a confirm branch names a key no dictionary has       dictionary test
SURVIVORS: []
```

### 顺手修的一个既有噪音

全量跑时出现 `SyntaxWarning: invalid escape sequence '\w'`（`<unknown>:316`）。溯源到
`tests/test_rpc_payload_surface.py` 的两个 docstring（Round 96 写的
`` `\{(.*?)\n\}` `` 与 `(\w+)\s*:`）。用 `-W error::SyntaxWarning` + `py_compile`
逐文件扫描定位，给两个 docstring 加了 `r"""` 前缀。**修的时候又踩一次**：`edit` 把
`_strip_comments` 的 docstring 尾部吃掉，留下一个没有 body 的重复 `def`，已删掉旧的。
现在 `REPO_WARNINGS 0`。

### 验证

```
run_tests.py          -> Ran 1183 tests in 26.567s / OK (skipped=16)   (1171 -> 1183)
tsc --noEmit          -> exit 0
rollup -c             -> exit 0
  dist/index.js       252970 B  ca500cb0449c4526ef2e882af3feff9dd223c2d29c7824618f680e1c6cbbb738
  dist/index.js.map   300192 B  121e923125ec204c0ac05442bf3d3b59ab28576f3de601146f7610c859a57912
validate_i18n.py      -> USED_BUT_MISSING_EN/ZH [], DATA_KEYS 11, EMPTY_* []
validate_p0.py        -> PUBLIC_RPC_COUNT 30, ALL_STATIC_CHECKS True, STRICT_LOOSENERS []
validate_api_arity.py -> BAD 0
CRLF_FILES []
```

**`dist/index.js` 与 Round 101 逐字节相同**（252970 B / `ca500cb0…`）：这一轮只改了
`src/types.ts` 的类型声明与测试，类型不进 bundle。`dist/index.js.map` 变了
（299281 → 300192 B）——源码映射里多了注释文字，只影响调试符号。**两个 bundle 无需重传。**

### 没做到的

- **像素**：屏幕上什么都不变（14 个字段一个都没显示）。`ACCEPTANCE.md §B.21` 的
  A1–A4 是回归面，验的是「确认弹窗文案不塌陷」，不是新功能。
- **`CONFIRM_HANDOVER` 丢掉的「从哪里搬出来」**：分支散文写 `out of Mods/`，共享模板
  写 `into the quarantine`。判定为「模板比散文更泛」，不修——`where` 是硬编码路径，
  和 `what` 一样会破坏本地化。
- **`plan?: Record<string, unknown>`** 在下载流那两处仍是 `unknown`，本轮没动
  （开放项第 51 项）。
- **`CONFIRM_*` 的「可达性」仍未被检查**：审计证明「模板要的变量分支都给了」，但没证明
  「每个分支真的能走到」。这与第 46 项（错误码可达性）是同一类缺口。

### 部署：不需要（2026-11-29 08:31 UTC+8 核实）

```
ssh deck@192.168.66.191 'sha256sum ~/homebrew/plugins/decky-mod-manager/dist/index.js'
-> ca500cb0449c4526ef2e882af3feff9dd223c2d29c7824618f680e1c6cbbb738   252970 B
```

与本地构建逐字节相同。**本轮两次提交都没有触碰后端**（`main.py`、`deckymod/`、
`registry/` 零改动），所以设备上什么都不用换。这也是「改类型声明」这类工作的一个好处：
它的产物是零字节的。

---

## 三十一、Round 103：一个错误码要能被看见，光"出现过"不算（2026-11-29 08:3x–08:5x UTC+8）

HEAD 起点 = `4e58e0d`（Round 102）。

### 起点：第 46 项自己承认自己弱

`tests/test_error_surface_contract.py`（Round 100 写，191 行）的 docstring 里有一句
自己承认的话：判据「比可达弱得多」，只断言「每个码作为字面量在前后端出现过」。
**一个码写在注释里也算出现过。** 第 46 项点名三个码：`E_LOADER_REQUIRED`、
`E_PROTON_PREFIX_MISSING`、`E_BACKEND_UNREACHABLE`。

### 五条路

审计 `.decky-probe/r103_reach.py` 把「可达」拆成五条互不相同的路：

| 路 | 形状 | 例子 |
|---|---|---|
| `direct` | `err("E_X")` / `ModError("E_X")` / `make_error("E_X")` | `deckymod/smapi.py:292` `raise ModError("E_EXTERNAL_MANAGER", …)` |
| `table` | 某个生产者会读的 dict VALUE | `deckymod/fsops.py:37` `errno.ENOSPC: "E_NO_SPACE"`；`deckymod/auto_import.py:39` `"DL_RATE_LIMIT": "E_BRIDGE"` |
| `default` | 默认参数流进 raise | `deckymod/smapi.py:305` `det.get("on_missing_launcher", "E_LOADER_MISSING")` → `:306 raise ModError(on_missing)` |
| `data` | registry JSON 提供名字 | 见下：这一条本轮被重写了 |
| `frontend` | 面板自己合成 | `src/api.ts:53` `code: "E_BACKEND_UNREACHABLE"` |

第一版只认 `direct`，报出 8 个「从未构造」的码——**6 个是假阴性**：`E_BRIDGE`、
`E_LOADER_MISSING`、`E_NO_SPACE`、`E_READONLY_FS`、`E_FS_NO_POSIX` 全部通过映射表或默认
参数到达。`E_BACKEND_UNREACHABLE` 由前端合成。

### 结果与那条精确得可疑的不变式

```
DECLARED 52   by direct 44   by table 49   by frontend 4   by data 2   UNION 50
NOT REACHABLE BY ANY ROAD (2):
   E_LOADER_REQUIRED
   E_PROTON_PREFIX_MISSING
```

不可达集合与 `planned` 分类**精确相等**：

```
UNREACHABLE: ['E_LOADER_REQUIRED', 'E_PROTON_PREFIX_MISSING']
their categories: [('E_LOADER_REQUIRED', 'planned'), ('E_PROTON_PREFIX_MISSING', 'planned')]
ALL 'planned' codes: ['E_LOADER_REQUIRED', 'E_PROTON_PREFIX_MISSING']
perfect match? True
non-planned but unreachable: []
```

设计依据是 `registry/games/rimworld.json:36` 的 `loaders_note` 原文：
「E_LOADER_REQUIRED and E_PROTON_PREFIX_MISSING are retained in the error table only as
wording for planned games.」

所以规则不是「零不可达」（那会逼着人删掉两句有用的措辞），而是：

> a code is unreachable **if and only if** its category is `planned`

允许将来为一个规划中游戏加措辞码（只要归到 `planned`），同时让一个意外不可达的**已发布**
码立刻失败（它不会是 planned）。**这条规则比「零不可达」更严**：它同时禁止反向
——一个 planned 码不许偷偷变得可达（否则分类在撒谎）。

### 顺手发现的两个真缺陷（都是反方向的）

**一、可达但不在码表里：`E_EXTERNAL_MANAGER_READONLY`。**
`registry/loaders/smapi.json:22` 的 `external_manager.on_detect` 承诺这个码，而
`grep -n "E_EXTERNAL_MANAGER_READONLY" deckymod/errors.py` **零命中**。
`deckymod/errors.py:96-99` 会把任何未声明的码改写成 `E_UNKNOWN`：

```python
if code not in ERRORS:
    code = "E_UNKNOWN"
    if not detail:
        detail = "Unknown error code."
```

所以就算有人把它接上，用户看到的是「Unknown error code.」而不是一条拒绝理由。
更根本的是：**没有任何代码读 `on_detect` 这个键**。`deckymod/smapi.py:155
_external_markers()` 从**游戏描述符**的 `loader_detection.external_manager_markers`
取标记，`:292` 抛的是 `E_EXTERNAL_MANAGER`，不是这个。`grep -rn "on_detect"` 全仓库
只有声明处（和 `.decky-probe/_r88_stage` 里一份部署暂存副本）。

这和 Round 53 那次是同一句话：**key 是装饰**。已把值改成实际会被抛的
`E_EXTERNAL_MANAGER`，并加 `on_detect_note` 写明「这个块整体未被读取，engine 从游戏
描述符取标记」，同时让测试要求「任何未被读取的键必须带 `<key>_note` 解释」——这样豁免
写在数据里、紧挨着键，而且**测试真的解析它**（Round 99 的教训：没人解析的散文不是文档）。

**二、面板自己发明了一个码：`E_NO_CONFIRM`。**
`src/uninstallFlow.tsx:61` 原文 `code: first.code || "E_NO_CONFIRM"`——后端答 `ok: true`
却没带 confirm 载荷时用它。这个码不在任何表里，两个字典里也没有 `ERR_E_NO_CONFIRM`
（`grep -c` 一遍是 0）。而 `src/i18n.ts:61-64` 的 `errorText(code, englishMessage)` 是
`t("ERR_<code>", englishMessage)`——没字典条目时回落到第二个参数，而这里调用方给的是
`res.code`（`src/index.tsx:1094` 那条路径），于是用户看到**裸串 `E_NO_CONFIRM`**。

修法不是给这个码补一条文案，而是**前端不该发明错误码**：词表是后端的财产，走出词表的
东西渲染成一个没翻译的标记。`ok: true` 却没有 confirm 载荷，正是「后端做了面板没料到
的事」，那就是 `E_UNKNOWN` 的定义。

### 我自己的审计也犯了这个错，改了三版

`data` 这条路第一版是 `CODE_ANY_RE.findall(json.dumps(raw))`——**JSON 里任何
`E_*` 形状的字符串都算可达**。这正是本轮要修的那个弱点：`on_detect` 就是这么被数进去的。
实测发现它是 `data` 路**唯一**的独家贡献（`data` 找到 2 个：`E_EXTERNAL_MANAGER_READONLY`
与 `E_LOADER_MISSING`，后者别的路也能找到），而它背后没有任何读者。

第二版要求「带这个码的键名必须作为字符串出现在后端代码里」，结果 `data` 只剩
`E_LOADER_MISSING` 一个，`E_EXTERNAL_MANAGER_READONLY` 掉出可达集——于是
**`REACHABLE NOT DECLARED: []`**，两个方向的账终于平了。

第三版把豁免规则做进测试：未读取的键必须带 `<key>_note`，否则失败。

### 另一个附带发现：`ERRNO_MAP` 从没有过行为测试

`grep -rn "map_oserror\|ERRNO_MAP" tests/*.py` 零命中，`ls tests/ | grep -i "fsop\|errno"` 无此文件。
它是 6 个码的唯一生产者，被 `deckymod/engine.py:238/295/385`、`deckymod/smapi.py:760/763`
等 9 处调用。`deckymod/fsops.py:26-39` 的 13 条映射一个都没被验证过——
**一条指错码的映射会静默变成 `E_UNKNOWN`**，和上面那个缺陷是同一个形状。

本轮补了 `test_the_errno_table_actually_maps_to_what_it_says`：对每条
`fsops.ERRNO_MAP` 实测 `fsops.map_oserror(OSError(err, "probe")).code == want`。
附带查清 `EOPNOTSUPP != ENOTSUP` 在**这个** Windows 解释器上是 10045 vs 129（Linux 上同值），
这正是 `fsops.py` 同时列两者的原因。

### 新建 `tests/test_error_reachability.py`（18 例）

| 类 | 例数 | 断言 |
|---|---|---|
| `TestTheScanFindsAllFiveRoads` | 4 | 表 ≥45 码；**每条路都产出非空**（一条路找出空集说明正则死了，不是干净）；union ≥45；剥注释不改变 union |
| `TestUnreachableMeansPlanned` | 4 | 已发布码不许不可达；planned 码不许偷偷可达；planned 分类不许为空（空了这豁免就没有用户，该删）；`unreachable == planned` 作为一条事实陈述 |
| `TestTheRoadsPickUpTheRealProducers` | 6 | 每个码只由一条特定路找到 + `ERRNO_MAP` 的行为测试 |
| `TestNobodyInventsAVocabulary` | 2 | 前端命名的每个码都必须在表里；且必须有 `ERR_<code>` 文案 |
| `TestARegistryCodeMustHaveAReader` | 2 | 未读取的键必须带 `<key>_note`；loader 的那条 note 必须在 |

**第一次跑 14 例 2 失败，两个都是我的扫描器错**：`_strip_python_comments` 用
`" ".join(tok.string)` 重建源码，`err("E_X")` 变成 `err ( "E_X" )`，而 `DIRECT_RE`
要求 `err\(` 紧邻括号 → **direct 路找到 0 个码**。
抓住它的正是 `test_every_road_produces_something` 那条守卫——**它存在的意义就是这个**。
修法是所有正则的分隔符都加 `\s*`（含 `ERRNO_RE` 的 `errno\s*\.\s*`，否则剥注释后同样
会静默失配）。修后实测：`E_NO_SPACE`/`E_READONLY_FS`/`E_FS_NO_POSIX` 剥与不剥**两边都在**，
`LOST by stripping: []`。

### 变异验证 `.decky-probe/r103_mutate.py`（8 个，零存活）

| 改坏什么 | 结果 |
|---|---|
| 删掉一个已发布码的 `errors.py` 条目 | caught（2 例） |
| 把一个 planned 码改成 `import` | caught（2 例） |
| 把一个已发布码归到 `planned` | caught（2 例） |
| 面板重新发明 `E_NO_CONFIRM` | caught（2 例） |
| 删掉一个合成码的 `ERR_` 文案 | caught（1 例） |
| 未读取的 registry 键拿掉 `_note` | caught（1 例） |
| errno 表指向不存在的码 | caught（2 例） |
| 剥掉默认参数 | caught（1 例） |

`SURVIVORS: []`。第一轮 8 个全抓，没有 survivor——这在本仓库是少见的一次，
大概因为这一轮的测试是照着**已经查实的两条缺陷**写的，而不是照着「可能有什么问题」写的。

### 验证

- `Ran 1201 tests in 42.805s` / `OK (skipped=16)`（1183 → 1201）
- `tsc --noEmit` exit 0
- `rollup -c` exit 0，`dist/index.js` **253498 B**（252970 → +528，
  sha256 `f932f6c84f7b9b633c5f0cfd923eedb78a5badedb1e12fc77bcc0e4629c612b9`）、
  `dist/index.js.map` **300690 B**（`bcf129c99a1a8ebdc91b235299e74ad8b969231c4c24884d2eeb91542ef0e239`）
- `validate_i18n.py` → `EN_KEYS 450 / ZH_KEYS 450`、`EN_MINUS_ZH []`、`ZH_MINUS_EN []`、
  `ERROR_CODES 52`、`USED_KEYS 346`、`DATA_KEYS 11`、无 missing/empty
- `validate_p0.py` → `PUBLIC_RPC_COUNT 30`、`STRICT_LOOSENERS []`、`ALL_STATIC_CHECKS True`
- `validate_api_arity.py` → `BAD 0`
- `CRLF_FILES []`
- 产物核查：`E_NO_CONFIRM` 在 `dist/index.js` 出现 **2 次，全是我写的注释**（反引号包着，
  我的正则要求真引号所以正确忽略）；`grep -o 'E_NO_CONFIRM' src/*.tsx` 同样 2 次、同一段注释

### 没做到的

- **像素**：屏幕上一个字都不变。本轮修的是「那个码根本到不了屏幕」，不是「屏幕上写了什么」。
  `ACCEPTANCE.md` 因此**不新增** §B.22——没有新可见文字可验收。
- **`on_detect` 只是被记成了「没人读」**，没有接上。要不要让 loader 目录真的控制标记，
  是产品决定（开放项第 53 项）。
- **五条路仍是启发式**：`table` 路会把任何一个「值看起来像 `E_*`」的 dict 算进去，
  哪怕那个 dict 没人读。它没出事是因为唯一一个这样的地方（`on_detect`）恰好被 `data`
  路自己抓了出来——**这是运气，不是设计**（开放项第 54 项）。

### 部署与真机验证（2026-11-29 08:58–09:00 UTC+8）

本轮改了两样东西，**都必须传**：`dist/index.js`（+ `.map`，因为 `src/uninstallFlow.tsx`
变了）和 `py_modules/registry/loaders/smapi.json`（`on_detect` 的值 + 新增的 `_note`）。
后端 `deckymod/` 零改动。

- 备份：`~/DeckyModManager-Archive/backups/dist-before-r103/`（旧 `index.js` 252970 B /
  `ca500cb0…` 与 `.map`）、`~/DeckyModManager-Archive/backups/registry-before-r103/smapi.json`
  （旧 `1a99f6a9a0a8443d31d9b9a4e6d360d34ccd475b2b5612bcce2e9f568706f27e6`）
- 传输：`scp` 三个文件到 `/tmp` → `echo 1234 | sudo -S cp` 进 `$PL/dist/` 与
  `$PL/py_modules/registry/loaders/smapi.json` → `chown -R deck:deck`
- **设备 sha256 三项全对**：
  - `dist/index.js` `f932f6c84f7b9b633c5f0cfd923eedb78a5badedb1e12fc77bcc0e4629c612b9`（253498 B）
  - `dist/index.js.map` `bcf129c99a1a8ebdc91b235299e74ad8b969231c4c24884d2eeb91542ef0e239`
  - `py_modules/registry/loaders/smapi.json` `8318e43d0f4fada56c7d68397a3f7e6d4b6d0a1eeb24d458f1b83fd44a051598`
- 重载：`sudo systemctl restart plugin_loader.service` → `active`，日志
  `2026-11-29T00:59:18Z [info] Decky MOD Manager unloading; no state changes on unload`
  → `plugin unloaded` → `2026-11-29T00:59:20Z [info] no migrations for schema 0.1.0-mvp`
  → `[info] Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))` → `plugin loaded`。
  **最后 60 行 Traceback 计数 0。**
- 设备上的 registry 实际文本：`on_detect": "E_EXTERNAL_MANAGER"`（旧值
  `E_EXTERNAL_MANAGER_READONLY` 出现 0 次）——**哈希相等只证明传输没坏，这句文本才是证据**
  （Round 84 的教训：后端打进错误目录时哈希照样全对）。
- 真机探针 `.decky-probe/r103_deck.py`：**8/8 PASS**
  - `status` 答、活动游戏 `Stardew Valley`、`error_codes` 答
  - **52 个码一个不少**
  - `planned` 分类仍恰好 2 个
  - `E_EXTERNAL_MANAGER_READONLY` 与 `E_NO_CONFIRM` 都不在表里
  - 恰好 4 个码带 `rollback_available`：`['E_OP_FAILED','E_RECOVERY_PENDING','E_ROLLBACK_FAILED','E_VERIFY_FAILED']`
  - 每个码都有 `message` 句子
- **探针本身错了一次（第 6 次同族错误）**：第一版第一层读
  `(r["result"] or {}).get("result")`，得到空 dict，6 项里 5 项 FAIL，且第 6 项
  `no invented code reached the table` **因为空集合而 PASS** ——这正是「前置条件静默
  失败的 PASS 比 FAIL 更危险」（Round 89b 的 V4 教训）。打印原始响应才看清：
  **Decky WS 的插件方法回复是 `{"type":1,"id":n,"result":{ok,code,message,detail,data}}`**
  ——信封在 `result` 那一层**直接展开**，不是 `result.result`。`.decky-probe/r96_deck.py`
  与 `r99_deck.py` 当时能过，是因为它们用递归 `find_status()` 找含 `loader_log`/`state`
  的 dict，绕开了这一层。

## 三十二、Round 104：描述符写了、没人读、面板还承诺了（2026-11-29 09:0x–09:2x UTC+8）

### 起点

Round 103 修了 `registry/loaders/smapi.json` 的 `on_detect`，并在那里写下一句
「this whole block is currently UNREAD」。那一句是一根线头：如果 loader 目录里有一个
没人读的键，可能不止一个。本轮把这个问题问到**每一个**键上。

### 审计

`.decky-probe/r104_desc_keys.py`：遍历 `registry/loaders/*.json` 与
`registry/games/*.json`，对每个键名在 `main.py` + `deckymod/*.py` 里找字符串出现。

```
TOTAL UNREAD KEY PATHS 131
```

131 个。但**判据故意宽**（「名字一次都没出现过」），而且这 131 个大量聚成块，所以
真正的问题是：哪些块**本来就不可能被读**，哪些块**承诺了别的东西**。

逐个分类的结果：

| 键块 | 判定 |
|---|---|
| `applies_to_platform` / `install_files` / `mod_root_template` / `state_mutator_ref` / `install_policy` | **参考文档**。`state_mutator_ref` 说 `"file_drop"`，而 `deckymod/engine.py` 直接 `from . import state_mutator` 用函数——没有「选一个 mutator」这回事，这个字段是给人读的说明。`install_policy: NEVER_INSTALL` 是给 review 看的。不改。 |
| `launch_requirements.*` | **真缺陷**（见下） |
| `external_manager.on_detect` | Round 103 已修（值 + `_note`） |
| `launch_requirements_note` | 说明文字，但它的**内容**正是那个缺陷的证词 |

### 真缺陷：四个描述符写了启动项模板，三句文案承诺面板会显示，而没有任何代码读它

`grep -rn "launch_options_template" --include=*.py --include=*.ts --include=*.tsx .`
→ **0 命中**（整个仓库）。

而声明它的有四份：

```
bepinex5.json          WINEDLLOVERRIDES="winhttp.dll=n,b" %command%
bepinex6_il2cpp.json   WINEDLLOVERRIDES="winhttp.dll=n,b" %command%
melonloader.json       WINEDLLOVERRIDES="version.dll=n,b" %command%
ue4ss.json             WINEDLLOVERRIDES="dwmapi.dll=n,b" %command%
xnvse.json             WINEDLLOVERRIDES="d3d9.dll=n,b" %command%
smapi.json             "${GAME_ROOT}/StardewModdingAPI" %command%
```

（六份，`smapi` 的是非 DLL-override 形态。）

承诺它的有三句，全是用户能看到的：

1. `registry/loaders/bepinex5.json` 的 `notes`：「Steam launch options are NEVER
   edited by the plugin — if the game needs WINEDLLOVERRIDES **the panel shows the
   text** and the user pastes it in Steam themselves.」
2. `deckymod/root_merge.py:933` 的 `_loader_confirm_text` 最后一行：`"Steam launch
   options are NOT edited. If the loader needs WINEDLLOVERRIDES, **the panel shows
   the text to paste yourself**."` —— 这句话**在执行确认安装 loader 的弹窗里**，
   下一屏就是用户要看那句话的地方。
3. `src/i18n/en.json` 的 `USER_LIMIT_LAUNCHOPTS`（每个用户自建游戏的限制列表都显示）：
   「…**the panel shows the text** and you paste it into Steam yourself.」

第 2 条尤其糟：它是**安装 loader 确认弹窗的正文**，说完「面板会显示那行文本」之后，
面板什么也没显示，然后就把 loader 装好了。

注意这**不是** Round 103 那种「码名不在表里」。这里数据是真的、用户真的需要它、
三处文案都算数——**只有中间那一段没接线**。

### 修法

1. `main.py:_loader_offers()` 的每行新增两个字段：
   ```python
   reqs = doc.get("launch_requirements") or {}
   template = str(reqs.get("launch_options_template") or "").strip()
   ...
   "launch_options_template": template,
   "needs_proton": bool(reqs.get("needs_proton")),
   ```
   计划里这句话是「engine 从游戏描述符取标记，这里只承载文本」——插件**仍然永不写**
   启动项（`launch_option_edit` 在所有描述符里都是 false，`USER_LIMIT_LAUNCHOPTS` 也
   这么说），它只把那行文本递到用户手上。
2. `src/types.ts` 的 `LoaderOffer` 加 `launch_options_template?: string` 与
   `needs_proton?: boolean`（带 Round 104 注释说明三句承诺）。
3. `src/index.tsx` 的 loader 行：
   ```tsx
   const opt = (ld.launch_options_template || "").trim();
   const optLine = opt
     ? "\n" + t("GS_LOADER_LAUNCH_OPT", "Steam launch options: {line}", { line: opt })
     : "";
   ```
   拼进 `sub`。**空模板不渲染任何东西**——不能为了一个没声明的 loader 多出一行
   「Steam launch options: 」。
4. i18n 450 → **451**（en / `zh-CN` 各加 `GS_LOADER_LAUNCH_OPT`：
   `"Steam launch options: {line}"` / `"Steam 启动项：{line}"`）。

### 新测试 `tests/test_loader_launch_options.py`（12 例）

四类：`TestTheDescriptorsStillDeclareIt`（4，含「至少三个描述符声明」与
「模板必须含 `%command%` 且无首尾空格」）、`TestTheBackendPassesItThrough`（3，AST 取
`_loader_offers` 里 `append` 的那个 dict 的键名；另含**反向**：「`deckymod/*.py` 里
除 `file_drop.py` 外不得出现 `launch_options_template`」——防止有人把它接成写入器）、
`TestThePanelShowsIt`（4）、`TestTheEmptyCase`（1）。

**这里有一个我自己造又被自己抓到的假通过**：第一版
`test_the_row_renders_the_template` 只断言 `launch_options_template` 与
`t("GS_LOADER_LAUNCH_OPT"` 出现在 `src/index.tsx` 里。变异「把 `+ optLine,` 删掉」
**存活**——因为字段名和键名仍在文件里被别处引用。补
`test_the_line_is_concatenated_into_the_rows_subtitle`（截取 `for (const ld of
loaders)` 到 `showListModal(` 之间那段，断言 `+ optLine` 在 `sub:` 之后、
`onActivate` 之前）后立刻抓住。

### 变异验证 `.decky-probe/r104_mutate.py`（7 个，零存活）

| 改坏什么 | 谁抓到 |
|---|---|
| `_loader_offers` 不再发 `launch_options_template` | `test_loader_offers_carries_the_template` |
| 不再读 `launch_requirements` | `test_it_reads_the_field_from_the_descriptor` |
| 面板不再拼那行（`+ optLine,` 删掉） | `test_the_line_is_concatenated_into_the_rows_subtitle`（**首轮 SURVIVED**） |
| 类型不再声明字段 | `test_the_type_declares_the_field` |
| 英文字串丢掉 `{line}` | `test_the_string_exists_in_both_languages` |
| `bepinex5.json` 删掉模板 | `test_the_bepinex_line_names_the_dll_override` |
| 空模板照样渲染 | `test_an_empty_template_renders_nothing` |

`SURVIVORS: []`（补上那条测试之后）。

**harness 翻车一次**：第一版 `shutil.copytree(REPO, BAK)` 撞上仓库根的
`tmpg7_5o_1s`（崩溃套件留下的 ACL 锁定树）→ `PermissionError: [WinError 5]`。
改成**只备份会被改的那 6 个文件**。这和 Round 86 的 harness 是同一个坑，
教训是：**变异 harness 只需要它要改的文件，抄整棵树只会抄到别人的残留。**

### 验证

- `Ran 1213 tests in 43.525s` / `OK (skipped=16)`（1201 → 1213）
- `tsc --noEmit` exit 0
- `rollup -c` exit 0，`dist/index.js` **254501 B**（253498 → +1003，
  sha256 `73006c58adf8b5169644c81dd97c20896b5df63d837b39c3fbbfba1002317030`）、
  `dist/index.js.map` **302097 B**（`8af7dafee33c9280e7da9975f71faf9d6ed85e5821cc2f4dccdeb5e508dfe71a`）
- `validate_i18n.py` → `EN_KEYS 451 / ZH_KEYS 451`、`USED_KEYS 347`、parity 空、
  `DATA_KEYS 11`、无 missing/empty
- `validate_p0.py` → `ALL_STATIC_CHECKS True`、`STRICT_LOOSENERS []`
- `validate_api_arity.py` → `BAD 0`
- `CRLF_FILES []`
- 产物核查：`GS_LOADER_LAUNCH_OPT` 5 次、`Steam launch options: {line}` 2 次、
  `Steam 启动项：{line}` 1 次、`launch_options_template` 2 次
- 全量跑有一条既有的 `UserWarning: Duplicate name: 'About/About.xml'`，来自
  `tests/test_mvp.py:342-343` **故意**写两次同名成员（测重复处理），与本轮无关

### 教训（写给下一个接手的自己）

1. **「这句话说得对」和「这句话有人做」是两件事。** 三处文案都写着「面板会显示」，
   三处都说得对，而没有任何代码做。检查承诺时要去数读者，不是去读文案。
2. **确认弹窗里的承诺尤其危险。** 它出现在用户即将动作的前一秒，读起来最像事实。
3. **变异 harness 只需要它要改的文件。** 抄整棵树会撞上别人的残留（`tmpg7_5o_1s`，
   第二次）。这和 Round 86 是同一条。
4. **一个字段名出现在文件里，不等于它被用上。** 第一版测试就是这么被绕过的——
   与 Round 92 的 `if (!m.present)` 同源：检查"出现"很容易，检查"拼接进最终字符串"
   才叫检查。

### 部署与真机验证（2026-11-29 09:15–09:16 UTC+8）

三样东西变了，三样都要传：

| 文件 | 新 sha256 | 大小 |
|---|---|---|
| `main.py` | `7edd6fed5f6afb83313595da1d47a83b1539a53fe7b52c0764f0f1160e7ab7a8` | — |
| `dist/index.js` | `73006c58adf8b5169644c81dd97c20896b5df63d837b39c3fbbfba1002317030` | 254501 B |
| `dist/index.js.map` | `8af7dafee33c9280e7da9975f71faf9d6ed85e5821cc2f4dccdeb5e508dfe71a` | 302097 B |

备份：`~/DeckyModManager-Archive/backups/dist-before-r104/`（旧 `f932f6c8…`）与
`backend-before-r104/main.py`（旧 `f4beef8d708bb41498cfb0c30d548a65bee2bdc4328d1de2d58cb93630a5ca63`）。

重载后 `plugin_loader.service` active，日志
`2026-11-29T01:15:38Z [info] Decky MOD Manager unloading; no state changes on unload` →
`plugin unloaded` → `01:15:40Z [info] no migrations for schema 0.1.0-mvp` →
`[info] Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))` → `plugin loaded`，
最后 40 行 Traceback 计数 0。

**真机探针 `.decky-probe/r104_deck.py` 走的是面板自己的那条路**（`game_setup(413150)` →
`data.loaders`），6/6 PASS：

```
  game_setup answered                                PASS  True
  the catalogue offers loaders                       PASS  n=3
  at least one loader carries a launch line          PASS  n=3
  every carried line ends in %command%               PASS
  the field is present on every row                  PASS
  needs_proton is a bool on every row                PASS
    melonloader        WINEDLLOVERRIDES="version.dll=n,b" %command%
    bepinex5           WINEDLLOVERRIDES="winhttp.dll=n,b" %command%
    bepinex6_il2cpp    WINEDLLOVERRIDES="winhttp.dll=n,b" %command%
```

**顺带记下一件事**：Stardew 只列出 3 个 loader，`smapi` 不在其中——因为
`_loader_offers` 只收带 `browse_url` 的描述符，而 `smapi.json` 没有。
所以 §B.22 的 B2（SMAPI 行显示非 DLL-override 形态）**在这台设备的这个游戏上看不到**，
要看需换一个用它当 loader 的游戏，或在描述符里补 `browse_url`。B2 因此比其他三条更难签。

### 没做到的

- **像素**：屏幕上多了两行（loader 行下面那行启动项文本），但**没在设备上看过**。
  已登记 `ACCEPTANCE.md` §B.22（B1–B3 全 `DEVICE`）。
- **`needs_proton` 传了但没人读**。现在它只是数据。要不要在 Proton 游戏上把
  「这个加载器需要 Proton」也说出来，是产品决定（开放项第 55 项）。
### 新增的开放事项

- **第 55 项**：`needs_proton` 已经传到了面板，但没有读者。要不要在 Proton 游戏上把
  「这个加载器需要 Proton」也说给用户，是产品决定。
- **第 56 项**：131 个未读键里另外 ~126 个被我判定为「参考文档」。**那是判断不是代码
  事实**——和 Round 99 第 43 项（三个「描述性」能力）同一类。要变成事实需要给每个块
  写一句「为什么没人读是对的」，并让测试解析它（Round 99 `GATED_ELSEWHERE` 那套）。
- **第 57 项**：`smapi.json` 没有 `browse_url`，所以它永远不出现在 `_loader_offers` 里，§B.22
  的 B2 在 Stardew 上签不到。要么给它补一个 `browse_url`，要么承认「面板只对能打开下载
  页的 loader 说话」是有意的——这是产品决定，写清楚比改代码更要紧。

- **131 个未读键里只处理了一个块**。其余判定为参考文档，但**那个判定是我做的，
  不是代码事实**——和 Round 99 第 43 项同类（开放项第 56 项）。

## 三十三、Round 105：描述符声明了路径，`resolve()` 只认其中四个

### 起点

HEAD `edebb78`。Round 104 审的是「键有没有读者」，这一轮换个角度问同一类问题：
**一个键有读者，但读者读的是不是描述符里那一份？**

### 怎么发现的

`deckymod/paths.py:154` 有一行 `_LAYOUT_PLACEHOLDERS = ("GAME_ROOT", "HOME", "XDG_CONFIG")`，
而 `_layout_value` 只被调用四次：

```
317  r.mod_root        = _layout_value(layout, "mod_root", ...)
318  r.staging         = _layout_value(layout, "staging", ...)
319  r.quarantine_root = _layout_value(layout, "quarantine", ...)
324  r.disabled_root   = _layout_value(layout, "disabled", ...)
```

描述符的 `paths` 块一共声明 **14** 个键。也就是说十个没有读者——其中 `journal`/`snapshots`/
`game_root`/`proton_prefix`/三个 `*_note` 是**有意的**（见 `EXEMPT`），但
**`state_file` 与 `state_staging` 不是**。

`resolve()` 的第 8 步原来是这样：

```python
cfg_dir = os.path.join(r.xdg_config, "unity3d", "Ludeon Studios",
                       "RimWorld by Ludeon Studios", "Config")
r.state_file = os.path.join(cfg_dir, "ModsConfig.xml")
r.state_staging = os.path.join(cfg_dir, ".decky-staging")
```

RimWorld 的路径**写死在代码里**，而 `registry/games/rimworld.json` 的 `paths.state_file`
写着同一个路径。两边恰好一致，所以六年没有症状——**这正是它能活下来的原因**，
也是 Round 99 那两条锁的同一个形状。

### 运行时证据（不是读代码得出的）

`.decky-probe/_r105_probe.py` 用 `tests/test_mvp.py` 的合成树，把**故意写错**的路径塞进
`descriptor_paths`：

```
BOGUS descriptor says /nowhere/BOGUS.xml      (修前)
resolve() answers   .../xdg/unity3d/.../Config/ModsConfig.xml
DESCRIPTOR WINS?    False

mod_root   descriptor wins? True
staging    descriptor wins? True
quarantine descriptor wins? True
```

**四个键用描述符的值，两个键不用。** 修后同一探针：

```
BOGUS       state_file   = 
owhere\BOGUS.xml          ← 描述符赢了
BOGUS       state_staging= 
owhere\BOGUS-staging
```

### 修法

`deckymod/paths.py` 新增 `_state_paths(layout, game_root, user_home, xdg_config) -> tuple`，
第 8 步改为调用它。三条规则：

1. 描述符声明了就展开并使用（`_expand_layout`，与四个文件夹键同一套展开器）。
2. 没声明就退回原来的字面量——**每个不声明这两个键的描述符逐字节不变**。
3. 只声明 `state_file` 而漏了 `state_staging` 时，staging 落在**state file 的同级目录**，
   因为原子替换不能跨文件系统，而「文件旁边」是唯一恒成立的答案。

`${TXN_ID}` 出现在这两个键里是显式拒绝的（`E_PATH_INVALID`，detail 含 `misplaced` 与键名）。

### 测试 `tests/test_path_placeholders.py`（14 例）

四类：

- `TestTheScanFindsBothSides`（3）：≥12 个键、读者扫描非空、`READ` 与 `EXEMPT` 不相交且
  `READ` 里每个键都真被某份描述符声明。
- `TestEveryDeclaredKeyIsAccountedFor`（2）：**核心**——每个 `paths` 键要么在 `READ`
  里、要么在 `EXEMPT` 里；两边都不在就红。
- `TestTheExemptionsAreLoadBearing`（3）：每条豁免的 `why` 必须是
  `<file>.py:<symbol>() -- reason` 形状、文件存在、**该文件真的 `def` 了那个符号**、
  且该键真被声明（否则删掉豁免）。
- `TestTheDescriptorValueIsTheOneThatWins`（6）：**行为**——故意写错的 `state_file` 必须
  被返回、`state_staging` 同理、只给 file 时 staging 跟随它、两个都不给时退回旧路径、
  货架描述符仍解析到 `ModsConfig.xml`、`${TXN_ID}` 被拒。

### 变异 6 个，零存活

```
BASELINE rc=0 OK
caught revert the fix: resolve() ignores the declared state_file        FAILED (failures=3)
caught declare a state file but let staging drift to the hard-coded folder FAILED (failures=1)
caught stop rejecting a stray ${TXN_ID} in a state path                 FAILED (failures=1)
caught drop state_file from the READ list                               FAILED (failures=1)
caught quietly exempt a key that is actually unread                     FAILED (failures=1)
caught make an exemption reason name a symbol that does not exist       FAILED (failures=1)
SURVIVORS: []
```

**其中一条两次才杀死，值得记下来**：`stop rejecting a stray ${TXN_ID}` 首轮存活，
因为删掉守卫后 `_expand_layout` 仍然会拒绝它（没有匹配的替换）——两种写法都通往
`E_PATH_INVALID`，是一枚**近乎等价的变异**。第一版补救是断言 detail 里含 `TXN_ID`，
**又存活**，因为路径字符串本身就带着 `TXN_ID`。真正有区别的是措辞与键名：

```
GUARD  : misplaced ${TXN_ID} in descriptor state_file: '/g/M-${TXN_ID}.xml'
FALLBK : unknown placeholder in descriptor path: '/g/M-${TXN_ID}.xml'
```

改变断言为「含 `misplaced`」+「含 `state_file`」后才抓住。**这条守卫买到的东西就是
这句话**——没有它，描述符作者会去找一个不存在的拼写错误。

### 验证

`Ran 1227 tests in 43.448s` / `OK (skipped=16)`（1213 → 1227）。
`tsc --noEmit` 0。`rollup -c` 0，`dist/index.js` **254501 B** /
`73006c58adf8b5169644c81dd97c20896b5df63d837b39c3fbbfba1002317030`、
map 302097 B / `8af7dafee33c9280e7da9975f71faf9d6ed85e5821cc2f4dccdeb5e508dfe71a`
——**与 Round 104 逐字节相同**，本轮只改一个 `.py`，`src/` 一字节没动，两个 bundle 不重传。
`validate_i18n.py` `DATA_KEYS 11` / `EMPTY_* []`；`validate_p0.py` `ALL_STATIC_CHECKS True`；
`validate_api_arity.py` `BAD 0`。

### 教训

1. **「有读者」和「读的是描述符那一份」是两个问题。** Round 104 数的是读者，这一轮数的是
   读者读的东西。一个键完全可以有读者，而读者读的是写死的常量——于是描述符变成注释。
2. **两边碰巧一致时，注释和事实长得一模一样。** 六年没症状不是证据。
3. **近乎等价的变异要先证明它不是等价的。** 首轮存活不等于测试弱；但也不等于测试强，
   得把两种实现的输出打出来对比，才知道那条断言该盯哪里。

### 部署与真机验证（2026-11-29 09:31–09:33 UTC+8）

只改 `deckymod/paths.py` 一个文件，`src/` 一字节没动 → **两个 bundle 不重传**
（设备仍是 `73006c58…` / 254501 B，与 Round 104 相同）。备份
`~/DeckyModManager-Archive/backups/deckymod-before-r105/paths.py`（旧
`d927ae0ac5f260265679f4f34d8da92177c6a9084802466c96718cc68e6b94f9`）。

设备新文件 `206c56c34fcb5e2bb668b495e3dc857412642c7ca9849eeff23f02592627834f`（17729 B），
与本地一致；设备上 `grep -c misplaced` = **2**（那条守卫与它的注释）——哈希只证明传输没坏，
这行文本才是守卫真的在设备上的证据。

重载：`2026-11-29T01:31:57Z [info] Decky MOD Manager unloading; no state changes on unload`
→ `plugin unloaded` → `01:31:59Z [info] no migrations for schema 0.1.0-mvp`
→ `[info] Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))` → `plugin loaded`。
日志里 2 处 `Traceback` 都在第 237 行（`2026-11-16T10:11:19Z`）与第 536 行
（`2026-11-20T15:38:03Z`），**最近 60 行零**。

**探针走不能走的那条路，学到两件事**：

1. `.decky-probe/r105_deck.py` 想用 `switch_game("rimworld")` 切过去读 `status()`，被
   `E_CAPABILITY_DISABLED` 拒绝——**RimWorld 描述符的 `status` 是 `planned`，gate 不允许
   切过去**。所以 RimWorld 的这条代码路径**在面板上根本走不到**，只能离线验。
2. 探针顺手又踩了「host 写错」：Decky 只监听 loopback，脚本是从 Deck 上跑的，
   `HOST` 必须是 `127.0.0.1:1337` 而不是局域网 IP。

改成 `.decky-probe/r105_deck2.py`——**从设备上已安装的包 import `deckymod.paths`**，
直接调那个纯函数，13 项断言全 PASS：

```
  the installed paths.py has _state_paths              PASS
  resolve() calls it                                   PASS
  the hard-coded cfg_dir is gone                       PASS
  rimworld declares a state_file                       PASS  ${XDG_CONFIG}/unity3d/.../Config/ModsConfig.xml
  the declared path wins                               PASS  /home/deck/.config/unity3d/.../ModsConfig.xml
  it is the descriptor's own path, not a guess         PASS  同上
  staging sits beside the state file                   PASS  .../Config/.decky-staging
  a different declared path is followed                PASS  /G/SOMEONE-ELSES.xml
  staging follows it too                               PASS  /G/.decky-staging
  no declaration falls back to ModsConfig.xml          PASS  .../Config/ModsConfig.xml
  fallback staging is .decky-staging                   PASS  .../Config/.decky-staging
  a stray ${TXN_ID} is refused                         PASS  E_PATH_INVALID
  the refusal names the key and the variable            PASS  misplaced ${TXN_ID} in descriptor state_file: ...
RESULT 13/13 PASS
```

**探针自己错了第一次**：想做「换一个 state_file」的用例时，我是
`bogus = dict(layout)` 再改一个键——**RimWorld 的 `layout` 里本来就声明了 `state_staging`**，
于是它继续用那个声明值，断言「staging 跟着走」失败。修法是干脆只给 `state_file`
一个键，测的正是「描述符只声明了一个、另一个该跟着它」这条规则。
**把别人的完整对象复制过来再改一格，测的往往不是你以为的那一格。**

设备清理：`/tmp/r105_deck.py`、`/tmp/r105_deck2.py` 已删；`active_game` 仍是 `stardew`；
`plugin_loader.service` active。

### 没做到的

- **像素**：这一轮没有任何可见变化，`docs/ACCEPTANCE.md` 因此不新增条目。
- **只查了 `paths` 块**。`mod_package`、`loader_detection`、`conflicts` 里的 `${...}` 模板
  与读取它们的代码同样没做过这层比对。登记为开放项。
- **`_LAYOUT_DEFAULTS` 里的 `disabled` 没有任何描述符声明**，永远走默认值。这是有意的
  （四个内置游戏都不需要单独的禁用区），但下一次有人要改它时得先知道。

---

## 三十四、Round 106：一个以错误码开头、后面接着散文的配置值

### 起点

HEAD = `531c854`（Round 105 已部署已推送）。工作树只有 `?? live-translator/`。

Round 105 结束时留了一句话：`paths` 块审完了，但 `mod_package`、`loader_detection`、
`conflicts` 里的 `${...}` 与读取它们的代码同样没做过这层比对。这一轮从
`loader_detection` 开始——但审的不是占位符，是**读者读到的值本身**。

### 怎么发现的

`registry/games/stardew.json` 的 `loader_detection` 有 11 个键。逐个数读者
（`main.py` + `deckymod/*.py` 里的字符串命中）：

```
appid 27 / external_manager_markers 2 / handover 18 / launch_options_must_already_be_set 2
launcher_token 2 / loader_log 3 / on_external_manager 0 / on_missing_launcher 1
patterns 3 / running_detection 1 / running_process_markers 1
```

`running_detection` 与 `running_process_markers` 是间接读取的——
`deckymod/smapi.py` 里 `cfg = det.get("running_detection") or {}` 之后
`markers = det.get(cfg.get("markers") or "running_process_markers")`，所以两个都有读者。
`launch_options_must_already_be_set` 在 `deckymod/smapi.py:307` 与 `:469` 被读。

**只有 `on_external_manager` 零读者**：`grep -rn "on_external_manager" main.py deckymod/
src/ tests/` → 一处都没有。`git log -S` 定位到它自 `6ef64f6`（Round 39，2026-11-17）就在。

零读者本身是 Round 104 已经处理过的那类问题。但这一轮的发现不在「有没有读者」，
而在**这个值本身是什么**：

```json
"on_external_manager": "E_EXTERNAL_MANAGER (read-only mode)"
```

**这不是一个错误码。** `deckymod/errors.py` 的 `ModError.__init__` 是精确匹配查表：

```python
if code not in ERRORS:
    code = "E_UNKNOWN"
    if not detail:
        detail = "Unknown error code."
```

实测两句，一行是证据：

```
ModError("E_EXTERNAL_MANAGER (read-only mode)").code == "E_UNKNOWN"
ModError("E_EXTERNAL_MANAGER (read-only mode)").detail == "Unknown error code."
ModError("E_EXTERNAL_MANAGER").code == "E_EXTERNAL_MANAGER"
```

所以这个键**今天无害，明天有毒**：若有人把它接上，用户会在一个句子写得清清楚楚的条件上
看到「An unexpected error occurred. See the log for details.」，而真正的原因（另一个
mod 管理器占着 `Mods/`）会消失。括号里那几个词想表达的东西，`E_EXTERNAL_MANAGER`
自己的 message 已经用完整句子说过了。

### 为什么一直没被发现

Round 103 的审计用 `CODE_ANY_RE = re.compile(r'"(E_[A-Z0-9_]+)"')` 做 `fullmatch`。
这个值不匹配——于是 `_columns` 把它当成普通字符串**静默跳过**：它既不算「有码」，
也不触发「无码」的任何告警。**扫描器只认识完整的东西，而缺陷的形态是「几乎完整」。**

### 范围

用 `_LEADING_CODE = re.compile(r"^\s*(E_[A-Z0-9_]+)")` 扫全部 `registry/**/*.json` 的
字符串值 → **恰好 1 个**，就是这个键。

同一次扫描另外列出 15 个「提到码但不是码」的字符串（`loaders_note`、
`conflict_policy/file_collision_note`、`known_limitations/1`、`capability_gate/note` 等）。
它们都在散文位置、**属正常**。所以规则不能是「出现码名就报」，只能是「**以码名的形状开头
却又不等于它**」。`\s*` 的前导容错也留着——JSON 里加个空格是合法的，而
`ModError` 的查表不会替你去空格。

### 修了什么

`registry/games/stardew.json` 的 `loader_detection`：

```json
"on_external_manager": "E_EXTERNAL_MANAGER",
"on_external_manager_note": "What the engine raises when external-manager markers are
  found in Mods/. Round 106: this value used to read 'E_EXTERNAL_MANAGER (read-only mode)'
  -- the parenthetical made it not a code, so ModError's exact-match table lookup would
  have missed and rewritten it to E_UNKNOWN ('An unexpected error occurred') with the
  reason lost. The parenthetical was describing the consequence, which the code's own
  message already says in a full sentence. No shipped code reads this key:
  deckymod/smapi.py:290 raises E_EXTERNAL_MANAGER unconditionally, on purpose
  (Round 53 -- a descriptor must not be able to weaken an unconditional refuse)."
```

用 `collections.OrderedDict` 重建以把 note 紧跟在键后面。`git diff --stat` = **2 增 1 删**。
文件 19184 B。

### 测试（`tests/test_error_reachability.py`，14 → 24 例）

新增模块级 `_LEADING_CODE`、`_strings(node, key)`（遍历所有字符串值并带路径——
与 `_columns` 分开，因为 `_columns` 只产出「是码」的值，扫不到 near-miss 就永远
发不出告警）、`_code_shaped_values(raw, where)`（被判为缺陷的值的清单；抽成函数是
为了让测试能喂合成数据）。

新增 `class TestAValueThatLooksLikeACodeMustBeOne`，五例：

- `test_no_registry_value_starts_with_a_code_and_keeps_talking` —— 真实数据必须空
- `test_the_scan_can_still_fail` —— 喂 `{"a": {"k": "E_EXTERNAL_MANAGER (read-only mode)"}}`
  必须返回 1 条；喂裸码必须空
- `test_the_rule_ignores_surrounding_whitespace` —— `"  E_MANAGER (x)"` 必须被抓；
  `CODE_ANY_RE.fullmatch('"  E_EXTERNAL_MANAGER"')` 必须 `None`
- `test_a_code_shaped_value_would_really_become_unknown` —— **行为**，不是读源码
- `test_the_key_that_used_to_be_wrong_is_now_a_real_code` —— 钉住修复；要求值必须是裸码、
  必须带 `on_external_manager_note`、后端必须仍自己 `raise ModError("E_EXTERNAL_MANAGER"`、
  且后端**完全不含** `on_external_manager` 这个字符串

两处自伤：

1. `_backend_source()` 剥注释后用 `" ".join` 重建，所以 `raise ModError("E_EXTERNAL_MANAGER"`
   在它里面是 `raise ModError ( "E_EXTERNAL_MANAGER"` —— `assertIn` 必红，而且失败消息会把
   整段 14 KB 源码打出来。改用 `assertRegex` + `\s*`。
2. docstring 里写 `"""` 包着 `\s*` 触发 `SyntaxWarning: invalid escape sequence`，
   改成 `r"""`。

### 变异（`.decky-probe/r106_mutate.py`，6 个，最终零存活）

```
BASELINE rc=0 OK
caught put the parenthetical back in the descriptor         FAILED (failures=2)
caught delete the note that explains the unread key         FAILED (failures=2)
caught let the descriptor switch the refusal off            FAILED (failures=1)
caught make the leading-code walker blind to nesting        FAILED (failures=3)
caught stop stripping the leading whitespace in the rule    FAILED (failures=1)
caught drop the prose-comparison from the rule              FAILED (failures=2)
SURVIVORS: []
```

第一轮跑出来是 **3 个存活**，三条原因各不相同，都值得记：

1. **`let the descriptor switch the refusal off` —— 真缺口。** 我的断言是
   `assertNotRegex(backend, r'det\s*\.\s*get\s*\(\s*"on_external_manager"')`，它只认识
   `det.get(` 这一种拼法。变异写成
   `(d.get("loader_detection") or {}).get("on_external_manager")` 就绕过去了。
   修法不是加一条正则，是换命题：**这个键在后端出现 0 次**。一个没有读者的键，
   没有「第几种拼法」可言。

2. **`stop stripping the leading whitespace in the rule` —— 真缺口，但形态不同。**
   把 `^\s*(E_...)` 改成 `^(E_...)` 之后真实数据仍然全绿，因为**没有一个出厂值带前导空格**
   （实测 `LEADING-SPACE count 0`）。这是「防御性代码没有对应用例」的典型：删掉它，
   测试毫无反应，直到某天有人给 JSON 值加了个空格。修法是补
   `test_the_rule_ignores_surrounding_whitespace`，用合成数据让它承重。

3. **`drop the prose-comparison from the rule` —— anchor 失效（SKIP）。**
   代码已重构成 `_code_shaped_values`，anchor 里的缩进是 8 空格，实际是 8 空格但
   变量名与上下文变了。我用脚本从**真实文件字节**切出 anchor 才命中。
   **`SKIP` 不是通过**——这一条已经第 4 次出现，harness 把「没找到」算作 survivor 是
   对的，但它需要我更认真地对待。

### 验证

```
Ran 1233 tests in 45.797s
OK (skipped=16)
```

`tsc --noEmit` exit 0。`rollup -c` exit 0，`dist/index.js` **254501 B** /
`73006c58adf8b5169644c81dd97c20896b5df63d837b39c3fbbfba1002317030`、
`dist/index.js.map` **302097 B** /
`8af7dafee33c9280e7da9975f71faf9d6ed85e5821cc2f4dccdeb5e508dfe71a`
—— **与 Round 105 逐字节相同**（只改 `registry/` 与测试，`src/` 未动，
registry 是运行时数据不进 bundle）。

`validate_i18n.py` → `EN_KEYS 451 / ZH_KEYS 451`、`EN_MINUS_ZH []`、`ZH_MINUS_EN []`、
`ERROR_CODES 52`、`USED_BUT_MISSING_EN/ZH []`、`DATA_KEYS 11`、`DATA_KEYS_MISSING_EN/ZH []`、
`EMPTY_EN/ZH []`。
`validate_p0.py` → `PUBLIC_RPC_COUNT 30`、`ALL_STATIC_CHECKS True`。
`validate_api_arity.py` → `BAD 0`。`CRLF_FILES []`。

### 教训（写给下一个接手的自己）

1. **「这个值有没有读者」和「这个值本身对不对」是两个问题。** 上一轮问前者，
   这一轮问后者，两次都在同一个文件里。`on_external_manager` 零读者，所以它对不对
   今天都不影响任何行为——**而无读者的配置值是唯一一类可以错很久都没人喊的东西**。

2. **扫描器只认识完整的东西，缺陷的形态常常是「几乎完整」。** Round 103 的
   `CODE_ANY_RE.fullmatch` 要求两端都是引号，于是 `"E_X (说明)"` 两边都不落。
   加一条 `^\s*(E_[A-Z0-9_]+)` 的新判据就抓到了，**而且全仓库只此一处**。

3. **防御性容错没有对应用例时，删掉它测试不会响。** `^\s*` 那三个字符是
   「真实数据不会出现、但写出来就该容忍」的那一类。这类代码需要**合成数据**的用例，
   而不是更多真实数据的断言。

4. **一个没有读者的键，没有「第几种拼法」可言。** 断言「后端不以某一种写法读它」
   只能防住你想到的那一种写法。断言「这个字符串在后端不存在」才是命题本身。

### 没做到的

- **像素**：这一轮没有任何可见变化（`on_external_manager` 无人读，改值不改变运行时行为），
  `docs/ACCEPTANCE.md` 因此不新增条目。
- **只审了 `loader_detection` 一个块**。`mod_package`、`conflicts`、`capabilities`
  里的字符串值同样没有做过「以码名开头却不等于码名」这层检查；同一份规则可以套过去，
  但这一轮只跑了全 registry 一遍（结果只有 1 处），没有为每个块单独建断言。
- **`on_external_manager` 仍然零读者**（开放项第 53 项）。这一轮只把它从
  「有毒的值」修成「无害的值」，没有决定它该被接上还是该被删掉——那是产品决定。

### 新增的开放事项

- **第 58 项**：这条规则只扫 `registry/**/*.json` 的字符串值。同样的「以码名开头却
  不等于码名」形态也可能出现在**别处**：`src/i18n/*.json` 的值、Python 里的常量
  字符串、`src/types.ts` 的字面量联合类型。这一轮没扫那些地方——`registry` 是唯一
  一个「值会被直接当成码用」的地方，但那是我的判断，不是代码事实。
- **第 59 项**：`on_external_manager` 现在无害且无读者。它要么该被接上（让描述符能
  决定这个键说什么，但那与 Round 53 的「描述符不能削弱无条件拒绝」直接冲突），
  要么该被删掉（它存在的六年里从没影响过任何行为）。留着不加判断，下一个人会以为
  它是活的。

### 部署与真机验证（2026-11-29 09:57 UTC+8）

只改 `registry/` 与测试，`src/` 未动 → **两个 bundle 逐字节不变，不重传**；
但 `py_modules/registry/games/stardew.json` 必须传（它不进 bundle）。

- 设备原文件：`7734fc2c0673d73c7fa1fc0b7a7001cc0ad6fb529034e94e4ca2f9f4e52308c5`
  （18538 B）。备份到 `~/DeckyModManager-Archive/backups/registry-before-r106/`。
- 部署后：`2ec6e6a965b1569dda32277e2b71a35d25330540dadd4f73b2f16f6dd4d302ea`
  （19184 B），与本地逐字节一致。`grep -c on_external_manager_note` = **1**。
- 重载：`2026-11-29T01:57:07Z [info] Decky MOD Manager unloading; no state changes on unload`
  → `01:57:09Z [info] no migrations for schema 0.1.0-mvp`
  → `[info] Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))`
  → `plugin loaded`。`systemctl is-active` = `active`，零 traceback。
  日志里 `01:32:47Z [info] _run refused: E_CAPABILITY_DISABLED: rimworld status=planned is
  not installable` 是 Round 105 探针留下的历史记录，不是本轮。
- **`.decky-probe/r106_deck.py` 5/5 PASS**：`status still answers`、
  `the descriptor still parses`（`'Stardew Valley'`）、`still 52 codes`、
  `E_EXTERNAL_MANAGER is still one of them`、`E_UNKNOWN is still one of them`。
- **行为证据（在设备上、用已装文件算的，不是读源码猜的）**：

  ```
  SHIPPED VALUE 'E_EXTERNAL_MANAGER'
  RAISED CODE   'E_EXTERNAL_MANAGER'
  OLD FORM CODE 'E_UNKNOWN' 'Unknown error code.'
  ```

  第二行与第三行是同一台设备、同一个 `errors.ModError`，只差文件里那几个字。
  **这张表就是这一轮的全部意义。**
- 清理：`/tmp/r106_deck.py`、`/tmp/stardew_r106.json` 已删。`active_game` 仍 `stardew`。

---

## 三十五、Round 107：一个通配符，六年里只匹配过它自己

### 起点

HEAD = `f2bda38`（Round 106 已部署已推送）。第 58 项说 Round 106 的规则只扫了
`registry/**/*.json` 的字符串值。这一轮先确认了那个方向真的干净
（`src/i18n/*.json` 零近失、`ERR_*` 键全部指向表里存在的码），然后换了个方向——
**同一个文件里，别的东西也有「声明了但没有执行」的形状**。

### 怎么发现的

`registry/games/cyberpunk.json` 的 `paths.protected` 从第一次提交起就写着：

```json
"protected": ["archive/pc/content", "archive/pc/ep1", "engine",
              "bin/x64/Cyberpunk2077.exe", "bin/x64/*.dll",
              "r6/cache", "tools"]
```

`bin/x64/*.dll` 是个通配符。`deckymod/root_merge.py` 的 `_is_protected` 长这样：

```python
if pl.endswith("*"):
    if low.startswith(pl[:-1]):
        return True
elif low == pl or low.startswith(pl + "/"):
    return True
```

`bin/x64/*.dll` 的星号**不在末尾**，所以走的是 `elif` 分支——拿它跟目标做
**字符串相等或前缀比较**。于是实测：

```
bin/x64/*.dll              protected True    ← 通配符字符串本身
bin/x64/version.dll        protected False   ← 它本来要保护的 dll
bin/x64/some.dll           protected False
```

**这条守卫六年里保护过的唯一对象是它自己的字面写法。**

### 为什么一直无害，以及为什么还是该修

`bin/x64/version.dll` 不在任何声明的写根里（写根是 `archive/pc/mod`、`mods`、
`bin/x64/plugins`、`r6/scripts`、`red4ext`），所以它更早一步就被
`_in_write_roots` 拒成 `unrouted` 了。**换成 Round 106 的话：这个值错了，今天没有
后果，而有人哪天放宽写根的那天就会有后果。**

而且有一个更近的漏洞：`bin/x64/plugins` 是写根，所以
`bin/x64/plugins/winhttp.dll` 是**合法安装目标**——如果那条通配符按 `fnmatch` 的语义
实现，它会吞掉这个合法目标。

### 最诱人的修法是错的

```
fnmatch.fnmatch("bin/x64/plugins/winhttp.dll", "bin/x64/*.dll")  ->  True
```

`fnmatch` 的 `*` **跨 `/`**。用它「修好」这条通配符，等于让 `bin/x64/*.dll` 覆盖
`bin/x64/plugins/` 下面的一切——**把一个从不生效的守卫换成一个误伤合法安装的守卫**。
通配符必须只匹配一个路径段。

### 修法

`deckymod/root_merge.py` 新增 `_protected_matches(pattern, target)` 静态方法，
`_is_protected` 改成遇到带 `*` 的条目就交给它：

* 按 `/` 切成段，**段数必须相等**（`bin/x64/*` 不能匹配 `bin/x64/a/b.dll`）
* `*` 独占一段 → 匹配任意一段
* 段内带 `*`（如 `*.dll`）→ 按固定片段锚定首尾，中间片段按序出现
* 大小写不敏感（与其余守卫一致）
* 无星号的条目**一层不变**，仍走原来的相等/前缀分支

**为什么段数必须相等**：让结尾的 `*` 吞掉剩余段是最自然的写法，但那样
`bin/x64/*` 就会匹配 `bin/x64/plugins/winhttp.dll`，而 `bin/x64/plugins` 是写根。
想要「这一层以下全部」应该写成不带星号的目录条目——那条分支本来就是前缀匹配。

### 测试（新建 `tests/test_protected_globs.py`，15 例）

五类：

* `TestTheMatcherItself`（8）：一段一个星、星不跨 `/`、扩展名仍然要对、结尾星、
  中间星、裸星段、模式比目标长、大小写
* `TestPlainEntriesAreUnchanged`（3）：目录覆盖内容、`archive/pc/contentious` 不被
  `archive/pc/content` 命中、精确文件条目
* `TestTheGuardIsWiredThroughIsProtected`（2）：纯函数再好，`_is_protected` 不调用
  它就等于没写——其中一条**拿真实的 cyberpunk 描述符**验
* `TestEveryGlobInEveryDescriptorIsOne`（2）：扫描全部描述符，任何带 `*` 的
  `protected` 条目都必须能匹配一个把星号替换掉的具体路径；另一条断言扫描非空

**第一版两条失败，两条都是我的错**：

1. `test_a_trailing_star_matches_an_extensionless_prefix` 断言
   `m("bin/x64/*", "bin/x64/sub/anything.dll")` 为 `False`，实际为 `True`——
   因为我当时按「段数 ≥」实现。这条断言就是我要的行为，于是把实现改成段数相等。
2. `test_no_protected_entry_is_a_silent_literal` 用 `m(e, e)` 判断「是否被当作
   字面量」，而 `bin/x64/*.dll` 匹配自己**是正常的**（星号可以匹配含星号的段）。
   改成「把星号替换成 `PROBE` 之后必须匹配」——那才是「被当字面量」的反面。

### 变异（`.decky-probe/r107_mutate.py`，7 个，零存活）

```
BASELINE rc=0 OK
caught let a star cross a slash (i.e. use fnmatch)          FAILED (failures=1)
caught go back to startswith for globs                      FAILED (failures=2)
caught make _is_protected ignore globs again                FAILED (failures=2)
caught drop the extension anchor from a segment pattern     FAILED (failures=1)
caught let a bare * match nothing                           FAILED (failures=2)
caught make the matcher case-sensitive                      FAILED (failures=1)
caught break the descriptor scan so it finds no stars       FAILED (failures=1)
SURVIVORS: []
```

### 验证

```
Ran 1248 tests in 52.510s
OK (skipped=16)
```

`compileall` 0、`tsc --noEmit` 0、`rollup -c` 0。
`dist/index.js` **254501 B** / `73006c58adf8b5169644c81dd97c20896b5df63d837b39c3fbbfba1002317030`
—— **与 Round 104/105/106 逐字节相同**（只改 `deckymod/root_merge.py` 与测试）。
`validate_i18n.py` 两字典对齐、`validate_p0.py` `ALL_STATIC_CHECKS True`、
`validate_api_arity.py` `BAD 0`、`CRLF_FILES []`。

### 教训（写给下一个接手的自己）

1. **`*` 有两种坏法：只认末尾，或者哪都认。** 前者让守卫变成字面量，后者让守卫
   吃掉写根。中间那条线是「一个段」。
2. **通配符的测试必须包含一个「不该匹配」的用例。** 只写「该匹配的都匹配了吗」，
   `fnmatch` 也能全绿。
3. **一条从不生效的守卫和一个没有守卫的地方，测试看起来一模一样。** 这是 Round 106
   的同一句话，换了个对象——那次是配置值，这次是匹配逻辑。
4. **先问「这个错今天有没有后果」，再决定修法的激进程度。** 这条通配符今天无害，
   所以修法可以是保守的（段匹配）；如果它今天在误伤，就需要更大的改动。

### 没做到的

- **像素**：没有任何可见变化（`protected` 只在安装路由时用，而那条 dll 本来就被
  写根拒了）。`ACCEPTANCE.md` 不新增条目——**连续第五轮**。
- **只审了 `paths.protected`**。`safety.never_touch`（同一个 cyberpunk 描述符里，
  含 `bin/x64/*.exe` 与 `bin/x64/*.dll` 两条）**整个块零读者**；`mod_package.manifest_globs`
  有读者且用的是 `fnmatch`（`deckymod/manifest.py:351/462/602`），语义与这里不同——
  那边跨不跨 `/` 需要单独确认。
- **`safety` 块整体没被审**：`never_write_outside` 是一句自然语言，`never_touch` 是
  一份没人读的清单，`overwrite_requires_backup` 有真实实现（备份机制）。三件东西放在
  同一个块里，看起来像一个统一的安全策略，实际上是「一条注释 + 一张清单 + 一个真有
  的功能」。

### 新增的开放事项

- **第 60 项**：~~`registry/games/cyberpunk.json` 的 `safety.never_touch` 零读者~~
  **Round 108 已处理**：它确实是零读者，但它的内容和 `paths.protected`（唯一被读的那份）
  双向漂移了六年。已把两份对齐，并让 `tests/test_safety_block_alignment.py` 要求两者命名
  同一个集合。它仍然是零读者——这没关系，它现在的角色是「给人看的镜像」，而这个角色本身
  由测试守着。
- **第 61 项**：`mod_package.manifest_globs`（`deckymod/manifest.py:351` 用 `fnmatch`
  或类似语义）与 `paths.protected` 现在**有两套通配符语义**。要不要统一，取决于
  `manifest_globs` 那边是否有「不该跨 `/`」的条目——没查。
- **第 62 项**：~~`safety` 块把三种东西放在同一个对象里，没有机器可读的形状~~
  **Round 108 部分处理**：分类现在写进了 `tests/test_safety_block_alignment.py` 的
  `SAFETY_KINDS` 表（`switch` / `prose-only` / `description` / `mirror`，每项一行注释说明
  代码位置），而「新键不分类就红」让这张表不会悄悄过期。但它仍然是**测试里的表**，
  不是 JSON 里的字段——见第 64 项。


### 部署与真机验证（2026-11-29 10:11–10:12 UTC+8）

只改 `deckymod/root_merge.py` 与测试，`src/` 未动 → **两个 bundle 逐字节不变（254501 B /
`73006c58…`），不重传**；只传一个 `.py`。

- 本地/设备 sha256 **`2cdb4b6fee2de86238699de4438ff7e77a4066286f5d582a986a51266a9b268d`**
  （58464 B）。备份到 `~/DeckyModManager-Archive/backups/deckymod-before-r107/`。
- `grep -c _protected_matches` = **2**（定义 + 调用各一次）——哈希只证明传输没坏，
  这行计数才是「新代码真的在那儿」。
- 重载：`2026-11-29T02:11:53Z [info] Decky MOD Manager unloading; no state changes on unload`
  → `plugin unloaded` → `02:11:55Z [info] no migrations for schema 0.1.0-mvp`
  → `[info] Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))`
  → `plugin loaded`。`plugin_loader.service` = `active`，零 traceback。
- **`.decky-probe/r107_deck.py` 9/9 PASS**（**对已安装的 `py_modules/` 跑，不是对仓库**）：

  ```
  cyberpunk still declares bin/x64/*.dll           PASS
  bin/x64/version.dll is protected                 PASS
  bin/x64/winmm.dll is protected                   PASS
  bin/x64/plugins/winhttp.dll is NOT protected     PASS  bin/x64/plugins is a declared write root
  the glob string does not 'protect' only itself   PASS
  engine/... still protected                       PASS
  archive/pc/content/... still protected           PASS
  archive/pc/contentious is NOT protected          PASS
  registry still loads                             PASS  5
  ```

  第 2 行与第 4 行并排，就是这一轮的全部意义：**同一个模式，保护了它该保护的 dll，
  没有吞掉它是写根的邻居。**
- 清理：`/tmp/r107_deck.py`、`/tmp/root_merge_r107.py` 已删。`active_game` 仍 `stardew`。

## 三十六、Round 108：两份「不要碰」的清单，没有任何东西比过它们

### 起点
HEAD = `b0d0884`（Round 107 已推送、已部署，真机 9/9）。工作树只有 `?? live-translator/`。
动机是开放项第 60/61/62 项，三项都指向同一个 JSON 对象：`safety`。

### `safety` 里其实是四种东西
五份描述符的 `safety` 块长得像同一个东西，实际混了四类：

| 种类 | 键 | 谁在用 |
|---|---|---|
| 真正的开关 | `refuse_if_game_running` | `deckymod/smapi.py:185` 的 `if not cfg.get("refuse_if_game_running", True): return` |
| 散文（行为无条件存在） | `never_write_outside`、`overwrite_requires_backup`、`refuse_if_external_manager`、`note` | 零 dict 访问 |
| 描述（引擎无条件做，写下来给人看） | `post_commit_verify`、`recheck_before_commit`、`verify_on_open` | 零 dict 访问，但行为在代码里 |
| 镜像 | `never_touch` | 零 dict 访问，内容本该等于 `paths.protected` |

`grep` 出来只有 `refuse_if_game_running` 有 `cfg.get(...)` 形式的真读取点；其余八个键在整个
`main.py` + `deckymod/*.py` 里**零 dict 访问**，命中的全是 docstring 与方法名字符串。
`refuse_if_external_manager` 的注释还明确写着 "NOT read here on purpose"（Round 53）。

### 我的覆盖面表第一版就错了一行
`.decky-probe/r108_safety_audit.py` 给每个 (描述符, 键) 判 `READ` / `DESCRIBED` / `UNBACKED`。
第一版把 `post_commit_verify` 的引擎覆盖写成只有 `xml_list`，于是 `factorio`（file_drop）
被判成 overclaim。实测 `deckymod/smapi.py:922-925`：

```python
            verify_rel = info.get("manifest_stripped") or self._manifest_basename()
            if not os.path.isdir(install_at) or not os.path.isfile(os.path.join(install_at, verify_rel)):
                raise ModError("E_VERIFY_FAILED", detail=f"installed dir missing {verify_rel}")
```

file_drop 也做提交后验证。`root_merge` 确实不做（`deckymod/root_merge.py:565` 记了
`"sha256": _sha256_file(dest)`，但没人读回）。修正后：`post_commit_verify: {xml_list, file_drop}`。

**修正后的判定是 `DESCRIBED 11 / READ 4 / UNBACKED 4 / absent-and-declared-absent 1`，
而四个 `UNBACKED` 全在 `planned` 描述符上** —— 没有任何 enabled 游戏声称引擎做不到的事。
`stardew verify_on_open=False` 是诚实的：file_drop 没有 state_file。

### 真缺陷：两份清单双向漂移
`registry/games/cyberpunk.json` 同时写着 `paths.protected` 与 `safety.never_touch`。
只有前者被代码读（`deckymod/root_merge.py:219 _is_protected`，在 `:336` 与 `:353` 两处
产出 `refused.append((raw, "protected"))`）。修前实测：

```
paths.protected (7):    archive/pc/content, archive/pc/ep1, engine,
                        bin/x64/Cyberpunk2077.exe, bin/x64/*.dll, r6/cache, tools
safety.never_touch (5): archive/pc/content, archive/pc/ep1, engine,
                        bin/x64/*.exe, bin/x64/*.dll

only in never_touch : bin/x64/*.exe                          <- 承诺了，从不执行
only in protected   : bin/x64/Cyberpunk2077.exe, r6/cache, tools   <- 执行了，没写给人看
```

`bin/x64/*.exe` 那条实测 `bin/x64/red4ext.exe` 与 `bin/x64/d3d11.exe` 都是
`protected=False`。它们今天仍然装不进去，**只因为 `bin/x64` 不在任何写根**
（`write_roots = archive/pc/mod, mods, bin/x64/plugins, r6/scripts, red4ext`）。
那是另一个事实，会变；而描述符自己的 `protected_note` 原文承诺的是
"Original game payload ... both are refused"。

### 修法（只改一个 JSON，8 增 4 删）
`object_pairs_hook=OrderedDict` + 写前断言规范形态 + 三条 `assert`：
1. `paths.protected` 追加 `bin/x64/*.exe`（补上承诺没执行的那条）
2. `safety.never_touch` 追加 `bin/x64/Cyberpunk2077.exe`、`r6/cache`、`tools`
3. `assert set(prot) == set(nt)` —— **修复本身可复核**
两个 note 重写，逐字记录漂移方向与「只有 `paths.protected` 被读」。

关键安全性核对：`bin/x64/*.exe` **不会**吞掉写根。Round 107 的「一个 `*` 只吃一个段」
保证了 `bin/x64/plugins/x.exe` 与 `bin/x64/plugins/winhttp.dll` 都不被保护。

### 新测试 `tests/test_safety_block_alignment.py`（15 例）
- `SAFETY_KINDS` 把每个键归入 `switch` / `prose-only` / `description` / `mirror` 之一，
  每条带注释说明代码位置。**新键不分类就红**，所以这张表不会悄悄过期。
- `TestTheTwoListsNameTheSameThing`：集合相等（失败消息分别打印 only-protected /
  only-never_touch）、无重复、每个 glob 都能被 `_is_protected` 命中 `replace("*","PROBE")`。
- `TestTheGapThisRoundClosed`：`red4ext.exe`/`d3d11.exe` 现在被保护、且不吞写根、
  三条补进镜像、`Cyberpunk2077.exe` 仍拒、普通目标 `archive/pc/mod/x.archive` 仍允许。
- `TestEveryDeclaredKeyIsEitherReadOrDescribed`：**只对 `status == enabled`** 断言
  「声称的行为引擎必须有」，`implemented` 表逐条写代码位置；另一条故意断言 planned
  描述符确实在 overclaim，防止规则悄悄失去被检查对象。

### 变异（`.decky-probe/r108_mutate.py` + 两个补充，零存活）
```
BASELINE rc=0 OK
caught drop the exe glob from the enforced list             (13 errors 但原因不对，见下)
caught drop the three undocumented entries from the mirror  test_the_two_lists_are_the_same_set
caught make a planned descriptor look enabled               test_no_enabled_descriptor_claims...
caught classify a real switch as prose                      test_only_one_key_is_an_actual_switch
caught stop classifying an existing key                     test_every_key_is_key_classified
caught claim the exe glob swallows the write root           test_the_exe_glob_still_does_not_swallow_a_write_root
SURVIVORS: []
```
**第一条 caught 得不算数**：删掉字符串后 `protected` 数组留了尾逗号，JSON 解析失败，
13 个 error 而不是对齐断言命中。补做两版有效 JSON 的变异：
- 从两个列表同时删 `bin/x64/*.exe` → `test_the_exe_glob_is_now_enforced` 红。
- 只从 `protected` 删（制造不相等）→ `test_the_exe_glob_is_now_enforced` **与**
  `test_the_two_lists_are_the_same_set` 双红，失败消息是
  `only protected: [] / only never_touch: ['bin/x64/*.exe']`。
**教训：一个「红了的测试」如果是因为语法错误而红，它证明的是解析器能工作，不是断言能工作。**

### 验证
`Ran 1263 tests in 68.216s` / `OK (skipped=16)`（1248 → 1263）。`tsc --noEmit` 0。
`rollup -c` 0，`dist/index.js` **254501 B** / `73006c58adf8b5169644c81dd97c20896b5df63d837b39c3fbbfba1002317030`，
`dist/index.js.map` **302097 B** / `8af7dafee33c9280e7da9975f71faf9d6ed85e5821cc2f4dccdeb5e508dfe71a`
—— **与 Round 104–107 逐字节相同**：只改 `registry/` 与测试，`src/` 一字节没动。
`validate_i18n.py` 451/451、`DATA_KEYS 11`、`EMPTY_* []`；`validate_p0.py`
`PUBLIC_RPC_COUNT 30`、`ALL_STATIC_CHECKS True`；`validate_api_arity.py` `BAD 0`；
`CRLF_FILES []`。既有的 `UserWarning: Duplicate name: 'About/About.xml'` 来自
`tests/test_mvp.py` 故意写重名成员，与本轮无关。

### 教训（写给下一个接手的自己）
1. **`safety` 这个名字让人觉得里面是约束，其实里面是一本说明。** 九个键里只有一个是
   开关。想判断「这条描述符说了什么」，不能读 JSON，要读引擎。
2. **手写的覆盖面表是判断，不是事实。** 我第一版把 `post_commit_verify` 的引擎少写了
   一个，而那一个格决定「谁在撒谎」。表格要拿代码核对，不能凭记忆填。
3. **两份清单描述同一件事时，编译器不会提醒第二份。** `paths.protected` 有读者，
   `never_touch` 没有，于是它们可以安静地分歧六年。
4. **一个红了的测试必须红在对的断言上。** 变异 1 的 13 个 error 来自 JSON 解析，
   如果我不去核实，就会拿一个假证据写进文档。

### 新增的开放事项
- **第 63 项**：`safety` 里那三个 `description` 键（`post_commit_verify` /
  `recheck_before_commit` / `verify_on_open`）的名字里都带「做/不做」，但引擎是无条件做的，
  所以把值改成 `false` 不会有任何效果。要么让它们变成真开关，要么从键名里去掉那个暗示。
  **这是产品决定。**
- **第 64 项**：`TestEveryDeclaredKeyIsEitherReadOrDescribed.implemented` 表同样是手写的。
  它现在被 planned 描述符那条测试间接盯着（改 `status` 会让它响），但它本身没法自证。
- **第 65 项**：`bin/x64/*.exe` 这条守卫**今天仍然是死的** —— `bin/x64` 不在写根里，
  所以没有任何路径能走到 `_is_protected("bin/x64/x.exe")`。修的是「如果它进得来就会被拒」，
  不是「它进不来」。真正的保护仍来自写根。若将来给 cyberpunk 加 `bin/x64` 写根，这条立刻生效。

### 没做到的
- 像素：这轮没有任何可见变化，**连续第六轮**。`docs/ACCEPTANCE.md` 里唯一有像素的
  §B.22（加载器启动项那两行）至今没人看过。
- `never_write_outside` / `overwrite_requires_backup` 归类为 `description` 是我的判断，
  没有机器可读的 `kind` 字段能证明（第 62 项）。
- 只对了 `cyberpunk` 这一份描述符的双清单；其它四份没有 `never_touch`，所以这一轮
  的对齐检查目前只有一个被检查对象。

### 部署与真机验证（2026-11-29 10:42–10:46 UTC+8）

只改一个 JSON，`src/` 未动，所以两个 bundle 不重传。

- 本地 `registry/games/cyberpunk.json` sha256 **`32f889dfa49a2df28344d4a84f5200a970d5e9c9c0fbe71003c53367cdd89b69`**（7415 B），
  设备原为 `0f2a6d6cc566bb286339c679d29d2ac73f3aab1336397cbd926ac1a99e7e7381`（6687 B）。
- 备份 `~/DeckyModManager-Archive/backups/registry-before-r108/cyberpunk.json`。
- `scp` → `/tmp/cyberpunk_r108.json` → `echo 1234 | sudo -S cp` 进
  `$PL/py_modules/registry/games/cyberpunk.json` → `chown deck:deck`。
  **设备 sha256 与本地一致**，大小 7415 B，`grep -c "bin/x64/*.exe"` = **3**
  （哈希相等只证明传输没坏，第三行才是「这份文件真的有这条」）。
- 重载 `plugin_loader.service` → `active`，日志
  `2026-11-29T02:42:29Z plugin unloaded` → `02:42:31Z [info] no migrations for schema 0.1.0-mvp`
  → `[info] Decky MOD Manager loaded (Stardew Valley / SMAPI (detect-only))` → `plugin loaded`，
  最近 60 行 **Traceback 0**。
- **真机探针 `.decky-probe/r108_deck.py` 11/11 PASS**：`status` 答、活动游戏仍 `Stardew Valley`、
  52 个错误码、**两份清单集合相等**、`protected` 8 项且含 `bin/x64/*.exe`、三条静默的现在
  都有名字、`bin/x64/red4ext.exe` 会被拒、`bin/x64/plugins/winhttp.dll` 不被吞、
  `archive/pc/mod/x.archive` 仍可装、`bin/x64/Cyberpunk2077.exe` 仍拒。
- **探针三次自伤，三条都值得留**：
  1. `RootMergeEngine(registry=reg)` 不传 `game_id` 时**回落到活动描述符**（stardew），
     而 stardew 根本没有 `protected` 列表 → 两个守卫断言都报 False。必须显式
     `game_id="cyberpunk"`。**这正是「假设了默认值」的又一次。**
  2. 描述符**没有顶层 `name`**（`identity` 下面才有），我拿 `.get("name")` 做哨兵，
     报 None，而当时每一个守卫断言都是 PASS——**一条错的自检会让人以为整组都错**。
  3. `scp` 一定要传仓库内路径（`.decky-probe/r108_deck.py`），`/tmp/...` 是**远端**
     路径，本地不存在 → `stat local "/tmp/r108_deck.py": No such file or directory`。
- 清理：`/tmp/r108_deck.py` 与 `/tmp/cyberpunk_r108.json` 已删；`active_game` 仍 `stardew`；
  `plugin_loader.service` active。
