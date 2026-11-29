# Panel layout — one section at a time (Round 30)

The user's complaint was concrete: *"优化UI，现在功能太多杂乱且不够清晰"* — the QAM
panel had grown to five always-visible `PanelSection`s (~40 focusable nodes) so
nothing read as the primary action, and every operation was reachable only by
scrolling past everything else.

This doc records what changed, why, what is proven, and what is **not** proven.

---

## 1. What the panel looked like before

Reading `src/index.tsx` before the change (1508 lines), the render tree under
`<Focusable autoFocus>` was:

| # | PanelSection | Contents |
|---|---|---|
| 1 | `TITLE_FILEDROP` / `TITLE_XML` | game line, SMAPI line, W1/W2, quarantine, FS line, read-only banner, last result, busy line, `CONSTRAINTS`, `KNOWN_LIMITS` |
| 2 | `ACTIONS` | `REFRESH`, `INBOX`, `MODLIST`, `CATALOG`, `LIB_REFRESH`, `HISTORY`, `ERRORCODES`, `RECOVERY` |
| 3 | `GH_SECTION` | query field, search button, N result rows, N release/asset rows, N import buttons, direct-URL field, 2 direct buttons, progress line, `GH_B_GATE` |
| 4 | `INSTALLED_FILEDROP` | one `ModRow` per installed mod (29 on the test device) |
| 5 | `IMPORT_OSK` | absolute-path import box |

Every one of those was mounted on open. With 29 installed mods the panel was
~40 constant focusables plus 29 rows, and the D-pad had to walk all of it.

---

## 2. What it looks like now

```
┌─ status summary (always visible, one block) ──────────────┐
│ game · AppID · platform · state                           │
│ SMAPI: detected/missing · launcher option                 │
│ W2 (mods root)                                            │
│ FS posix · flatpak                                        │
│ [read-only banner — only when writes are blocked]         │
│ Last result: …                                            │
│ Working…/Idle                                             │
└───────────────────────────────────────────────────────────┘
┌─ Sections ────────────────────────────────────────────────┐
│ ▾ 我的 MOD (29)      My mods                              │
│ ▸ 下载 MOD           Download                             │
│ ▸ 游戏 (4)           Games                                │
│ ▸ 系统               System                               │
└───────────────────────────────────────────────────────────┘
┌─ only the open section renders below ─────────────────────┐
│  my mods → inbox / mod list / installed rows / OSK import │
│  download → full GitHub + direct-URL flow                 │
│  games    → game catalog + Steam library                  │
│  system   → refresh / history / error codes / recovery /  │
│             quarantine path / constraints / known limits  │
└───────────────────────────────────────────────────────────┘
```

Design decisions and why:

- **The switcher is three `DialogButton`s, not a tab strip.** Decky's QAM has no
  tab primitive that behaves reliably under gamepad focus. (Round 30 wrote
  "four `ButtonItem`s"; Round 81 checked the code and corrected this — it is
  three `DialogButton`s, `games` / `import` / `more`.) Round 81 also removed the
  `height: "auto"` and custom `padding` those buttons used to carry: Steam draws
  a `DialogButton`'s focus ring and backing plate at the size it computes
  internally, so overriding either decouples the visible box from the artwork
  and the highlight lands off the button.
- **`openSection` defaults to `"games"`.** (Round 30 wrote `"mods"`; the code
  has defaulted to `"games"` since the Round 76 reorganisation.) Tapping the
  open section does **not** currently collapse it to `""` — Round 30's
  description of a collapse toggle was never implemented.
- **Exactly one section body is mounted.** This is what removes the scroll
  problem: the download flow's ~6 result rows no longer sit between the user
  and the uninstall button.
- **Counts are in the switcher labels** (`我的 MOD (29)`, `游戏 (4)`), so the
  collapsed state still tells you how much is in each area. Round 81 gave the
  badge a fixed-height slot, because a conditionally rendered badge made the
  tabs different heights.
- **Nothing was moved across capability boundaries.** The read-only banner,
  `GH_B_GATE`, confirm dialogs, guards and the 16 RPCs are untouched; only the
  arrangement changed.

### Button inventory (Round 81)

Round 81 counted what the panel actually offers, because "too many buttons" is
a feeling until it is a number. Per section, with the condition that makes each
one appear:

| Section | Buttons | Conditional? |
| --- | --- | --- |
| always visible | `HANDOVER_BTN` | only when `readOnly` (another manager owns the folder; Round 89 dropped the file_drop half) |
| always visible | `QUAR_RECLAIM_BTN` | only when `!readOnly` and the quarantine holds unreachable folders |
| `games` | `GAME_SWITCH` (one per catalog row) | one per installable game |
| `games` | `LIB_REFRESH` | always |
| `import` | `AI_BTN` (auto-import new downloads) | always |
| `import` | `INBOX_LABEL` (browse local ZIPs) | always |
| `import` | `ImportBox` (absolute path field) | always |
| `import` | `DEPS_BTN` (install missing dependencies) | always |
| `import` | `NEXUS_MOD_FETCH` (fetch by mod id) | always |
| `import` | `NEXUS_RECENT_*` (3 buttons: added / updated / trending) | always |
| `import` | `SEARCH_BTN` (open the Nexus search page) | disabled until a domain and a query exist |
| `more` | `REFRESH_LABEL` | always |
| `more` | `HISTORY_LABEL` | always |
| `more` | `ERRORCODES_LABEL` | always |
| `more` | `RECOVERY_LABEL` | only when `status.recovery_needed` |

That is **8 buttons in the `import` section** and **4 in `more`**, against 2 in
`games`. The imbalance is the one layout fact Round 81 did not change, and it is
recorded here rather than fixed, because every candidate fix trades a real
capability for density:

- `NEXUS_RECENT_*` (3) could collapse into one button plus a sort selector. It
  saves 2 rows and costs one extra tap on every browse.
- `DEPS_BTN` and `AI_BTN` are both "install things I did not pick". They stay
  separate because one reads a manifest's declared dependencies and the other
  scans the Downloads folder — merging them would make a failure impossible to
  attribute.
- `ImportBox` is the only way to name a path the import-root scan does not
  cover, and it is the surface whose OSK never worked (see `docs/ACCEPTANCE.md`
  item 10). It stays, but it is a candidate for deletion if the browser-download
  scan covers every real case.

Nothing was removed in Round 81. The only frontend deletions were two imports
(`rollbackTxn`, `fetchDependencies`) that `index.tsx` no longer calls — both
live in `rollbackFlow.tsx` and `depsFlow.tsx` respectively, so the capability is
unchanged and `tsc --noEmit` stays green.

---

## 3. The mechanical change

`C:\ai\SD\.decky-probe\r29_ui_reorg.py` replaces the single block between
`    <Focusable autoFocus` and `\n    </Focusable>` and inserts one state hook
after `directUrlValue`:

```tsx
// Round 30: one section visible at a time. Before this the panel
// stacked five PanelSections (~40 focusables) at once, so nothing
// read as the primary action. "" = every section collapsed.
const [openSection, setOpenSection] = useState<string>("mods");
```

`C:\ai\SD\.decky-probe\r30_i18n_nav.py` adds the 11 `NAV_*` keys to both
dictionaries (`en` 309 → 320, `zh-CN` 309 → 320).

The script asserts `out.count("<Focusable autoFocus") == 1` and
`out.count("\n    </Focusable>") == 1` before writing, so a partial match
cannot silently produce unbalanced JSX.

---

## 4. Evidence

Local (Windows dev box, offline):

- `python -m unittest discover -s tests` → `Ran 301 tests in 3.330s` / `OK (skipped=3)` / `UT_EXIT=0`.
- `python -m compileall -q deckymod main.py tests` → `COMPILE=0`.
- `.decky-probe\validate_i18n.py` → rc=0, `EN_KEYS 320 / ZH_KEYS 320`, `EN_MINUS_ZH []`,
  `ZH_MINUS_EN []`, `USED_BUT_MISSING_* []`, `DATA_KEYS 8`, `DATA_KEYS_MISSING_* []`.
- `.decky-probe\r19_frontend_preflight.py` → `FRONTEND_PREFLIGHT_OK`,
  `BALANCE index.tsx ok`, `BARE_BUTTON_COUNT 0`, `BUTTONITEM_COUNT 15`,
  `DIALOGBUTTON_COUNT 16`, `I18N_KEYS en=320 zh=320`.
- `.decky-probe\validate_p0.py` → `ALL_STATIC_CHECKS True`.
- `.decky-probe\validate_download_wiring.py` → `DOWNLOAD_WIRING_ALL_OK=True`.
- `.decky-probe\validate_api_arity.py` → `BAD 0`.
- `.decky-probe\r8_zipload_probe.py` → `PHASE2_STATUS_OK True`.
- `.decky-probe\r4_tar_drift.py` → `TAR_COUNT 73 CUR_COUNT 73`, `MISSING_FROM_TAR` empty,
  `STALE_IN_TAR` empty, `BYTE_CHANGED_COMMON 0`.

Deck (`rebuild_final.sh` on `/home/deck/deckymod-build`):

```
TAR_OK
I18N_KEYS_EN=1 ZH=1
NO_BARE_LEAK
TSC_EXIT=0
ROLLUP_EXIT=0
DIST_SIZE=147394
DIST_SHA=0c402ba30500fa53e01300b3e15cb737c125fd9261dd39c314b7e0a63d0579df
Ran 301 tests in 0.719s
OK (skipped=1)
UT_RC=0
STATUS_OK True
STATE read_only false
MOD_COUNT 29
ZERO_DAMAGE True
SIZE 195512
SHA256 32f26b296dc926174c8644b1dc32044860401dc7f137329dda774366cbb6cf83
ENTRIES 37
REBUILD_DONE
```

`tsc --noEmit` exiting 0 is the meaningful part: the reorganised JSX genuinely
type-checks under `strict: true`. The local preflight is an import/export/balance
check and is **not** a type check.

Deploy (`r30_deploy.sh`, run on the Deck): every file `SAME`, `VERIFY_FAIL=0`,
`DIST_SHA=0c402ba3…`, `DIST_SIZE=147394`, `NAV_TITLE_HITS=5`,
`NEXUS_IN_DIST=0`, `NEXUS_FILES=0`.

Running process after `utilities/disable_plugin` → `utilities/enable_plugin`:

```
loader/get_plugins → Decky MOD Manager 0.1.0, disabled:false (7 plugins total)
status()          → APPID=413150  NAME=Stardew Valley  MODS=29  DISABLED=0  READ_ONLY=False
error_codes()     → ERRCODES_COUNT=50
```

The bundle the CEF server actually serves was fetched directly:

```
fetch("http://127.0.0.1:1337/plugins/Decky%20MOD%20Manager/dist/index.js?t=…")
→ {"s":200,"len":140319,"nav":true,"navMods":true,"gh":true,"bare":false}
```

So the running plugin process is on the new Python, and the served frontend
bundle contains the new `NAV_*` strings and no bare `<button>`.

---

## 5. What is NOT proven

- **Nobody has looked at the reorganized panel yet.** `quickaccess_content_999`
  is absent in every CEF target right now (`has:false, len:0`), which means the
  QAM panel is closed. Decky only mounts the plugin's React tree when the panel
  is actually open, and the agent cannot press `⋯`. A DOM read after the user
  opens the QAM is required before claiming the layout renders correctly.
- **Gamepad focus order is unverified.** The switcher is built from `ButtonItem`
  like every other row, so it *should* participate in the same focus ring, but
  "should" is not evidence.
- **Collapsed-state readability is unverified on the device.** The counts and
  `▸`/`▾` prefixes are static text; whether they read well at QAM scale is a
  human judgement.
- **No screenshot of the new layout exists.** The three screenshots from
  Round 28 (`qam_import_910892_1.png`, `qam_disable_910892_1.png`,
  `qam_uninstall_910892_1.png`) show the **old** stacked layout.

---

## 6. Status discipline

- No `CLOSED` added anywhere; `[x]` boxes stay 0; §B.4 unchecked.
- V1 remains the only CLOSED item; V2–V20 / F1–F3 stay OPEN; the original
  RimWorld G3 stays OPEN / NOT SHIPPABLE.
- No capability, guard, confirm flow, or RPC signature changed — the reorg is
  presentation only.

---

## 7. Round 83 — sizes come from one table, measured in rem

### The complaint this answers

Round 81 fixed the *mechanical* half of "分辨率问题，就是贴图位移" (removing style
overrides that decoupled a `DialogButton` from the box Steam draws). What it left
in place was the reason a resize is risky in the first place: every size in the
frontend was a raw pixel literal written where it was used.

Measured before the change:

| what | how many | where |
| --- | --- | --- |
| `fontSize: "NNpx"` | 54 | 9 files (`index.tsx` 47, `Modal.tsx` 18, …) |
| `gap` / `marginTop` / `padding` in px | 40 | same 9 files |
| fixed `height`/`lineHeight` in px | 2 | the switcher badge slot |

Two consequences, and only the second is a defect:

1. No single knob. Changing the caption size meant finding every copy, and the
   copy that got missed is exactly what makes a panel look uneven at one
   resolution and fine at another.
2. A raw `px` font size ignores the root font size completely. If the host ever
   scales the UI by setting that base, our text stays put while everything
   around it grows.

### What changed

`src/theme.ts` is now the only place a size is written down:

```ts
export const REM_BASE = 16;
export function rem(px: number): string { … }        // px / 16 → "0.6875rem"

export const FONT  = { badge, caption, body, bodyLg, lead, strong, title, heading };
export const SPACE = { xs, sm, md, lg, xl };
export const HEIGHT = { badgeSlot };  export const LINE_HEIGHT = { badgeSlot };
export const BORDER = { tabActive, tabIdle };        // the only px left, on purpose
export const BOX_SIZING = "border-box" as const;
export const PANEL_ROOT_STYLE / FULL_WIDTH_STYLE;
```

94 literals across 10 files became token references. The substitution was done
by `.decky-probe/r83_units.py`, which counts every replacement and **exits
non-zero if any `px` outside a border survives** — a partial pass cannot be
mistaken for a finished one.

### `box-sizing: border-box` — where it actually matters

`box-sizing: content-box` is the CSS default, so a box's declared `width` does
**not** include its padding or border: the rendered box is wider than the number
written. A QAM panel has no horizontal scrollbar, so the overflow does not
scroll — it simply falls off the right edge where the D-pad cannot reach it.

Where this actually bites in this panel, measured rather than assumed:

| element | `width: "100%"`? | padding / border? | `box-sizing` changes anything? |
| --- | --- | --- | --- |
| `MODAL_BODY_STYLE` / `colStyle` (`Modal.tsx`) | no — it is a stretched flex child | `padding: SPACE.xl` (ours) | **yes** — this is the one proven case |
| the 10 `width: "100%"` containers | yes | none in our own style | **unknown** — see below |
| the tab strip's `borderBottom` | no | a bottom border | no — vertical only |

So the honest statement is: **one container is provably mis-sized by content-box
today** (`colStyle`, which carries our own `padding: SPACE.xl` and is stretched
by its flex parent). The other ten are declared border-box as a guard, not
because a defect was observed there.

**Why the ten are "unknown" rather than "fine":** they are all `Focusable`
elements, and `Focusable` is Decky's wrapper around a Steam component whose
padding comes from Steam's runtime stylesheet, not from our source. That sheet
is not in this repo (`node_modules/@decky/ui` ships no CSS; the styles live in
the Deck's own frontend bundle), so whether those elements carry padding could
not be established offline. If they do, content-box would have made each of them
overflow its parent by exactly that padding — which is a plausible shape for the
reported "elements drift off the panel". Declaring border-box makes the question
moot either way, and costs nothing if they carry none.

**This is the honest limit of the change:** it removes a whole class of
horizontal overflow, but it was not shown to fix an observed overflow at any of
the ten sites. Confirming which (if any) of them were actually overflowing needs
the device — see `docs/ACCEPTANCE.md` §B.5, R1/R2.

A global `* { box-sizing }` rule was deliberately **not** used: this plugin would
be restyling Steam's own components, which is the same class of mistake Round 81
spent its time undoing.

### What this does and does not prove

**Proven (local, offline):**

- 1033 tests `OK (skipped=17)`; `tsc --noEmit` exit 0; `rollup -c` exit 0
  (`dist/index.js` 257740 B).
- `tests/test_style_units.py` (21 cases) pins the rules:
  - no `fontSize`/`gap`/`margin`/`padding` in px anywhere in `src/` (a px left
    over fails by name and file), and no px on **any** sizing longhand either —
    `paddingTop`, `minHeight`, `maxHeight`, `lineHeight`, `width` are all in
    `LENGTH_PROPS`, so a new one cannot slip in beside the converted ones;
  - every token still reproduces the exact pixel value it replaced, checked by
    re-applying the implementation's own `parseFloat(v.toFixed(6))` rounding;
  - the token **census** matches: every (file, token) pair must be used exactly
    as many times as recorded, which is what catches a wrong-token swap;
  - no token is unused (word-boundary match, so `FONT.body` is not satisfied by
    `FONT.bodyLg`), and no JSX file names a token it did not import;
  - every `width: "100%"` line sets `boxSizing: BOX_SIZING` — the *value* is
    checked, not just the presence of the word;
  - `HEIGHT.badgeSlot` and `LINE_HEIGHT.badgeSlot` are each pinned inside their
    own block and must agree;
  - no global `*` rule and no `insertRule` was added; no dead style export.

### The audit that changed this section

The first version of this round shipped 16 tests that passed while proving much
less than they appeared to. A read-only auditor mutated a copy of the tree and
demonstrated the gaps; the table below is the result *after* the rewrite, and
each row was re-run against a scratch copy of `src/`+`tests/`:

| mutation | caught by |
| --- | --- |
| `fontSize: FONT.caption` → `fontSize: "11px"` | `test_no_px_font_size_survives_anywhere` |
| `fontSize: FONT.caption` → `fontSize: 11` | `test_no_px_font_size_written_as_a_bare_number` |
| new `paddingTop: "4px"` / `height: "20px"` / `margin: "8px"` | `test_no_px_length_on_any_sizing_property` |
| `caption: rem(11)` → `rem(12)` | `test_every_token_reproduces_the_number_it_replaced` |
| `boxSizing: BOX_SIZING` → `"content-box"` | `test_the_declared_value_is_border_box_not_merely_present` |
| one `boxSizing` line deleted | `test_the_modal_body_is_border_box` |
| `FONT.caption` → `FONT.body` (wrong token) | `test_the_token_usage_census_matches` |
| `FONT.body` → `FONT.bodyLg` | `test_the_token_usage_census_matches` |
| `SPACE.md` → `SPACE.sm` | `test_the_token_usage_census_matches` |

The first draft's `test_the_arithmetic_holds_for_every_value_in_the_table` was
**tautological**: it took each number from the table, multiplied it back by 16,
and compared it to itself — never reading `rem()`. Rewriting `rem` to return
`(v * 2) + "rem"` left it green. It has been replaced by a test that asserts the
implementation's rounding expression is present and applies that expression.

Two other draft assertions were weaker than they read and are fixed: the
`badgeSlot` regex was unanchored (either of two blocks satisfied it), and the
unused-token check used a substring test (`FONT.body` was satisfied by
`FONT.bodyLg`).

**Still not caught by any test, and known:** the census is a snapshot, so a
deliberate new row requires editing the census too — it will fail loudly rather
than silently, which is the intent, but it is bookkeeping, not verification.

**NOT proven, and not claimed:**

- **`rem` is not magic and changes nothing today.** `1rem` is the root font
  size, which with no override is 16px — so `rem(11)` and `"11px"` render
  identically. That equality is the whole of the claim. Whether the Deck's QAM
  ever sets a non-16px root font size is unknown; if it does, this change makes
  the panel follow it, which is the point, but no device observation of that
  exists.
- **No human has looked at the panel at any resolution.** Every layout
  conclusion in this document still comes from DOM text over CDP. 1280×800 and
  1920×1080 remain unverified by eye — see `docs/ACCEPTANCE.md` §B.5, added in
  this round as the checklist that would close it.
- **The px→rem swap is not a visual fix.** If the panel looks wrong at
  1920×1080, this round did not change how it looks at 16px root; it changed how
  many places have to be edited to fix it.

### Status discipline (unchanged)

- No `CLOSED` added; `[x]` boxes stay 0; §B.4 unchecked.
- V1 remains the only CLOSED item; V2–V20 / F1–F3 stay OPEN; G3 stays OPEN.
- No capability, guard, confirm flow, RPC signature, or i18n key changed.

## 8. Round 84 — the panel gains the controls it was describing

Round 84 came out of a functional audit, not a layout one, but four of its ten
items are panel structure, so the layout record has to change with them.

### New: `src/components/ApiKeyBox.tsx`

The Nexus section now owns the API key. Before this round the panel *described*
a key ("enter your Nexus API key in this panel first", in a `data.hint` no
control could act on) while `src/api.ts`'s four key functions had no caller
anywhere in `src/`. That is the worst shape a panel can be in: text that tells
the user to do something the panel does not offer.

The box is a `PanelSectionRow` holding:

| Element | Notes |
| --- | --- |
| status line | three states (`present` / `unreadable` / `missing`), from `apiKeyStatus().state` |
| `TextField` | the key itself, `width: "100%", boxSizing: BOX_SIZING` on the same line (see below) |
| `BTN_KEY_SAVE` | disabled while empty or busy |
| `BTN_KEY_VALIDATE` | disabled unless the status is `present` — validating a key that is not stored asks the network about nothing |
| `BTN_KEY_DELETE` | disabled when the status is `missing` |

Two behaviours worth naming, because both are about not leaking or lying:

- **Saving clears the field.** The key is on disk after the RPC; leaving it in
  the `TextField` keeps the plaintext in the DOM for the rest of the session.
- **`posix: false` is shown.** On a filesystem that cannot hold `0600` the
  status says so rather than claiming the file is protected.

A layout trap, caught by an existing test rather than by review:
`test_every_hundred_percent_width_declares_border_box` reads **one line at a
time**. Writing

```tsx
width: "100%",
boxSizing: BOX_SIZING,
```

fails it, because `boxSizing` is not on the same line as the `width`. The pair
has to be `width: "100%", boxSizing: BOX_SIZING,` on one line. The test is
right to be strict here: it is checking that the two declarations travel
together, and a reviewer reading a diff sees them together or not at all.

### New: the archive picker

`pickArchiveMod()` lives in `src/index.tsx` (not a component file) and is a
`showListModal` whose rows come from the `archive_mods` RPC. Each row's label is
the mod's `name`, falling back to its root path; the subtitle carries the root,
the version and the file count.

The `onActivate` handler closes the picker and re-enters `inspectAndImport`
after a 250 ms delay via the existing `later()` helper. The delay is not
cosmetic: opening one `showModal` from inside another's callback drops the
second one, which is the same failure the FOMOD flow already worked around.

### Changed: rows that used to do nothing

`doCheckModUpdates` used to build rows with `onActivate: () => {}`. A list whose
rows are pressable and inert is worse than a plain list: the focus ring says
"there is something here" and pressing proves there is not. Rows now open the
mod's Nexus page when the row declares a Nexus id, which is a real destination
(`open_mod_page` needs no API key).

### Style discipline

`tests/test_style_units.py` covers two more files this round:
`src/components/ApiKeyBox.tsx` and `src/depsFlow.tsx` (the latter had never been
in `UI_FILES` at all — it happened to use zero tokens, which is a fact worth
asserting rather than assuming). The per-(file, token) census gained
`ApiKeyBox.tsx: {FONT.body: 1, FONT.caption: 4, SPACE.md: 2}`.

Status discipline is unchanged: no `CLOSED` added, `[x]` boxes stay 0, §B.4
unchecked, V2–V20 / F1–F3 / G3 stay OPEN.

---

## 9. Round 85 — the dead code Round 84 claimed to have deleted

Round 84's report said item 10 removed `openGameLibrary`, `openGameCatalog`,
`openModsByGame` and the dead import. It did not. Five functions and one
component were still in the tree, and the build was green.

### Why the build was green

`tsconfig.json` had `strict: true` but not `noUnusedLocals` or
`noUnusedParameters`. `strict` is about types; a function nothing calls still
type-checks. Turning the two flags on produced ten diagnostics immediately:

```
src/index.tsx(84,46):  'ArchiveModsData' is declared but never used.      TS6196
src/index.tsx(92,1):   'ModRow' is declared but its value is never read.  TS6133
src/index.tsx(431,39): 'd' is declared but its value is never read.       TS6133
src/index.tsx(583,9):  'openModsByGame' is declared but never read.       TS6133
src/index.tsx(1053,9): 'showModDetail' is declared but never read.        TS6133
src/index.tsx(1156,9): 'doUninstall' is declared but never read.          TS6133
src/index.tsx(1360,9): 'openGameLibrary' is declared but never read.      TS6133
src/index.tsx(1499,41):'uid' is declared but never read.                  TS6133
src/index.tsx(1769,9): 'openGameCatalog' is declared but never read.      TS6133
src/index.tsx(2039,9): 'installed' is declared but never read.            TS6133
```

So "`tsc --noEmit` exits 0" was being read as "the frontend is clean". Those
are different claims. The flags now stay on, and
`tests/test_suite_hygiene.py::TestTheCompilerStillLooksForDeadCode` fails if
any of `strict` / `noUnusedLocals` / `noUnusedParameters` is dropped.

### What was removed

| Symbol | Lines | Why it could go |
| --- | --- | --- |
| `openModsByGame` | 56 | Superseded by the mod list; zero callers |
| `showModDetail` | 28 | The last user of 11 `MODDETAIL_*` keys |
| `doUninstall` | 8 | `doUninstallDir` (via `src/uninstallFlow.ts`) replaced it |
| `openGameLibrary` | 115 | The read-only catalog was folded into the Games area |
| `openGameCatalog` | 36 | Last user of every `CATALOG_*` key |
| `src/components/ModRow.tsx` | 106 | Imported once, rendered never |

`src/index.tsx` went 2701 → 2438 lines. The bundle went 285056 → 263710 B.

Four section headers were left behind pointing at nothing (`§5.1 #4 details`,
`§Goal item 2 game library`, `P0 (round 2) read-only game catalog`, and Round
37's grouping note). They were removed too — a comment that names a function
which no longer exists is the same defect as the function, one layer up.
`§5.1 #6 uninstall` stays: `doUninstallDir` is still there and still does that.

### The one judgement call: `nexusDomain`

`setNexusDomain` had exactly one writer, inside `openGameLibrary`. Deleting the
function would have left the state permanently `null`.

Decision: delete the state too, and derive the visible prefix from the catalog
only. The reason is not "it was unused" — it is that the backend builds every
Nexus URL from the **active descriptor** (`main.py:1267`,
`domain = self._nexus_browse_domain()`). A frontend copy of that domain could
only ever disagree with the site the plugin actually opens. The surviving
comment in `src/index.tsx` says exactly that.

### i18n keys: 104 removed, 76 kept on purpose

Two passes were needed to tell orphans from live keys.

The naive census — "count the string literals passed to `t()`" — reports 208
keys as unused. That number is wrong. Three families are built at runtime and
their keys never appear as literals:

```ts
const k = code ? `ERR_${code}` : "";                       // errorText
const k = `CAT_${String(category || "").toUpperCase()}`;    // categoryText
const key = `ERRR_${word.toUpperCase()}`;                   // reasonText
```

Those 76 keys are live. The correct test is "does this key's name appear as a
string literal *anywhere* — frontend, backend, or registry — apart from the
dictionaries themselves". That leaves 104 genuine orphans, all of them wording
for the deleted functions plus four button labels whose buttons were removed
earlier. Both dictionaries went 575 → 471 keys and stayed in parity.

`.decky-probe/r85_i18n_prune.py` recomputes the orphan set rather than
hardcoding it, and refuses to run unless the count is exactly 104 — so if a
future edit re-orphans or resurrects a key, it stops instead of deleting
something live.

### Not proven

- None of this was seen on the device. The deck was unreachable this round
  (`ssh` timed out, `ping` 100% loss), so "the panel still works" rests on
  `tsc`, the 1073-case suite and the bundle greps — not on a screenshot.
- Deleting `ModRow.tsx` removes the only component that rendered a mod row from
  a `ManagedMod`. The list is now built inline in `src/index.tsx`. That is a
  real structural change; it compiles and nothing referenced it, but no human
  has looked at the resulting panel.

---

## 10. Round 86 — an engine that could not install anything

This section is not about pixels. It is here because the defect it records was found by
looking at what the panel *said*, and because the panel said the wrong thing for a reason
that no amount of visual inspection would have revealed.

### What the panel showed

`archive_mods` answered `E_MANIFEST_UNSAFE` with the detail
`no manifest parser named 'path_map'`. That is a developer sentence leaking into a
user-facing envelope: `path_map` was a parser name declared by two descriptors and
implemented by nobody (`PARSERS` has only `json_map` and `xml_about`, and
`git log -S"PathMapParser"` is empty).

The same screen could also have shown `E_UNKNOWN` on every install attempt for a
`root_merge` game, with the real cause only in the log:

```
TypeError: RootMergeEngine._install_inner() takes from 3 to 4 positional arguments
           but 5 were given
```

`FileDropEngine.install()` forwards four arguments positionally; `RootMergeEngine`
accepted three. Round 84 added the fourth argument to the base class and did not add it to
the override. Every `root_merge` game — Cyberpunk 2077 and every game the user creates —
could not install anything.

### Why the panel said nothing useful

Both defects were absorbed by the same two habits:

1. `except Exception as e: return err("E_UNKNOWN", detail=f"{type(e).__name__}: {e}")`.
   A programming error became a runtime error with the same shape as a genuine one. The
   user saw the generic sentence; the harness saw `ok: false`; nothing was red.
2. `hasattr(engine, "_set_enabled_inner")` used as "is this the file_drop engine". All
   three engines define that method, so the probe was `True` for all three. It was the
   probe that decided whether to forward `member_root`/`fomod_choices`, which is how the
   four-argument call reached a three-argument method in the first place.

### What replaced them

Capability flags, declared per class, asked by name:

| flag | `Engine` (xml_list) | `FileDropEngine` | `RootMergeEngine` |
|---|---|---|---|
| `SUPPORTS_FOMOD` | False | True | False |
| `SUPPORTS_MEMBER_ROOT` | False | True | False |
| `SUPPORTS_ARCHIVE_MODS` | False | True | False |

`main.py` now asks `getattr(engine, "SUPPORTS_MEMBER_ROOT", False)` and answers
`E_CAPABILITY_DISABLED` with `data.reason` = `no_fomod` / `no_member_root` /
`no_archive_mods`. Those three words have i18n entries (`ERRR_NO_FOMOD`,
`ERRR_NO_MEMBER_ROOT`, and the pre-existing `ERRR_NO_ARCHIVE_MODS`), so the sentence the
user reads is written for the situation instead of being the generic capability line.

The panel never shows a parser name. `archive_mods` on a `root_merge` game now says
"this engine installs the whole archive, so there is no mod root to pick" — which is the
truth, not an internal identifier.

### Why the tests did not catch it

`tests/test_engine_capabilities.py` did not exist. Of the 1073 cases, four files construct
a `RootMergeEngine`, and **none of them calls `.install()`** — verified with an AST scan
rather than by reading. The suite covered root_merge's path routing, `_package_id`,
multi-root handover and loader install, but not the one action the engine exists for.

The new file covers eight things and is mutation-verified: ten separate breakages of this
round's fixes, ten caught, zero survivors. That harness is the part worth keeping — it is
the only evidence that the new tests are not tautologies (see `docs/SESSION_HANDOFF.md`
§八 for what happened the last time a test asserted only on its own input).

## 11. Round 87 — the installer forgot which files it had just placed

Round 86 made `install` work again on root_merge games. The first thing a real install
then showed was that the panel could not read its own work back.

### What the user saw

Install a mod, open the panel: the mod is not in the list, or it is listed with twice the
files it has and a warning that it is gone. Uninstall it: the folder it lived in stays
behind, empty, and the next install to that name collides with a folder that looks like a
leftover.

### Two separate causes, one line of code apart

`_placed_for(package_id)` answered "which files does this mod own" with "every
`FILE_PLACED` row this package id has ever produced". Every consequence in the panel came
from that:

| panel symptom | what the code did |
| --- | --- |
| `files=N×2` after a reinstall | counted both installs |
| `present=false` on a mod that is on disk | checked the old txn's paths, which were gone |
| the mod vanishes from the list | `present` is what the list filters on |
| confirm dialog offered to remove 4 files from a 2-file mod | same lifetime total |

The rule is now: the current install is the txn of the **last `MOD_INSTALLED` row** for
that id, and only that txn's `FILE_PLACED` rows count. Journals written before this rule
may have `FILE_PLACED` without any `MOD_INSTALLED` (early loader installs) — those fall
back to all rows, because owning too many rows only makes the panel verbose, while owning
too few makes files the user can never remove.

The second cause is unrelated and older: `_uninstall_inner` removed files with
`os.remove` and never removed the directory. `mods/R86Write/` survived empty after its
only file was deleted. `_prune_empty_dirs` now walks up from the removed file and stops at
the write roots. It uses `os.rmdir` specifically because it refuses a non-empty folder —
the safety is the syscall, not a condition someone can later get wrong.

### Why no test noticed

Nothing in the suite installed the same package twice. `tests/test_engine_capabilities.py`
(Round 86) installs once and checks the files landed; it never asks what the panel would
show *afterward*. `tests/test_reinstall_ownership.py` now does: 14 cases over the current-
install rule, the legacy-journal fallback, and the three ways pruning can go wrong
(removing a write root, removing a folder that still holds someone else's file, doing
nothing at all).

Mutation-verified: reverting `_placed_for` to the lifetime total fails 4 cases; disabling
pruning fails 2; letting pruning ignore write roots fails 1; replacing `os.rmdir` with
`shutil.rmtree` fails 2.

One of those mutations was written wrong the first time — `os.rmdir(x) if not
os.listdir(x) else os.rmdir(x)` calls `os.rmdir` in both branches, so it behaves exactly
like the original and caught nothing. A surviving equivalent mutant says nothing about the
test; it says the mutation was not a mutation.

---

## 12. Round 88 — the panel loses the key box, and the section that was 86% full

Round 84 added `ApiKeyBox` to this record as a new control (§8). Round 88 deletes
it, so the record has to say why a control that was justified four rounds ago is
now the thing to remove. The short answer is that Round 84's justification was
"the panel says enter a key and offers no field to enter it" — and Round 88's
answer is that the panel should not say that at all.

### What was measured, before deciding

The decision not to guess was taken by measuring the real device, not by reading
the code:

| measurement | result |
| --- | --- |
| caption glyph band on a real 1281×681 QAM screenshot | 12–13 px |
| body glyph band, same screenshot | 17–18 px |
| QAM content height budget | ~700 px |
| one `ButtonItem`, all-in | ~72 px |
| one caption line at 11 px | ~15.3 px |

Vertically, per section:

```
games    4 caption lines =  61px | 2 buttons = 144px | total 205px = 29%
import  11 caption lines = 168px | 6 buttons = 432px | total 600px = 86%   <- the only full one
system   3 caption lines =  46px | 4 buttons = 288px | total 334px = 48%
```

The conclusion that changed the plan: **small text was never the space problem.**
Deleting every caption line in the download section would recover 24%, and the
section would still be two-thirds full. Deleting the key box — one `TextField`
plus three `DialogButton`s, four focusable rows — recovered 288 px, taking the
section from 86% to about 45%. The user asked to remove small text; the
measurement said remove the box.

Two captions were removed anyway, because they were duplicates rather than
density:

- `WRITE_GATE_NOTE` ("Writes are disabled for this game (read-only mode).") sat
  directly under `READ_ONLY_BANNER`, which says the same thing in more detail and
  names the reason (`LAYOUT_WHY_SYMLINK` / `LAYOUT_WHY_ENTRIES` / `LAYOUT_WHY_DEVICE`).
  Two sentences for one fact, the weaker one second.
- `IMPORT_OSK` ("Optional: import by absolute path (OSK)") labelled a field whose
  own placeholder already says it. The label described the field instead of
  saying anything about it.

Everything else stayed. The captions that explain *how the plugin works* —
"Nexus has no search endpoint, so this opens the site's own search page", "free
accounts download in the browser", the three `LAYOUT_WHY_*` lines — are the reason
a user can predict what a button will do before pressing it. `ErrorView`'s caption
(error detail) and `Modal`'s `pre-wrap` body (rollback detail) are the only place a
failure can be diagnosed at all.

### What the section looks like now

`src/components/ApiKeyBox.tsx` is deleted, 172 lines. The download section keeps
the four Nexus openers (`open_mod_page`, `open_search_page`, `open_browse_page`,
and the loader page) and the import box. `src/components/` is down to
ConfirmModal / ErrorView / ImportBox / Modal — the four that every section uses.

The style census changed with it: `UI_FILES` no longer lists `ApiKeyBox.tsx`,
`src/index.tsx`'s `FONT.caption` count drops 27 → 25 (the two removed captions),
and the `ApiKeyBox.tsx: {FONT.body: 1, FONT.caption: 4, SPACE.md: 2}` entry is
gone.

### What this proves, and what it does not

Proven: the key box and its four focusable rows are gone from the bundle
(`ApiKeyBox` = 0 occurrences, `UPDATE_CHECK` = 0, `api_key` = 0); the section's
content is what the budget above says it is; the two duplicate captions no longer
render; a new test fails if any emitted `reason` word loses its sentence in either
dictionary, or if a sentence appears for a word nothing emits.

Not proven: that the shortened section *feels* better, or that 45% is the right
number. Nobody has looked at the built panel on the device since the deletion.
That is §B.7's job, and it is OPEN.

## 13. Round 89 — a game whose mods had no buttons

### What the user could not do

Open the mod list for a root_merge game — Cyberpunk 2077, or any game the user
configured themselves — and tap a mod. The detail sheet names the mod, its
version, its directory, its dependencies and its update keys. It offered no
actions at all: no Uninstall, no Open mod page.

The backend had supported all of it. `deckymod/root_merge.py`'s uninstall gated
on `self._gate("uninstall_quarantine")`, and `registry/games/cyberpunk.json`
declares `uninstall_quarantine: true`. Round 87 proved root_merge install and
uninstall work on the device. The only thing missing was the button.

### The three lines that did it

`src/index.tsx`, before this round:

```tsx
const canToggle         = fd ? !!caps.enable_disable : true;
const canRemove         = fd && !readOnly;
const canToggleDisabled = fd && !readOnly && canToggle;
```

`fd` is `isFileDrop(status)` — true only for the file_drop engine. So for a
root_merge game the Uninstall button was unconditionally absent, and disable was
too. The `canToggle` line had a `: true` fallback, which reads like it was
written to let other engines through, but the other two had no fallback, so the
detail sheet still had nothing to show.

`canRemove` came from `6ef64f6 Round 39`. `git log -L` says it was never
touched since, and `tests/test_manage_existing.py` had pinned the exact source
text as a contract:

```python
self.assertIn("const canRemove = fd && !readOnly;", self.src)
```

So the test was defending the bug. That is the part worth remembering: a
substring assertion on source text locks in whatever was written, including the
mistake.

### What replaced them

Every engine reports `capabilities` in `status()`, and the backend's gate reads
that same dictionary. So the panel now asks the same question the backend
answers:

```tsx
const canToggle         = !!caps.enable_disable;
const canRemove         = !readOnly && !!caps.uninstall_quarantine;
const canToggleDisabled = !readOnly && canToggle;
```

The `readOnly` half stays: a folder owned by another mod manager is still not
ours to write to, whatever the capabilities say.

`openModList` is the single path both engines go through, so this one change
covers file_drop, root_merge, and every user-configured game at once
(`deckymod/user_games.py` sets `"engine": "root_merge"` for all of them).

### The read-only surface, three blocks further

The same audit found `readOnly` itself carrying the engine-name prefix:

```tsx
const readOnly = fd ? !!status?.state?.read_only : false;   // before
const readOnly = !!status?.state?.read_only;                // after
```

This one changes nothing today, and that is exactly why it is worth recording.
`root_merge.status()` hardcodes `"read_only": False`, and `xml_list`'s `status()`
does not report the field at all — a missing field yields `false`, which is the
old behaviour. So the old line was right by accident on both engines it excluded.

Three render blocks read `readOnly`: the banner, the handover button, and the
"why is this read-only" explanation. All three were `fd && readOnly`, so on a
root_merge game they could never appear even if a future `status()` started
reporting `read_only: true`. `handover_mods` is inherited by root_merge and
`RootMergeEngine._handover_roots` overrides it (`deckymod/root_merge.py:814`), so
the operation exists for both engines — the panel was the only thing refusing to
offer it. Dropping `fd` from those three blocks leaves `readOnly` alone as the
predicate, which is the field the backend actually computes.

### The test that replaced the old one

`test_detected_mod_detail_offers_uninstall` now asserts the new expressions and
`assertNotIn`s the old ones. A new
`test_no_action_button_is_gated_on_the_engine_name` asserts all three old
expressions are absent from `src/index.tsx`, plus the two `{fd && readOnly`
block forms; and
`test_the_read_only_surface_is_driven_by_the_field_alone` pins the two surviving
predicates. Re-introducing `{fd && readOnly ?` in two blocks makes the suite fail
2 cases — checked by doing exactly that and restoring.

That new test immediately caught something in my own edit. The first version of
the code comment above the new lines quoted the old expressions verbatim, and
`assertNotIn` is a plain substring match — it does not know what a comment is.
The comment now describes the old predicates in prose instead. This is the same
class of mistake as the pinned contract above, mirrored: substring assertions on
source text cannot tell code from commentary. It happened three times in this
round: `canRemove`, `canToggle`, and then the new comment about `readOnly`.

### Proven, and not proven

Proven: 1055 tests pass; `tsc --noEmit` exits 0; the rebuilt bundle is 249839 B
and contains `uninstall_quarantine` (3), `enable_disable` (2), `isFileDrop` (4),
`status?.state?.read_only` (1), while `fd && readOnly` and
`fd ? !!caps.enable_disable` are both at 0 occurrences. The bundle was deployed
and the device reports `plugin loaded` with no traceback; the 16-item RPC smoke
still passes.

Proven on the device at the value layer: with the same predicates the panel uses,
`.decky-probe/r89b_caps2.py` prints
`stardew -> canToggle=True canRemove=True canToggleDisabled=True` and
`cyberpunk -> canToggle=False canRemove=True canToggleDisabled=False`.

Not proven: that a Cyberpunk mod detail sheet now shows an Uninstall button on
the device, or that the Disable button is visibly absent. Those are pixel facts.
It is listed in `docs/ACCEPTANCE.md` §B.9 as device work (V1–V5).

---

## 14. Round 89d — the header named a game the engine flag cannot identify

### What a Cyberpunk player saw

Open the panel on Cyberpunk 2077 and the section header read:

> Decky MOD Manager — RimWorld (MVP, selection A)

The header was `fd ? t("TITLE_FILEDROP") : t("TITLE_XML")`, and `fd` is
`isFileDrop(status)` — true only for the `file_drop` engine. `file_drop` is
Stardew Valley, so every other game got the *else* branch, which named RimWorld.
Cyberpunk 2077 is `root_merge`, and so is every user-configured game
(`deckymod/user_games.py:204` writes `"engine": "root_merge"`), so this was not
an edge case: it was the header for every game except one.

Three more strings had the same shape:

| site | old text picked by the engine flag | what a `root_merge` game was told |
|---|---|---|
| `importSuccess`, `src/index.tsx` | `IMPORT_OK_XML` | "NOT enabled yet (use Enable (A))" |
| `showInfo` subtitle | `SUBTITLE_XML` | "enable it separately with Enable (A)" |
| loader line | `SMAPI_LINE` ("SMAPI: …") | hidden, but `factorio` is `file_drop` without SMAPI |

The advice is unfollowable: `root_merge` has `enable_disable: false`, so there is
no Enable button to press, and its install envelope carries no `enabled` field.

### Why this is the same bug as Round 89, one layer up

Round 89 removed `fd` from four *action* predicates. This round removes it from
four *text* predicates. The reasoning is identical and worth restating because
the two look different: `fd` answers "which engine runs", and the panel kept
using it to answer "which game is loaded" and "does this game have an enable
step". Five descriptors ship and user games are unbounded, so neither question
has a two-valued answer.

### What replaced it

| question | wrong source | right source |
|---|---|---|
| which game is this | `fd ? Stardew : RimWorld` | `status.game.name` — filled by all three engines |
| is there an enable step | `fd` | `capabilities.enable_disable` |
| did this install enable it | `fd` | the install envelope's own `enabled` field |

```tsx
const panelTitle = status?.game?.name
  ? t("TITLE_APP", "Decky MOD Manager — {name}", { name: status.game.name })
  : t("TITLE_APP_NONE", "Decky MOD Manager");
```

`status.game.name` exists in every engine: `deckymod/smapi.py:538` and
`deckymod/root_merge.py:871` both write `"name": ident.get("name") or self.game_id`,
and `deckymod/engine.py:176` hardcodes `"RimWorld"` for the xml_list engine
(where that is in fact the only game).

`importSuccess` now reads three cases in order — envelope says enabled → capability
says the game can toggle → neither, so the sentence says there is no separate
enable step. Seven keys went (`TITLE_FILEDROP`, `TITLE_XML`, `SMAPI_LINE`,
`IMPORT_OK_FD`, `IMPORT_OK_XML`, `SUBTITLE_FD`, `SUBTITLE_XML`) and eight arrived;
447 → 448 keys, en/zh aligned.

The loader line dropped the hardcoded "SMAPI" (`LOADER_LINE` = "Loader: {loader} ·
launcher option: {lo}") because `factorio` is also `file_drop` and uses no SMAPI.

### `fd` where it is still correct

Not every `fd` is a bug. Four uses answer questions only the engine can answer,
and they stay:

- `...(fd ? [] : [t("DETAIL_W1", …)])` — `root_merge` has no ModsConfig.xml, so
  there is no W1 state file to report.
- `if (fd && badges.minimumApiVersion)` — `MIN_API` is a SMAPI concept.
- `toggle`'s two-phase confirm: `file_drop` moves a directory and wants a dry run
  first; `root_merge` installs file by file and does not.
- `isFileDrop` itself, for choosing which engine-specific detail to show.

The line between the two kinds: an engine difference is something the *engine*
decides, and a capability difference is something the *descriptor* decides. `fd`
may answer the first and never the second.

### The test

`tests/test_manage_existing.py::test_no_visible_text_names_a_game_the_engine_flag_cannot_identify`
asserts the seven retired keys are absent from `src/index.tsx`, then asserts the
four replacements are present. Static text assertion, same technique as Round 89's
`test_no_action_button_is_gated_on_the_engine_name` — and it carries the same
caveat recorded at the end of §13: a substring assertion cannot tell code from a
comment, so this test's own docstring avoids quoting the retired expressions.

### Proven, and not proven

Proven: 1056 tests pass; `tsc --noEmit` exits 0; the rebuilt bundle is 251923 B
and contains `TITLE_APP` (14), `LOADER_LINE` (7), `IMPORT_OK_NO_TOGGLE` (7),
`SUBTITLE_NO_TOGGLE` (7), while all seven retired keys are at 0 occurrences;
`validate_i18n.py` reports 448/448 with no parity gap, 52 error codes, 11 data
keys, nothing missing or empty; `validate_p0.py` and `validate_api_arity.py`
are clean.

Not proven: that a Cyberpunk panel header now reads "Decky MOD Manager —
Cyberpunk 2077" on the device. That needs a human to open the QAM and look
(`docs/ACCEPTANCE.md` §B.10).

## 15. Round 92 — the engine answered a question nobody could ask

### The row that lied by omission

`root_merge` has computed `present` on every row of `status()` since Round 87.
The value answers one of the two questions a mod list exists to answer: *are the
files this install placed still on disk?* Measured on the device (probe
`r92_deck_probe.py`, 8/8):

```
  row reports present=True while files exist     PASS  True
  row carries files=2                            PASS  2
  files deleted outside the plugin               PASS  2
  the mod is still listed after its files vanish PASS  listed
  row now reports present=False                  PASS  False
  row still claims files=2 (what it placed, not what is there) PASS  2
```

The backend was right the whole time. `src/types.ts` never declared the field,
so nothing in the panel could read it. A mod whose folder was deleted outside
the plugin — Steam's own "verify integrity of game files", a manual cleanup, a
second mod manager — rendered as installed and healthy.

This is the same failure shape as Round 89/89b/89c/89d, one layer down: the
backend and the panel disagreed about what a thing *is*, and no test compared
them. Those rounds compared engine names against capabilities. This one
compares row shapes against the type that declares them.

### What the audit found

An AST pass collected the literal keys of the dict each engine ships as a mod
row, then compared that set against `ModListEntry` in `src/types.ts`:

| row source | keys |
| --- | --- |
| `deckymod/root_merge.py::status` | `dir enabled files installed_at name packageId present txn version` |
| `deckymod/manifest.py::scan_installed_mods` + `loaderlog.annotate` | `author badges dependencies dependency_minimums dir load_author load_missing_ids load_note load_reason load_status load_version name uniqueId update_keys version` |

Eight of the union were undeclared: `badges`, `dependency_minimums`, `enabled`,
`files`, `installed_at`, `packageId`, `present`, `txn`.

**The first version of that scan was unusable** and it is worth saying why: it
treated every dict in the module carrying a `dir` or `packageId` key as a mod
row, which pulled in all of `inspect`'s `ModMeta` fields (`entry_count`,
`install_relpath`, `strip_single_root`, `supportedVersions`, …) and reported 42
"shipped" fields. The scan had to be scoped twice — by function name *and* by a
key only the row dict carries (`packageId` for root_merge, `dir` for file_drop).

### What changed

`src/types.ts` — `ModListEntry` gains the eight fields, each with the reason it
is optional. `present` carries the important one:

> Absent means "the engine does not track this", which is different from
> `false`; the panel must not show a warning for absent.

`src/index.tsx` — `openModList` now reads it next to the existing parked badge:

```tsx
if (isParked) notes.push(t("MODLIST_BADGE_DISABLED"));
if (m.present === false) notes.push(t("MODLIST_BADGE_GONE"));
```

Strict `=== false` on purpose. `if (!m.present)` would light up every file_drop
row, where the field is simply absent — a warning on 28 healthy Stardew mods.

`src/i18n/{en,zh-CN}.json` — `MODLIST_BADGE_GONE` = "files missing" / "文件已丢失",
placed after `MODLIST_BADGE_DISABLED` = "disabled" / "已禁用". 448 → 449 keys.

### The test

`tests/test_rpc_row_contract.py` (10 cases) reads the literal dicts with `ast`
rather than running an engine, because the question is about the declared shape
and not about any one install:

- `TestTheScanActuallyFindsBothSides` — both sides non-empty, so a broken scan
  cannot pass by comparing two empty sets.
- `TestEveryFieldARowCarriesIsReadable` — one case per engine, `assertEqual(set(), missing)`.
- `TestTheFieldThatWasInvisible` — `present` is declared, root_merge really
  writes it, it is declared optional, and the panel reads `m.present === false`
  while never containing `if (!m.present)`.
- `TestPackageIdIsTheRootMergeSpelling` — the other half of the same gap.

Mutation check (`.decky-probe/r92_mutate.py`, 4 shapes, zero survivors):

| what was broken | caught by |
| --- | --- |
| delete `present` from the type | 3 cases |
| read it as `!m.present` | 1 case (`test_the_panel_reads_it_as_strictly_false`) |
| stop writing it in `status()` | 2 cases |
| delete `packageId` from the type | 2 cases |

Two of the four anchors were wrong on the first attempt (`"present": bool(placed) and all(`
matched 0 times; `  packageId?: string;` matched 4 times because five interfaces
share the spelling). Both had to be widened to context-unique slices. This is
the third round in a row where a mutation harness reported SKIP rather than
SURVIVED — a SKIP is not a pass.

### Proven, and not proven

Proven: 1093 tests pass; `tsc --noEmit` exits 0; the rebuilt bundle is 252707 B
(up 784 B from 251923 B) and `MODLIST_BADGE_GONE` is in it; `validate_i18n.py`
reports 449/449 with no parity gap, 52 error codes, 11 data keys, nothing
missing or empty; `validate_p0.py` and `validate_api_arity.py` are clean; the
audit re-run reports `MISSING: none`.

Not proven: that a "files missing" badge actually appears on the device next to
a mod whose folder was deleted. That needs a human to open the QAM and look
(`docs/ACCEPTANCE.md` §B.13). Also not proven: that any *other* RPC's payload
matches its TypeScript type. This round checked one shape — the mod row —
because that is where the evidence of harm was.

## 16. Round 93 — 一个字段说得出、看不到，另两个声明了、不存在

Round 92 只审了 `ModListEntry` 一个形状。这一轮把同一问法推到 `status()` 的
三层：顶层载荷、`state`、以及嵌在里面的 `paths` / `game` / `loader_log`。

### 审计结果（三个只读脚本）

| 层 | 声明处 | 结果 |
| --- | --- | --- |
| 顶层载荷 | `StatusData`（12） | 三个引擎都干净；`catalog` 由 `main.py:135` 的 `data["catalog"] = ...` 在下标赋值里挂上，引擎侧看不到 |
| `state` | `StateInfo`（19） | 干净。xml_list 只填 4 个（`activeMods`/`fp`/`error`/`detail`），另两个填 15 个 |
| `paths` | `StatusPaths`（7→8） | **`write_roots` 漏声明**（只有 `RootMergeEngine` 发它） |
| `game` | `GameInfo`（4） | 干净，三个引擎都填 4 个 |
| `loader_log` | `LoaderLogData`（10→9） | **双向错**：多声明 `counts`/`path`，漏声明 `unknown` |

`loader_log` 的那一处在设备上是这样的（Stardew，28 个 mod）：

```json
{"available": true, "loaded": 23, "content_packs": 4, "skipped": 1,
 "patched": 13, "unknown": 0, "truncated": false}
```

`unknown: 0` 就是「装了但游戏日志里没提到它」的 mod 数。它从第 40 轮起就在发，
类型里没有，于是**面板从来没有显示过这一块唯一存在的理由**。

### 为什么审计脚本先报了假警

第一版把「含 `state` 键的 dict 里最大的那个兄弟 dict」当 `state`。在 xml_list
引擎上 `state` 只有 4 个键、`paths` 有 6 个，于是抓到的是 `paths`，报出
「6 个未声明字段」——全是假的。改成按字面键名取值：

```python
for k, v in zip(d.keys, d.values):
    if isinstance(k, ast.Constant) and k.value == "state" and isinstance(v, ast.Dict):
        state = _keys(v)
```

反方向那个脚本第一版只认字典字面量 `{"catalog": ...}`，漏了 `data["catalog"] = ...`
的下标赋值，把一个活字段报成「面板读了但没人写」。**两条假发现都出在探测器本身，
不在产品上。**

### 改了什么

- `LoaderLogData`：删 `counts`、`path`；加 `unknown?: number`；给 `detail` 补注释
  说明只有失败分支发它。
- `StatusPaths`：加 `write_roots?: string[]`，注释写明「另外两个引擎整个省略这个
  键，而不是发空列表——『这个引擎没有写根』和『它一个都没配』是不同的事实」。
- 面板 loader-log 行加 `ll.unknown`，**为 0 时不显示**：

```tsx
{ll.unknown ? " " + t("LOADER_LOG_UNKNOWN", "{n} not loaded", { n: String(ll.unknown) }) : ""}
```

- i18n 449 → 450（`LOADER_LOG_UNKNOWN` = "not loaded" / "未被加载"）。

### 测试与变异

`tests/test_status_shape_contract.py` 9 例。其中两条是**防静默通过**的：扫描必须
在三个引擎上都产出 ≥8 个顶层键，四个 interface 的声明必须 ≥4 个字段——否则「两个
空集相等」会让契约测试永远绿。

变异 6 个全抓（基线 `ran=1102 failed=0`）：

| 改坏什么 | 抓它的用例数 |
| --- | --- |
| 从 `src/types.ts` 删 `unknown` | 1 |
| 从 `summarize()` 删 `unknown` | 3 |
| 面板不再读 `ll.unknown` | 1 |
| 把 `counts` 加回类型 | 1 |
| 从 `StatusPaths` 删 `write_roots` | 1 |
| `status()` 不再发 `loader_log` | 4 |

### Proven, not proven

已证：三个引擎的三层载荷与 TS 声明逐字段对齐（三个脚本 + 9 个契约用例）；
`present`/`unknown` 两个「算得出、读不到」的字段现在都有类型、有读取、有测试；
6 个变异无一存活；`tsc --noEmit` 与 `rollup -c` 都通过，产物 252978 B。

未证：**像素**。`ll.unknown` 那半行字没有任何人在屏幕上见过（打开 QAM 需要真人按
`...`，§B.7 记了四条失败路径）。也未审其余 29 个 RPC 的载荷与类型。

---

## 17. Round 94 — 尺子推到 30 个 RPC

前两轮的检查各自只覆盖一个 RPC：Round 92 审 `status()` 的 mod 行，Round 93 审
`status()` 的五层。这一轮把同一把尺子推到全部 30 个公开 RPC：**引擎在信封里写
的每个字段，`src/api.ts` 为该 RPC 声明的 TypeScript 类型必须能命名它。**

### 审计结果

```
AUDITED 11   PROBLEMS 4   NOT-AUDITED 12
```

四个 PROBLEM 里只有两个是运行期缺陷：

| RPC | 缺的字段 | 判定 |
| --- | --- | --- |
| `install_loader` | `files`/`installed`/`replaced`/`replaces`/`total_bytes` | **真缺陷**：`src/index.tsx:456` 的 `{ n: String(dd.files ?? 0), pid: ... }` 一直在读 `files` |
| `handover_mods` | `confirm_key`/`confirm_text`/`confirm_vars`/`log_path`/`plan`/`targets` | **真缺陷**：wrapper 返回 `OpEnvelope`，同文件 `callableHandles` 却声明 `Envelope<HandoverData>`，而 `HandoverData` 只写成功那一半 |
| `inspect` | `files`/`ignored`/`replaces` | 只有 root_merge 发，面板零读取 → 补声明 |
| `rollback` | `removed_new`/`restored_from` | `grep` 零命中 → 补声明 |

**「后端写了、类型没声明」有两种后果**：一种是面板读它时读不到（`dd.files`
就是，`tsc` 之前靠 `as` 或结构兼容蒙过去），另一种是面板还没想起来读。
审计脚本一律报 PROBLEM，`grep` 才分得出。

### 补了 17 个字段，删了 2 个接口

`InspectData` +3（含新的 `InspectFile`）、`ConfirmData` +5、`OpResultData` +12；
删 `HandoverData` 与 `ReclaimData` 两个只描述成功那一半的死接口。
`src/api.ts` 两行 `callableHandles` 改成与它自己的 wrapper 一致——**不是反过来**，
wrapper 返回什么由后端决定。

**形状都是读构造点读出来的**：`replaces` 是 `string[]` 不是 `number`（第一次看到
`len(...)` 猜错了），`InspectFile` 有 `member` 字段（`root_merge.py:306-307` 的
`{"member": raw, "target": target, "bytes": info.file_size}`）。

### tsc 照出一处潜伏的错

`src/autoImport.tsx:78` 原来 `let ins: OpEnvelope;` 接 `inspectZip()`——
后者一直返回 `Envelope<InspectData>`，以前靠结构类型碰巧兼容。`OpResultData`
一旦有了 `files: number`，就与 `InspectData.files: InspectFile[]` 冲突：

```
src/autoImport.tsx(78,7): error TS2322: Type 'Envelope<InspectData>' is not assignable to type 'OpEnvelope'.
```

改成 `Envelope<InspectData>` 即可。**这条错误不是本轮引入的，是被补全的声明照出来的。**

### 变异 6 个全抓

| 改坏什么 | 抓它的用例数 |
| --- | --- |
| 从 `OpResultData` 删 `files` | 1 |
| 删 `restored_from`+`removed_new` | 2 |
| 把成功专属 handle 放回 `Envelope<HandoverData>` | 4 |
| 停止跟随薄壳 hop | 2 |
| 停止展开 union 别名 | 3 |
| 声明一个没人发的字段 | 1 |

### Proven, not proven

已证：18 个委托给引擎的 RPC 双向对齐；6 个变异零存活；`Ran 1115 / OK`；
`tsc --noEmit` 与 `rollup -c` 通过。产物 **252978 B / `19c51091…`——与 Round 93
已部署的那份逐字节相同**，因为类型不进 bundle。

未证：**像素**（本轮没有新增可见文案，所以也没新增目视项）；**12 个 RPC 的信封
仍未检查**——它们在 `main.py` 自己拼或用 `envelope.ok` 别名，其中
`reclaim_quarantine` 的 `accepted`/`refused`/`removed`/`bytes` 是被
`FROM_MAIN_OR_MODULES` **显式豁免**的，豁免不等于检查过；**补的 17 个字段里 16 个
还没有 UI 读**。

## 18. Round 95 — 两句话，一句少了变量，一句少了对象

这一轮不是计划里的项。它是在审计别的东西时顺手问了一句「`t()` 传的变量和字典里
的花括号对得上吗」，答案是不对，两处。

### `INBOX_SUB`：六个文件夹的位置是一行空白

两个字典都写 `"Inbox: {path}\n..."`，调用点传 `{ roots: ... }`：

```tsx
t("INBOX_SUB",
  "Looking in:\n{roots}\nA = preview / import · B = back. ...",
  { roots: (data?.roots || []).map(...).join("\n") || ... })
```

`format()` 的行为是「替换模板里出现的名字，其余忽略」，所以 `{path}` 原样消失、
`roots` 无处可去，弹窗读作「Inbox: 」加一行空。设备上那是两个根、十二个归档。

**这一处最值得记的不是 bug，是它为什么看不见**：`grep INBOX_SUB` 会命中第二参数
里的 `{roots}`，看上去完全正常。但 `t()` 的查找链是
`zh-CN → en → fallback → key`，**只要字典里有这个键，fallback 一个字都不会被用**。
所以「源码里读到的文案」和「屏幕上出现的文案」在这一处是两个不同的字符串。

### `STATUS_FAILED`：模板被当作正文印出来

```tsx
message: res.code || t("STATUS_FAILED", "Failed"),   // 没有第三个参数
```

`STATUS_FAILED` 是 `"Failed: {msg}"`。`format(template, undefined)` 直接返回模板，
于是那行显示 `Failed: {msg}`——连花括号。改成 `t("ERR_TITLE")`
（`"Something went wrong."`，没有占位符）。另两处调用都传了 `{ msg }`。

### 三层守护

`tests/test_i18n_placeholders.py`，9 例：

1. **跨语言**：每个键的 en/zh 占位符集合必须相同。
2. **跨边界**：每个 `t("KEY", ...)` 调用点必须绑定该键文本要求的每个变量，
   两种写法都认（`name: value` 与 ES2015 简写 `{ name }`）。
3. **自检**：扫描器必须真的找到东西——420 个调用点、60+ 带花括号的键、两字典
   各 440+ 条。一条匹配不到任何东西的规则会满足其余所有断言。

外加两个命名回归（`INBOX_SUB` 与 `STATUS_FAILED`）：只写通用规则的测试可以被
「把规则放宽」满足，真正发生过的两次事故各留一条。

### 守卫自己的第一版被 fallback 骗过

变异检查抓到的。把调用改回 `{ path: ... }` 时守卫仍然通过——因为 `_supplies()`
在原始参数字符串里搜 `\bpath\s*:`，而第二参数（英文 fallback）里就写着
`{roots}`，`_strip_literals()` 之前那个搜索把字面量内容也当代码看了。

**这与缺陷一是同一个成因**：第二参数的内容冒充了第一参数的契约。加了
`_strip_literals()`（把字符串字面量内容清空、保留引号）之后该变异被抓住。

### 孤儿键：第三次用同一个错误判据

第一次按字面 `t("KEY")` 数，报 28 个孤儿，全是真的被间接引用：`CONFIRM_*`
来自后端 `data.confirm_key`、`LIMIT_*`/`CP_LIMIT_*` 来自描述符
`known_limitation_keys`、`USER_LIMIT_*` 来自 `deckymod/user_games.py`、
`HIST_*` 来自 `src/index.tsx:139` 的 `verbKey` 两张表。Round 85 已经学过这条；
能用三个来源都成立的判据只有一个负判据：**键名除字典外在 `src`/`deckymod`/
`registry`/`main.py` 全域都搜不到，才算死键。**

### 变异 5 个

| 改坏什么 | 结果 |
| --- | --- |
| 英文文本改回 `{path}` | caught（3 例） |
| 中文文本改回 `{path}` | caught（2 例） |
| 调用点改回传 `path` | caught（2 例）——**首轮存活**，见上 |
| `STATUS_FAILED` 不带变量渲染 | caught（2 例） |
| 破坏调用点扫描器 | caught（1 例） |

### Proven, not proven

已证：两字典 450/450 且占位符集合一致；420 个调用点全部通过；5 个变异零存活；
`Ran 1124 / OK`；`tsc --noEmit` 与 `rollup -c` 通过；产物 **252974 B /
`b2fb6b9e…`**（比 Round 93/94 的 252978 少 4 字节——`Inbox: {path}` 比
`Looking in:\n{roots}` 长，而旧串在产物里内联了两次），产物里 `Inbox: {path}`
出现 **0** 次。

未证：**像素**——两处修复都在需要用户主动打开的弹窗里（inbox 列表与最后结果行），
一项都没在屏幕上见过，§B.16 的 Z1–Z4 全部 `DEVICE`；**守卫只管占位符**，不管
语法、长度、语气，一个不含花括号的句子仍然可以整句错；**只覆盖 `t()`**，
`errorText()`/`categoryText()`/`reasonText()` 是拼键名，它们今天恰好不收变量，
所以这条检查管不到它们。

## 19. Round 96 — 尺子推到 `main.py` 自己拼的信封，遇到三个说错话的类型

### 为什么还有一寸没量

Round 94 之后，`tests/test_rpc_payload_surface.py` 覆盖了 18 个「委托给引擎」的
RPC。剩下 12 个被写进 `NOT_FROM_AN_ENGINE` 名单——**名单是备忘，不是检查**。
它们的 payload 不出自 `engine.X()`：来自模块函数、`main.py` 内联的 `ok({...})`，
或者两者在不同分支里各发一半。

### 量出来的三个（同一个错）

```
download_url       declares OpEnvelope    sends downloaded/inspect/install_allowed/mod/source
gh_download        declares OpEnvelope    sends 同上
fetch_dependencies declares OpEnvelope    sends deps/attempted/rounds/warnings/still_missing/...
```

三个都写了 `ConfirmData | OpResultData`，而实际发的是第三种形状：

| RPC | 真正的 phase | 真正发的字段 |
|---|---|---|
| `download_url` / `gh_download` | `inspect` → `confirm` → （转发 `engine.install`） | `downloaded`/`mod`/`inspect`/`install_allowed`/`source`/`note` |
| `fetch_dependencies` | `installed` | `deps`（每行 7 个键）/`fetchable`/`total`/`attempted`/`warnings`/`still_missing` |

### 为什么没被发现

**两个原因叠在一起，缺一个都不至于**：

1. 声明被 `as Promise<Envelope<...>>` 压住。那个 cast 是编译器唯一能反对的
   地方，而它的全部作用就是让反对不发生。
2. `gh_download` / `download_url` 在 `src/` 里**零调用点**。没有调用点就没有
   运行时路径，没有运行时路径就没有人会报错。三个里只有一个
   （`fetch_dependencies`）有 UI，而它自己声明了一份本地 `DepPlanData`，
   于是两侧各自漂移、互不校验。

### 顺带照出一个真冲突

`deps.run` 的 `installed` 是**数量**，`OpResultData.installed` 是**包 id**。
把类型说实话之后 `tsc` 立刻报：

```
src/depsFlow.tsx(131,9): error TS2322: Type 'DepPlanData' is not assignable to
  type 'OpEnvelope'... Types of property 'installed' are incompatible.
  Type 'number | undefined' is not assignable to type 'string | undefined'.
```

一个词，两个事实。合并会让其中一个变成谎话，所以分成两个接口，
并加一条只针对这件事的断言。

### 面板上看不出变化

这一轮没有一处新文案、没有一处新控件。`dist/index.js` 反而**小了 20 字节**
（252974 → 252954），因为 `gh_download`/`download_url` 零调用点，改它们的类型
声明让可摇树的部分被摇掉了一点。

**所以这一轮的验收只能是类型层与测试层**：

* `Ran 1131 tests` / `OK (skipped=16)`
* `tsc --noEmit` exit 0（而改之前它在 `src/depsFlow.tsx:131` 报错）
* 7 个变异全抓（第一轮 4 个存活，见下）

### 四个存活的变异，四个真缺口

```
SURVIVED claim the download flow is an OpEnvelope      src/api.ts
SURVIVED claim the dependency flow is an OpEnvelope    src/api.ts
SURVIVED stop reading subscript appends                tests/...
SURVIVED lose one main-assembled rpc                   tests/...
```

* 前两个：读取方偏好 `callableHandles`，于是改 `invoke<T>` 那一半永远不会被看见。
  补「两处声明必须一致」（解包 `Envelope<>`/`Promise<>` 后比集合）后 caught。
* 第三个：扫描器**有能力**读 `data["catalog"] = ...`（Round 93 的教训），
  但本轮**没有任何用例要求它这么做**。补一条用合成 AST 的用例后 caught。
* 第四个：把表里删一行，所有断言只会变宽松。补「表里恰好 11 项且逐名列出」后
  caught。

**这四条都不是产品缺陷，是检查的缺口**——而它们能让整轮审计看起来是绿的。

### Proven / not proven

**Proven（代码层）**：30 个公开 RPC 的载荷现在全部有类型可命名；三个说错话的
类型已改成三个新接口；`installed` 的一物两义已分成两个 interface 并各有断言；
两处声明（`invoke` 与 `callableHandles`）已被一条测试缝上。

**Not proven**：没有一张屏幕截图。这一轮不产生任何可见变化，所以也没有可截的东西。
`gh_download`/`download_url` 仍然零调用点——类型说实话了，但**没有 UI 走这条路**，
那两个 RPC 是留着等 UI 还是该删，是一个待决定的问题，不是待修的缺陷。

---

## 20. Round 99 — 一个写着「只检测」的描述符，能装进去两个文件

这一轮面板没有变。它变的是**面板依赖的那句话是不是真的**：`E_CAPABILITY_DISABLED`
的弹窗从 Round 78 起就是「这个动作在这个版本里不可用」，而 Round 99 发现其中一个
原因从来没有生效过。

### 三向比对长什么样

| 层 | 位置 | 形态 |
|---|---|---|
| 声明 | `registry/games/*.json` 的 `capabilities` | JSON 布尔值 |
| 执行 | `deckymod/*.py` 的 `_gate("x")` / `caps.get("x")` | 一行 Python |
| 读取 | `src/**/*.tsx` 的 `caps.x` | 一行 TSX |

21 个能力名，5 个描述符。结果四类：误报一个（`network_download` 由
`main.py:_network_download_gate()` 执行——**执行代码不必叫 `_gate`**）、描述性三个、
真缺陷一个。

### 真缺陷与它的形状

```python
# 修复前：报错文案写着 detection_only，代码读的是 force_read_only
if d.get("force_read_only"):
    raise ModError("E_CAPABILITY_DISABLED",
                   detail="descriptor is read-only; writes are disabled (detection_only)")

# 修复后：两把锁都认
caps = d.get("capabilities") or {}
if d.get("force_read_only") or caps.get("detection_only"):
    raise ModError("E_CAPABILITY_DISABLED",
                   detail="descriptor is read-only; writes are disabled (detection_only)")
```

合成树上驱动出来的三行：

```
neither               detection_only=None  force_read_only=None  -> ok=True   files=2
detection_only only   detection_only=True  force_read_only=None  -> ok=True   files=2   ← 承诺无效
force_read_only only  detection_only=False force_read_only=True  -> ok=False  E_CAPABILITY_DISABLED  files=0
```

### 面板侧的后果，以及为什么没人在屏幕上见过

`E_CAPABILITY_DISABLED` 的弹窗本身没问题，问题在它**没有出现**。一个 `detection_only`
为真的描述符本该在用户点「导入」时就拒绝，实际却把文件写进了游戏目录，然后把
`MOD_INSTALLED` 记进 journal，面板随后把那个 mod 正常列出来。**面板没有撒谎——它如实
显示了一个不该发生的事实。**

已发布的三个描述符都不受影响（`factorio` 两个键都有、另外两个 `detection_only` 是
false），所以没有任何用户见过这个。

### 两条自己的错，都记在这里

1. **审计第一版只找 `_gate(...)`**，于是把 `network_download` 报成没人执行。执行代码
   不必叫 `_gate`——这条现在写进测试的 `_enforced_capability_names()`，它同时认
   `_gate("x")`、`caps.get("x")`、`caps["x"]`。
2. **豁免名单的散文从来没被解析过**。变异「说 `main.py` 执行了 `detection_only`」
   第一轮 **SURVIVED**——因为名字在别处出现过就算过关，那句 `why` 是纯装饰。修法是让
   它承重：必须以 `<file>.py:<fn>()` 开头、文件存在、函数存在、**那个文件真的出现这个
   能力名**。**无人解析的散文不是文档。**

### Proven / not proven

**Proven（代码层）**：`detection_only` 与 `force_read_only` 各自单独都能拒写，两个都
不设时允许写入（控制组）；9 个 `_check_write_allowed` 调用点走同一个守卫；6 个变异
零存活。

**Not proven**：没有一张屏幕截图。这条修复不产生新的可见文字，也没有可截的东西——它
只是让一句早就在弹窗里的话变成真的。三个「描述性」能力的判定是我的判断，不是代码事实。

## 21. Round 100 — 一个前缀承诺一种语义

Round 99 的问法是「声明 / 执行 / 读取三方比对」。这一轮把它推到错误码：52 个码，
`deckymod/errors.py` 声明它们，某处抛出它们，两个字典给它们句子——三条路从来没有一条
测试同时看过。

### 第一版报了 8 个码「从未被抛出」，其中 5 个是扫描器的错

扫描器只找 `ModError("E_X")` 与 `err("E_X")` 两种直接写法。一个码实际能走至少四条旁路：

| 旁路 | 代码 |
| --- | --- |
| errno 表 | `errno.ENOSPC: "E_NO_SPACE"` — `deckymod/fsops.py:37` |
| reason 表 | `"DL_RATE_LIMIT": "E_BRIDGE"` — `deckymod/auto_import.py:39` |
| 默认参数 | `det.get("on_missing_launcher", "E_LOADER_MISSING")` — `deckymod/smapi.py:305` |
| 前端合成 | `code: "E_BACKEND_UNREACHABLE"` — `src/api.ts:53` |

**判据改成「作为字面量在前后端出现过」**，而不是「被直接调用过」。这比「可达」弱，
文件里也这么写了——三个码（`E_LOADER_REQUIRED` / `E_PROTON_PREFIX_MISSING` /
`E_BACKEND_UNREACHABLE`）按设计不可达，`registry/games/rimworld.json:36` 原文：
“retained in the error table only as wording for planned games”。

### 面板这一侧：唯一的改动是一个名字

`ERR_TITLE` 是 Round 95 加的通用标题（“Something went wrong.”），用来替换一个没传变量
的 `STATUS_FAILED`。它占着 `ERR_` 前缀——而 `ERR_<CODE>` 承诺的是「某个码的句子」。
新测试按前缀枚举的那一刻就撞上了：

```
TEXT_FOR_NOTHING ['TITLE']
```

改名 `ERROR_TITLE`，两处调用点（`src/index.tsx:1094`、`src/components/ErrorView.tsx:28`）。

**两次都漏过一处，暴露了同一件事**：先只改了 `index.tsx`，`validate_i18n.py` 报
`USED_BUT_MISSING_EN ['ERR_TITLE']` 才发现 `ErrorView.tsx` 还在用。**同一个键的调用点
分散在两个文件里，改一处不会报错、只会在校验器里露出来。**

### 测试

`tests/test_error_surface_contract.py`，12 例。最有价值的一条是
`test_the_scanner_sees_more_than_the_two_direct_call_forms`：它断言「字面量扫描找到的
比直接调用扫描多」——如果哪天字面量扫描塌回只认调用点，这条立刻红。**它是这一轮那个
bug 的专属守卫，不是对产品的断言。**

变异 6 个零存活，前两个首轮是 SKIP 不是 caught：anchor 从记忆里抄的文案
（“There is no room left on the device…”）与文件里的实际值（“Not enough free space to
complete the operation.”）不符，命中 0 次。按 Round 92 的规矩 SKIP 记作 survivor。

### 另一处假阳性

查网络门控覆盖时，`_network_download_gate()` 是普通函数（`ast.Name`），我的扫描器只认
方法调用（`ast.Attribute`），报出「5 个网络 RPC 一个都没被门控」。改认 `ast.Name` 后
`GATED (5)`，与 `main.py:837/853/876/930/972` 五处一一对齐，`NETWORK-CAPABLE BUT NOT
GATED: []`。**这条把第 44 项从「可能的缺陷」降级为「测试覆盖缺口」。**

### Proven / not proven

- **Proven**：52 个码每个都有两语言句子、每个都作为字面量出现在产品里、13 个分类各有
  文案、两字典互相对齐；`ERR_` 前缀现在只剩一种含义（`ERROR_TITLE` 移出）。
- **Not proven**：可达性。断言说的是「这个名字在代码里出现过」，不是「有一条路径会产生
  它」。新增一个码却没有任何路径抛出它，这一轮不会被抓到（第 46 项）。
- **Not proven**：像素。改名不改变屏幕上任何一个字。

## 22. Round 101 — 面板上三行「已知限制」，标题与正文各说各的

Stardew 的「已知限制」在面板上渲染六行。每一行由两段拼成：一句小标题，来自
`known_limitation_keys` 按下标查字典；一段正文，来自同一描述符的 `known_limitations`。

```tsx
const limitationKeys = status?.known_limitation_keys || [];
const limitations = limitationKeys.length
  ? limitationKeys.map((k) => t(k))
  : (status?.known_limitations || []);
```

两列按下标配对——**这个 `map` 就是全部的契约**，而它没有任何地方写着「两列必须等长
且同序」。

### 修之前那三行长什么样

```
第 4 行   标题  没有全游戏一键安装，不装加载器，不访问 Proton 前缀……
          正文  GITHUB COVERAGE: downloads come from GitHub Releases …
第 5 行   标题  GitHub 覆盖面：热门 MOD 常常只在 Download 发布……
          正文  DIRECT URL: a user-supplied https link is downloaded as-is …
第 6 行   标题  直连 URL：没有仓库级别的信任锚……
          正文  No universal one-click install, no Workshop, no loaders install …
```

三行的标题与正文全部错开一行。用户在设备上看到的就是这个——**面板没有崩，也没有
报错，只是说了三句前后不搭的话**。这类缺陷不会有 traceback，不会有失败日志，只有
一个读得懂的人才会觉得别扭。

### 哪一列是对的

字典是对的。`LIMIT_GH_COVERAGE` 的英文值确实是 `"GITHUB COVERAGE: …"`，
`LIMIT_DIRECT_URL` 确实是 `"DIRECT URL: …"`，`LIMIT_NO_UNIVERSAL` 确实是
`"No universal one-click install …"`。错的只有描述符里 `known_limitation_keys`
的顺序：三个键像换座位一样转了一圈（3→4→5）。

所以修法是**重排描述符，不动字典**。这一点值得写下来，因为第一版笔记记的是
「字典值与键名也整组错位」——**如果照那个记录去改，会把正确的数据改坏。**

### 为什么 1160 条用例一条都没响

Round 95 的孤儿键检查把「来自数据的键」整批豁免了：`known_limitation_keys`、
`data.confirm_key` 挑的 `CONFIRM_*`、`reasonText()` 拼的 `ERRR_*`。豁免的理由是对的
——它们确实不在 `src/` 里作为字面量出现。**但豁免之后，没有任何第二道检查接住这批键。**

证据是一个注入实验：往 `registry/games/rimworld.json` 的 `known_limitation_keys` 塞
一个两个字典里都没有的 `LIMIT_THIS_KEY_DOES_NOT_EXIST`，跑全量 —— **1160 条，全绿。**

### 新检查怎么工作

`tests/test_descriptor_key_alignment.py`（11 例）比三样东西：

| 比什么 | 抓什么 |
|---|---|
| 两列等长 | 少写/多写一条键 |
| 每一行主题相同 | 轮转（本轮这个缺陷） |
| 每个键名与自己字典值的主题相同 | 字典值被调换 |
| 数据声明的每个键在两字典里都存在 | 键名写错 |

「主题相同」是**词重叠启发式**：键名去掉族前缀（`LIMIT_`/`CP_LIMIT_`/`USER_LIMIT_`）
与虚词后的词，与文本里的词取交集，允许子串（`GH` ⊂ `GITHUB`）。它故意松，职责只是
发现「两件不相干的事被排到同一行」。

**这条启发式自己也有一条测试**（`test_the_heuristic_can_still_fail`）：把真实错位的那
一对喂进去，断言它返回空集。没有这一条，整组检查可能恒真——Round 97 与 Round 101
的教训是同一句：**一个报「0 个问题」的审计，要先证明它能报出问题。**

### 变异结果

```
BASELINE (0, 'OK')
caught   rotate the stardew keys back           FAILED (failures=1)
caught   name a key no dictionary carries       FAILED (failures=1)
caught   drop a key but keep its sentence       FAILED (failures=2)
caught   swap two subjects in the dictionary    FAILED (failures=1)
caught   rename a user-game key                 FAILED (failures=1)
SURVIVORS: []
```

**第 4 条首轮 SURVIVED，是真的存活。** 当时只比「描述符散文 vs 键名」，没人比
「键名 vs 它自己的字典值」——把 `LIMIT_GH_COVERAGE` 的值改成 `"DIRECT URL` 之后
其余 10 条全绿。补上第三列的比较才抓住。**三列任意两列对齐都不蕴含第三列。**

### 设备上的证据

- 设备原本就带着错位的顺序（sha256 `8334854f…714f5d8`），即这个缺陷**真的发布过**
- 部署正确的 `stardew.json`（sha256 `7734fc2c…52308c5`）后重载
- `.decky-probe/r101_deck.py` 经真实 Decky WS：`columns are equal length PASS`、
  `every row is one subject PASS []`
- 同一套逻辑喂旧顺序 → `[(3,'LIMIT_NO_UNIVERSAL'),(4,'LIMIT_GH_COVERAGE'),
  (5,'LIMIT_DIRECT_URL')]`，**精确报出那三行**

### 没证明的

- **像素**：三行现在搭对了，但没人看过屏幕。`ACCEPTANCE.md §B.20` 的 A1–A3 是这一项。
- **只用了一种启发式**。真的同义但用词不同的键（`LIMIT_SIZE` vs「bytes are capped」）
  会误报。遇到时正确做法是**改键名让它可读**，不是给检查开白名单。

---

## 23. Round 102 — 确认弹窗里那句话说不出的话，和它背后那个没人命名过的对象

### 这一轮问的是「模板与变量」

面板第一次渲染确认文本是在 `src/components/ConfirmModal.tsx:48-50`：

```tsx
const text = data.confirm_key
  ? t(data.confirm_key, data.confirm_text, data.confirm_vars)
  : data.confirm_text;
```

`data.confirm_key` 是后端挑的字典键，`data.confirm_vars` 是后端给的变量。模板决定
必须有哪些变量——**但没有任何东西比过这两者**。Round 95 的孤儿键检查只能证明
「这个键有人在用」，证明不了「用它的那句话拿到了它要的东西」。

### `format()` 决定了没人比会是什么后果

```ts
export function format(template, vars) {
  if (!vars) return template;
  return template.replace(/\{(\w+)\}/g, (_m, k) => {
    const v = vars[k];
    return v == null ? "" : String(v);
  });
}
```

**缺的变量渲染成空串**，不抛错、不回落。实测：

```
CONFIRM_INSTALL_XML 缺 target / state → 'Install Some Mod (some.mod) to ? State file: '
CONFIRM_HANDOVER    缺 what           → 'Move  deployment entr(y/ies) into the quarantine? ...'
```

名字没了、框住它的标点还在，所以屏幕上看起来像错字，不像 bug。

### 审计结果：`MISSING 0`

10 个确认分支（8 个不同键）逐一比对模板占位符与该分支的 `confirm_vars`：

```
PAIRS FOUND 10   DISTINCT KEYS 8
MISSING 0        NO_TEMPLATE 0
EXTRA 4          VARIABLE_KEY 1
```

- `EXTRA` 是 `CONFIRM_HANDOVER` 的 `what`（`deckymod/engine.py:809` 与
  `deckymod/smapi.py:1794` 各算一个）。它**是死载荷**：两个模板的占位符只有 `{n}`，
  `grep -rn '"what"\|\.what\b' src/` 零命中，`git log -S'{what}'` 空——自 Round 55
  起就没被渲染过。`handover.describe()` 输出的是英文散文（`"2 symbolic link(s): Automate,
  StardewUI"`），塞进中文弹窗会破坏本地化；`plan.moved` 已带结构化名字。**判定不修，
  这是产品决定，不是缺陷。**
- `VARIABLE_KEY` 是 `deckymod/smapi.py:1066` 的 `key` 变量，三行前按 `dependents`
  赋值成 `CONFIRM_ENABLE` / `CONFIRM_DISABLE` / `CONFIRM_DISABLE_WITH_DEPENDENTS`。
  三个模板的需求全部满足，只是 `extra=['n','who']`。**不是缺陷。**

### 真正的发现：`plan` 这个嵌套对象

`ConfirmPlan` 在 `src/types.ts` 里从来没有被双向比对过——Rounds 92/93/94/96/101 查的
**全是顶层形状**。而下载流那条更糟：`plan?: Record<string, unknown>`，`unknown`
永远检查不到。

AST 审计（按函数作用域解析 `plan = {...}` / `"plan": plan` / `plan["k"] = v`）：

```
SENT (28)                 DECLARED-BUT-UNSENT
['bytes','core_first',                none
 'dir','files',               （原有 14 个全都被某个分支发送）
 'fomod_selected',
 'fomod_warnings',
 'free_w1','free_w2','from',
 'fs_posix','moved','name',
 'note','op','packageId',
 'parked','previously_managed',
 'quarantine','refused',
 'strategy','to','txn','txns',
 'uniqueId','version','w1',
 'w2','was_enabled']

SENT-BUT-UNDECLARED (14):
['bytes','dir','files','fomod_selected','fomod_warnings','moved','note',
 'parked','previously_managed','refused','strategy','txn','txns','uniqueId']
```

**14 个键引擎早就在发，类型一个都没命名。** 面板目前只读 `plan.packageId` 一个
（`src/index.tsx:132`），`plan.moved` 也不读（`:1834` 读的是信封顶层的 `d.moved`）。
所以这 14 个字段**声明它们不等于把它们送到用户眼前**——声明只是让「后端发了」和
「读者能看见」这两件事第一次同时成立。

### 审计脚本本身翻车四次

| 版本 | 错在哪 | 症状 |
|---|---|---|
| 1 | opener 只有 `'"plan": {'` | 漏掉别名写法，8 个正确发送的字段报成「声明了没发」 |
| 2 | 加了别名后按变量名池化 | `plan` 是 6 个方法里的局部变量、4 种形状 → 凭空造出 5 个字段 |
| 3 | opener 是 `'{"root":'` | `root` 本身永远收不到，`ArchiveModRoot` 报缺 `root` |
| 4 | opener 与实现不符 | `InspectFile`/`ArchiveModRoot` 报 `NOTHING SENT` |
| AST | 按函数作用域 + 三种写法 | 两边都干净 |

**四次都是同一个病**：扫描器对「代码长什么样」有假设，而假设错了它会给一个自信的
错答案。这是 Round 93（最大兄弟 dict）、Round 94（没展开的 union 别名）、
Round 96（跨行正则匹配到泛型定义）、Round 101（把两列当一列比）以来的第五次。

### 新测试 12 例

`tests/test_confirm_placeholder_contract.py`：

- `TestTheScanFindsTheBranches`（4）——含「每个分支至少解析出一个键」，它首跑就抓到
  两个 `IfExp` 分支（`"CONFIRM_ENABLE" if enabled else "CONFIRM_DISABLE"`）没被展开
- `TestEveryTemplateFitsTheBranchThatSendsIt`（2）——核心，两语言都查（中文 Deck 先
  查 `zh-CN`，译者可以加英文没有的占位符）
- `TestThePlanObjectInsideTheConfirmEnvelope`（4）
- `TestThisCheckerCanStillFail`（2）——拿真实数据喂，证明它报得出问题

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

### 已证明的

- 10 个确认分支的模板占位符**全部**被该分支的 `confirm_vars` 提供（两语言）
- `ConfirmPlan` 28 个发送键与 28 个声明字段**双向相等**
- 6 个变异全部被抓住，没有一个是「改了也不响」

### 没证明的

- **像素**：屏幕上这 14 个字段一个都没显示，这一轮不改变任何可见内容。`ACCEPTANCE.md
  §B.21` 的 A1–A3 只验「确认弹窗的文案没有塌陷」，那是回归面，不是新功能。
- **`CONFIRM_HANDOVER` 丢掉的「从哪里搬出来」**：分支散文写 `out of Mods/`，共享模板
  写 `into the quarantine`。判定为「模板比散文更泛」，不修——`where` 是硬编码路径，
  和 `what` 一样会破坏本地化。
- **`plan?: Record<string, unknown>`** 在下载流那两处仍是 `unknown`，本轮没动。

---

## 24. Round 103 — 一个码要能被看见，光"能到达"不算

### 这一轮改了两处，屏幕上都不出现新文字

Round 103 的全部改动是「让两个不该出现的字符串不再出现」：

| 改什么 | 之前屏幕上是什么 | 之后 |
|---|---|---|
| `src/uninstallFlow.tsx:61` 自造的 `E_NO_CONFIRM` | 裸串 **`E_NO_CONFIRM`** | `E_UNKNOWN` → 「出了点问题。」 |
| `registry/loaders/smapi.json` 的 `on_detect` | 无（那个键没人读） | 无（值改成实际会被抛的 `E_EXTERNAL_MANAGER`，并加 `on_detect_note`） |

第一行是用户可见的：`src/index.tsx:1094` 那条错误路径把 `res.code` 直接当 `message`，
而 `errorText(code, ...)` 找不到 `ERR_E_NO_CONFIRM` 就回落——回落到的是调用方自己传的
`res.code`。于是面板中央显示一个**没有翻译、没有句号、全大写下划线**的标记，
看起来像程序崩了一半。

### 为什么它一直没被发现

`E_NO_CONFIRM` 只在**后端答 `ok: true` 却没带 confirm 载荷**时出现。
面板每次卸载都会先调一次 `uninstall(dirName, false)`（dry run）拿确认文案，
`deckymod/smapi.py` 的 `_uninstall_inner` 在 `after_confirm=False` 时**总是**返回
`phase: "confirm"` + `confirm_key`。所以这条分支只有在后端行为改变时才可达——
它是一条「防御性」分支，而防御性分支的文案错误不会有任何测试覆盖。

这就是 Round 90 那条教训的另一面：**防御性代码也需要被读一遍**，因为它的正确性
没有运行时信号来纠正。

### 第二处：一个从来没人读的注册表键

`registry/loaders/smapi.json` 的 `external_manager` 块里，`on_detect` 写着
`E_EXTERNAL_MANAGER_READONLY`。这个码不在 `deckymod/errors.py` 的表里，而
`ModError.__init__` 会把未声明的码改写成 `E_UNKNOWN`：

```python
if code not in ERRORS:
    code = "E_UNKNOWN"
    if not detail:
        detail = "Unknown error code."
```

所以就算有人接上它，用户看到的是「Unknown error code.」——比一条真正的拒绝理由更糟。
但**更根本的是没人接**：`grep -rn "on_detect"` 全仓库只有声明处。引擎的标记来自
游戏描述符的 `loader_detection.external_manager_markers`（`deckymod/smapi.py:155`），
`:292` 抛的是 `E_EXTERNAL_MANAGER`。

这和 Round 53 修 `external_manager_markers` 时是同一句话：**key 是装饰**。

### 面板侧的新规则：词表是后端的

`tests/test_error_reachability.py` 的 `TestNobodyInventsAVocabulary` 现在钉住两件事：

1. 前端命名的每个码都必须在 `deckymod/errors.py` 的表里
2. 每个这样的码都必须有 `ERR_<code>` 文案

第一条在全仓库只有 4 个前端合成码，全部合规；第二条是本轮之前只有 3 个合规。
**第 2 条是真正承重的那条**：一个码进了表但没有文案，`errorText()` 会回落到调用方传的
英文串——那通常就是码本身。

### 豁免要写在数据里，而且测试要解析它

「未读取的 registry 键」怎么处理？直接判失败会逼着人删掉 `on_detect_note` 想解释的东西。
本轮的规则是：

> 一个键可以不被读，但必须带 `<key>_note` 解释为什么；**测试会去解析这个 note 存不存在**。

这是 Round 99 那条教训的应用：**没人解析的散文不是文档，是装饰**。上一轮的
`GATED_ELSEWHERE` 名单里，`why` 散文从没被任何测试读过，于是「真相表」可以随便写。
这次的 note 是被 `assertIn("%s_note" % key, json.dumps(raw))` 检查的。

### Proven / not proven

**Proven（代码层）**

- 五条路：`direct` 44 / `table` 49 / `frontend` 4 / `data` 1，union 50 of 52
- 不可达集合与 `planned` 分类精确相等（`E_LOADER_REQUIRED`、`E_PROTON_PREFIX_MISSING`）
- 剥注释前后 union 不变（`LOST by stripping: []`）—— 没有码靠注释活着
- 产物里 `E_NO_CONFIRM` 只剩**两处注释**（反引号包着，正则要求真引号所以正确忽略）
- 8 个变异零存活，含「面板重新发明 `E_NO_CONFIRM`」「删掉合成码的文案」

**Not proven**

- **屏幕**：没有任何可见变化可看。`ACCEPTANCE.md` 因此不新增条目——这一轮修的是
  「那个码根本到不了屏幕」，不是「屏幕上写了什么」。
- **`on_detect` 只是被记成「没人读」**，没接上。要不要让 loader 目录真的控制标记名，
  是产品决定（开放项第 53 项）。
- **`table` 路仍是启发式**：任何「值看起来像 `E_*`」的 dict 都算一条路，哪怕没人读它。
  它这次没出事，是因为唯一一个这样的地方恰好被 `data` 路自己抓了出来——**运气，不是设计**
  （开放项第 54 项）。

---

## 25. Round 104 — 描述符写了，没人读，而面板承诺了

上一轮修 `on_detect` 时我在 registry 里写下一句「this whole block is currently
UNREAD」。那是一根线头。本轮把「有没有人读这个键」问到 loader / game 目录的
**每一个**键上，答案：

```
TOTAL UNREAD KEY PATHS 131
```

131 个。判据故意宽（名字在 `main.py` + `deckymod/*.py` 里一次都没作为字符串出现过），
所以下一步不是「删 131 个键」，而是把它们**分类**：

| 键块 | 判定 |
|---|---|
| `applies_to_platform` / `install_files` / `mod_root_template` / `install_policy` / `state_mutator_ref` | 参考文档。`state_mutator_ref` 尤其说明问题：它写 `"file_drop"`，可 `deckymod/engine.py` 是 `from . import state_mutator` 直接调函数——**没有「选一个 mutator」这回事**。留着是给人读懂「这个 loader 怎么工作」的。 |
| `launch_requirements.*` | **真缺陷** |
| `external_manager.on_detect` | Round 103 已修 |

### 缺陷的形状：数据是真的，只是中间没接线

`grep -rn launch_options_template --include=*.py --include=*.ts --include=*.tsx .`
→ **0**。

六份描述符声明它（五份 `WINEDLLOVERRIDES="<dll>=n,b" %command%`，SMAPI 那份是
`"${GAME_ROOT}/StardewModdingAPI" %command%`），三句用户可见文案承诺它：

1. `registry/loaders/bepinex5.json` 的 `notes`
2. **`deckymod/root_merge.py` 的 `_loader_confirm_text`——「安装 loader」确认弹窗的最后一行**
3. `USER_LIMIT_LAUNCHOPTS`（每个用户自建游戏的限制列表）

第 2 条最糟：弹窗说完「面板会显示要粘的文本」，下一屏什么都没显示，loader 就装完了。

这和 Round 103 的 `on_detect` **不是**同一件事：那里是一个不存在的码名，这里是一份
**用户真的需要**的数据。项目反复出现的那六种缺陷（声明/执行不一致）在这里表现为
「**三处承诺 + 一个字段 + 零个读者**」。

### 改了什么

```python
# main.py:_loader_offers()
reqs = doc.get("launch_requirements") or {}
template = str(reqs.get("launch_options_template") or "").strip()
...
"launch_options_template": template,
"needs_proton": bool(reqs.get("needs_proton")),
```

```tsx
// src/index.tsx — the loader row
const opt = (ld.launch_options_template || "").trim();
const optLine = opt
  ? "\n" + t("GS_LOADER_LAUNCH_OPT", "Steam launch options: {line}", { line: opt })
  : "";
```

一行 Python、一行 TSX，中间隔着一个类型声明和一个 i18n 键。**插件仍然永不写启动项**
（`launch_option_edit` 在所有描述符里都是 false）。

### 我自己造的假通过

第一版的 `test_the_row_renders_the_template` 只断言
`launch_options_template` 与 `t("GS_LOADER_LAUNCH_OPT"` 出现在 `src/index.tsx` 里。
把 `+ optLine,` 删掉，**变异存活**——因为字段名和键名还在文件里被别处引用。

这和 Round 92 的 `if (!m.present)` 是同一类：**「出现了」不等于「用上了」**。
补 `test_the_line_is_concatenated_into_the_rows_subtitle`（截 `for (const ld of
loaders)` 到 `showListModal(` 之间，断言 `+ optLine` 落 `sub:` 之后、`onActivate`
之前）后立刻抓住。

### 变异 harness 又撞上同一块残留

`shutil.copytree(REPO, BAK)` → `PermissionError: [WinError 5]: 'C:\ai\SD\tmpg7_5o_1s'`
（崩溃套件留下的 ACL 锁定树，Round 86 就踩过）。改成**只备份要被改的那 6 个文件**。
**变异 harness 只需要它要改的文件；抄整棵树只会抄到别人的残留。**

### Proven / not proven

- **Proven（代码层）**：12 例 + 7 变异零存活。数据从描述符 → `_loader_offers` →
  `LoaderOffer` → `optLine` → `sub` 整条链有断言，且**空模板渲染空串**也有断言。
- **Proven（产物层）**：`dist/index.js` 254501 B / `73006c58…`；产物里
  `GS_LOADER_LAUNCH_OPT` 5 次、`Steam launch options: {line}` 2 次、
  `Steam 启动项：{line}` 1 次、`launch_options_template` 2 次。
- **Not proven**：**没有任何人看过那两行**（`ACCEPTANCE.md` §B.22 B1–B4 全 `DEVICE`）。
- **Not proven**：`needs_proton` 传了没人读（开放项第 55 项）。
- **Not proven**：131 个未读键里另外 ~126 个被判定为「参考文档」——**那个判定是我做的，
  不是代码事实**（开放项第 56 项，与 Round 99 第 43 项同类）。

## 26. Round 106 — 一个值以错误码的形状开头，而它不是错误码

### 面板上看到了什么

**什么都没有。** `on_external_manager` 零读者，改它的值不改变任何运行时行为。
这一轮的全部意义是：**它本来会变成什么，现在不会了。**

### 形状

`registry/games/stardew.json` 的 `loader_detection` 里：

```json
"on_external_manager": "E_EXTERNAL_MANAGER (read-only mode)"
```

`ModError` 的构造是精确查表：

```python
if code not in ERRORS:
    code = "E_UNKNOWN"
    if not detail:
        detail = "Unknown error code."
```

所以这个值的两个后果都是实测过的：

```
ModError("E_EXTERNAL_MANAGER (read-only mode)").code   -> "E_UNKNOWN"
ModError("E_EXTERNAL_MANAGER (read-only mode)").detail -> "Unknown error code."
ModError("E_EXTERNAL_MANAGER").code                    -> "E_EXTERNAL_MANAGER"
```

**若有人接上这个键**，用户会在「另一个 mod 管理器占着 Mods/」这个写得一清二楚的
条件上，看到「An unexpected error occurred. See the log for details.」——
原因不见了，只剩一个内部错误码。

### 为什么扫描器看不见它

Round 103 的判据是 `CODE_ANY_RE.fullmatch('"E_X"')`——**两端都必须是引号**。
`"E_EXTERNAL_MANAGER (read-only mode)"` 两端确实都是引号，但引号里不是一个码，
于是 `fullmatch` 不匹配，`_columns` 把它当成普通字符串**静默跳过**：既不进
「有码」那一侧，也不触发「无码」的任何告警。

新判据是 `^\s*(E_[A-Z0-9_]+)`（只要求**开头**像），配合「必须恰好是码」才算合格。
扫全 registry 的字符串值，**恰好 1 处**。

同一次扫描另有 15 个「提到码但不是码」的值（`loaders_note`、
`conflict_policy/file_collision_note`、`known_limitations/1`、`capability_gate/note`）,
它们都在散文位置、属正常——所以规则不能是「出现码名就报」。

### 这个值和 Round 103 那个值的区别

| | Round 103（`on_detect`） | Round 106（`on_external_manager`） |
|---|---|---|
| 值是什么 | 一个**不存在**的码名 `E_EXTERNAL_MANAGER_READONLY` | 一个**存在**的码名后面接了散文 |
| 会不会被改写 | 会，一律 `E_UNKNOWN` | 会，一律 `E_UNKNOWN` |
| 有没有读者 | 没有（`grep` 零命中） | 没有（`grep` 零命中） |
| 用户能不能看到 | 不能（无读者） | 不能（无读者） |
| 但 | 修的是**值**：改成 `E_EXTERNAL_MANAGER` | 修的是**值**：去掉散文 |

两次都是「数据说了它做不到的事」。第一次是名字不存在，第二次是名字存在但被
后缀污染——**同一张表的两种 miss**。

### 改了什么

```json
"on_external_manager": "E_EXTERNAL_MANAGER",
"on_external_manager_note": "...（说明为什么无读者是对的、Round 53 的约束、
                                以及原来的括号想表达什么而码的 message 已经说了）"
```

`git diff --stat` = 2 增 1 删。**后端一行没动。**

### 测试与变异

`tests/test_error_reachability.py` 从 14 例变成 24 例，新增
`TestAValueThatLooksLikeACodeMustBeOne` 五例（其中一例是**行为**验证：
真的构造 `ModError` 看它变成什么，而不是读源码猜）。6 个变异，零存活。

**第一轮有 3 个存活，三条原因各不相同**（见 `SESSION_HANDOFF.md` §三十四）：

1. 断言只认识 `det.get(` 一种拼法 → 换成「这个字符串在后端出现 0 次」。
   一个没有读者的键，没有「第几种拼法」可言。
2. `^\s*` 的前导容错删掉后测试全绿，因为**出厂数据里没有一个带前导空格的值**
   → 补合成数据用例。这是「防御性代码没有对应用例」的典型。
3. 一个 anchor 因为代码重构而失配（`SKIP`）→ 从真实文件字节切出来才对上。
   **`SKIP` 不是通过**，这是第 4 次了。

### Proven / not proven

- **Proven**：`ModError` 会把这个值改写成 `E_UNKNOWN`（实测，不是推断）。
- **Proven**：全 registry 只有这一处这种形态（扫过，可复跑）。
- **Proven**：1233 用例全绿，24 例里有 5 例专测这条规则，6 变异零存活。
- **Not proven**：屏幕上没有任何变化——**这一轮没有一个可见像素**。
  所以 `ACCEPTANCE.md` 不新增条目。这是第四轮「修了但看不见」。
- **Not proven**：只扫了 `registry/**/*.json`。`src/i18n/*.json` 的值、Python 里的
  常量字符串、`src/types.ts` 里的字面量联合类型都没扫（开放项第 58 项）。
- **Not proven**：`on_external_manager` 仍无读者。接上它还是删掉它，是产品决定
  （开放项第 59 项）。

## 27. Round 107 — 通配符写对了位置，写错了含义

### 面板上看到了什么

**什么都没有。** `paths.protected` 只在安装路由（`_route`）里被问，而那条规则要防的
`bin/x64/version.dll` 本来就会被「不在写根内」拒掉。这一轮改的是**第二条防线**。

### 形状

`registry/games/cyberpunk.json` 从第一次提交起就声明：

```json
"protected": [..., "bin/x64/*.exe", "bin/x64/*.dll", ...]
```

`_is_protected` 只认识**末尾**的星号，并用 `startswith` 匹配：

```python
if pl.endswith("*"):
    if low.startswith(pl[:-1]):
        return True
elif low == pl or low.startswith(pl + "/"):
    return True
```

`bin/x64/*.dll` 的星号在中间，于是落入 `elif`，被当成**字面字符串**比较。

实测（修前）：

| target | 被保护？ | 说明 |
|---|---|---|
| `bin/x64/*.dll` | ✅ | 通配符字符串本身 |
| `bin/x64/version.dll` | ❌ | **它本来要保护的那个 dll** |
| `bin/x64/some.dll` | ❌ | 任何 dll |

**六年来这条守卫唯一保护过的东西，是它自己的写法。**

### 为什么「用 fnmatch 修一下」是陷阱

```
fnmatch("bin/x64/plugins/winhttp.dll", "bin/x64/*.dll")  ->  True
```

`fnmatch` 的 `*` **跨 `/`**。而 `bin/x64/plugins` **是声明的写根**——
`bin/x64/plugins/winhttp.dll` 是一个合法的 mod 安装目标。

所以「修好这条通配符」的最短路径会把它从一个从不生效的守卫，变成一个**误伤合法安装**
的守卫。这是这一轮最值得记的一点：**一个从不生效的防御，和一个生效过头了的防御，
在代码里长得几乎一样。**

### 正确语义

一个 `*` = 一个路径段。

| 模式 | 目标 | 结果 | 为什么 |
|---|---|---|---|
| `bin/x64/*.dll` | `bin/x64/version.dll` | ✅ | 一段 |
| `bin/x64/*.dll` | `bin/x64/plugins/winhttp.dll` | ❌ | 跨段 = 写根 |
| `bin/x64/*.dll` | `bin/x64/sub/a/b.dll` | ❌ | 跨段 |
| `bin/x64/win*.dll` | `bin/x64/winhttp.dll` | ✅ | 段内星号 |
| `bin/x64/win*.dll` | `bin/x64/version.dll` | ❌ | 固定片段不符 |
| `archive/pc/content`（无星） | `archive/pc/content/a` | ✅ | 老路径不变 |

**段数必须相等**，不能让结尾的星号吞掉剩余段——那正是 `fnmatch` 的行为。

### 改了什么

`deckymod/root_merge.py`：新增 `_protected_matches` 静态方法（按段匹配，大小写不敏感），
`_is_protected` 遇到带 `*` 的条目就交给它；无星号的条目**一行没动**。

### 测试与变异

新建 `tests/test_protected_globs.py` 15 例。其中两条是这一轮最关键的：

* 「星号不跨斜杠」——**就是不许用 fnmatch 的那条**，并且点名
  `bin/x64/plugins/winhttp.dll` 必须不被保护，理由是它是写根。
* 「拿真实的 cyberpunk 描述符验」——不是合成数据。

7 个变异，零存活。第一个变异就是「改成跨段的语义」（即 `fnmatch` 行为），被
「星号不跨斜杠」当场抓住。

### Proven / not proven

- **Proven**：修前那条通配符只匹配字面字符串（三行实测表）。
- **Proven**：`fnmatch` 会吞掉 `bin/x64/plugins/*.dll`，而那是个写根（实测）。
- **Proven**：1248 用例全绿，15 例专测这条语义，7 变异零存活。
- **Proven**：`dist/index.js` 逐字节不变（只改后端）。
- **Not proven**：屏幕上没有任何变化——**连续第五轮**。`ACCEPTANCE.md` 不新增条目。
- **Not proven**：`safety.never_touch`（同一个描述符里，也有两条通配符）**整块零读者**，
  所以它的通配符是对是错都不影响任何东西（开放项第 60 项）。
- **Not proven**：`mod_package.manifest_globs` 是另一套通配符（`deckymod/manifest.py`），
  语义是否该与这里一致没查（开放项第 61 项）。

## 28. Round 108 — 两份「不要碰」的清单，各自安静地活着

### 面板从没显示过的这个缺陷
这轮的缺陷用户看不到，因为它被另一层挡住了——但它是同一种病的最新一例。

`registry/games/cyberpunk.json` 用两个地方说「这些文件不要碰」：

```json
"paths":  { "protected": [...], "protected_note": "Original game payload ... both are refused." },
"safety": { "never_touch": [...] }
```

只有 `paths.protected` 被代码读。`_is_protected` 在 `refused.append((raw, "protected"))`
两处生效，面板显示的是那句 `Refused: ... protected`。`safety.never_touch` 零读者，
零命中，整个仓库里没有任何一行代码提到它。

于是它们分歧了：

```
修前  paths.protected (7)      safety.never_touch (5)
      archive/pc/content       archive/pc/content
      archive/pc/ep1           archive/pc/ep1
      engine                   engine
      bin/x64/Cyberpunk2077.exe  bin/x64/*.exe        <- 只在承诺里
      bin/x64/*.dll            bin/x64/*.dll
      r6/cache                 
      tools                    
      ^^^^^^^^^^^^^^^^^^^^^^^^ 三条只执行没写给人看
```

### 这个分歧今天为什么不可见
`bin/x64/red4ext.exe` 不会被 `bin/x64/*.exe` 拒（那条守卫根本没被读取），但它也装不进去
——因为写根列表是 `archive/pc/mod, mods, bin/x64/plugins, r6/scripts, red4ext`，
`bin/x64` 不在其中。**面板显示的是「这不路由到任何写根」，不是「这是受保护文件」。**
两种后果看起来一样，原因完全不同，而原因会变。

### 改了什么
只改描述符：`paths.protected` 加上 `bin/x64/*.exe`，`safety.never_touch` 加上被静默执行
的三条，两个 note 重写为记录这次漂移本身。修完两份都是 8 项、集合相等。

面板上仍然什么都不变——`bin/x64/plugins/winhttp.dll` 依然可装（那是写根），
`archive/pc/mod/x.archive` 依然可装。这是有意的：Round 107 定下的「一个 `*` 只吃一个段」
就是为了不让保护列表吞掉写根。

### 为什么这次修法是安全的
如果 `*` 能跨 `/`，`bin/x64/*.exe` 会匹配 `bin/x64/plugins/x.exe`，而 `bin/x64/plugins`
是声明写根，那会把合法安装拒掉。所以这条新守卫的**全部价值**取决于 Round 107 那个语义。
测试里专门有一条 `test_the_exe_glob_still_does_not_swallow_a_write_root` 钉住它。

### 一个测试如果红在语法错误上，它什么也没证明
变异验证第一条（删掉 `bin/x64/*.exe`）拿到 13 个 error——因为数组留了尾逗号，JSON 解析
失败。那不是断言在工作，是解析器在工作。补做两版有效 JSON 的变异后才算数：同时删两边
→ 一条红；只从 `protected` 删 → 两条红，失败消息正好打印
`only protected: [] / only never_touch: ['bin/x64/*.exe']`。

### Proven, and not proven
- **Proven**：两份清单现在命名同一集合；`red4ext.exe` / `d3d11.exe` 会被拒；
  写根不被吞；普通目标仍可装；`safety` 九个键各自属于四种之一这件事有测试守着。
- **Not proven**：这条新守卫**今天仍然走不到**——没有任何输入能让 `bin/x64/x.exe`
  通过路由，所以它是「如果进得来就会被拒」，不是「它进不来」。真正的保护仍是写根。
  面板上的像素：连续第六轮没有可见变化；§B.22 那两行启动项至今没人看过。
