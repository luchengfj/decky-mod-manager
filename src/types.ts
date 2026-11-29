/**
 * Shared wire types. These MUST mirror deckymod/envelope.py exactly.
 *
 * JSON-safe contract (§1): the Python backend never returns Path / bytes / set /
 * datetime / NaN. Every value here is a primitive, a plain object, or an array.
 * The frontend must never receive a Python object. `envelope()` is the single
 * gateway that normalizes + serializes with allow_nan=False.
 *
 * selection B (Stardew / SMAPI): the SAME 11 RPCs and the SAME envelope are
 * shared with the RimWorld engine. `packageId` is the shared wire identity key
 * (RimWorld: About.xml packageId; SMAPI: manifest.json UniqueID). Stardew is
 * `file_drop` — there is NO state file, so `w1_state_file` is null, `state`
 * carries SMAPI detection fields, and `enable_disable` is gated off.
 */

/** The single response envelope returned by EVERY backend callable. */
export interface Envelope<T = unknown> {
  ok: boolean;
  code: string | null;
  message: string;
  detail: string;
  data: T | null;
  rollback_available: boolean;
  log_path: string;
  ts: string;
}

export interface GameInfo {
  appid: number;
  name: string;
  platform: string;
  status: string;
}

export interface StatusPaths {
  /** null for SMAPI file_drop (no ModsConfig.xml / W1 state file). */
  w1_state_file: string | null;
  w2_mod_root: string;
  quarantine_root: string;
  staging: string;
  /** Round 25: sibling of Mods/ where DISABLED mods are parked. */
  disabled_root?: string;
  /**
   * Round 93: declared roots, for root_merge engines only. The other two omit
   * the key entirely rather than sending an empty list, because "this engine
   * has no write roots" and "it has none configured" are different facts.
   */
  write_roots?: string[];
  flatpak: boolean;
  fs_posix: boolean;
}

/** A single READ-ONLY detected mod dir (Step 2: parsed from its manifest). */
export interface ModListEntry {
  dir: string;
  uniqueId?: string;
  /**
   * Round 92: `root_merge` names a mod by `packageId`, never by `uniqueId` --
   * it has no manifest to read a UniqueID out of. The type only knew the
   * file_drop spelling, so every root_merge row was an untyped shape the
   * compiler could not check anything against.
   */
  packageId?: string;
  name?: string;
  version?: string;
  author?: string | null;
  /**
   * Round 92: `root_merge` computes this on every row -- "are the files this
   * install placed still on disk?". The backend has answered it since Round 87
   * and nothing could read the answer, because the field was not declared here.
   * A mod whose files were deleted outside the plugin (Steam's "verify
   * integrity", a manual cleanup) therefore rendered as installed and healthy.
   * Absent means "the engine does not track this", which is different from
   * `false`; the panel must not show a warning for absent.
   */
  present?: boolean;
  /** Round 92: rows the engine placed for this install (`root_merge` only). */
  files?: number;
  installed_at?: number;
  txn?: string;
  enabled?: boolean;
  /** Round 92: the parsed manifest extras, attached before the row ships. */
  badges?: ModMeta["badges"];
  dependency_minimums?: Record<string, string>;
  dependencies?: string[];
  missing_dependencies?: string[];
  /**
   * Round 66: required dependencies the user OWNS but has disabled. They are
   * not missing -- they are present and switched off, so the remedy is to
   * enable them. Kept out of `missing_dependencies` so the automatic
   * dependency download never replaces a mod the user parked on purpose.
   */
  parked_dependencies?: string[];
  /** Round 67: dependencies that are installed but too old for this mod. */
  outdated_dependencies?: OutdatedDependency[];
  /**
   * Round 71: the reverse direction -- the active mods that would stop
   * loading if THIS one were removed or disabled. SMAPI skips a mod whose
   * required dependency is gone, so removing a library breaks its users
   * silently unless the confirmation says who they are.
   */
  dependents?: DependentMod[];
  parse_error?: string;
  /**
   * Round 40: what the loader said about THIS mod on its last launch.
   * "unknown" means installed but not mentioned in the log -- which is NOT the
   * same as "working", so the UI must never render it as a success.
   */
  load_status?: "loaded" | "content_pack" | "skipped" | "patched" | "unknown";
  load_version?: string;
  load_author?: string;
  load_note?: string;
  load_reason?: string;
  load_missing_ids?: string[];
  /**
   * Round 49: the mod's own UpdateKeys, parsed. An empty or absent list means
   * the manifest declared nothing -- never a guess, because a wrong id opens
   * someone else's mod page.
   */
  update_keys?: ModUpdateKey[];
}

/** One `site:id@channel` declaration from a mod manifest. */
export interface ModUpdateKey {
  site: string;
  id: string;
  channel?: string;
}

/**
 * Round 40 summary. `available:false` is a normal state (the game has never
 * been launched since this plugin was installed), so the UI shows a quiet line
 * rather than an error.
 */
/** Round 44: structural facts about the game's mod folder (read-only survey). */
export interface QuarantineEntry {
  txn: string;
  /** "restorable" | "orphan" | "unknown" | "held" -- unknown is not an
   *  accusation, and held is not either: it is a folder the engine keeps on
   *  purpose under a fixed name (root_merge's backup tree), so it is never
   *  offered for reclaim. Round 90 added the fourth state; before it, that
   *  folder was reported as an orphan and the Reclaim button deleted the only
   *  copy of the files the plugin had displaced. */
  state: string;
  children?: number;
  files?: number;
  bytes?: number;
  restorable?: boolean;
  /** Round 54: the first few child names, so the user can recognise a folder
   *  before deleting it. "114308 bytes" is not a decision anybody can make;
   *  "esca.destroyablebushes" is. Bounded by the backend, never complete. */
  names?: string[];
}

/** Round 50: whether the game is running, read from /proc.
 *  `unknown` means the check could not be performed -- it is never a
 *  claim that the game is stopped, and the panel says so. */
export interface RunningReport {
  state?: "running" | "stopped" | "unknown";
  pid?: string;
  match?: string;
  scanned?: number;
  detail?: string;
}

export interface QuarantineReport {
  checked?: boolean;
  exists?: boolean;
  reason?: string;
  detail?: string;
  journal?: string;
  entries?: QuarantineEntry[];
  dirs?: number;
  total_bytes?: number;
  restorable?: number;
  orphans?: number;
  empty?: number;
  truncated?: boolean;
}

export interface ModConflict {
  /** Relative path inside the mod folder, as it appears on disk. */
  path: string;
  /** Mod directory names that both ship this path, sorted. */
  mods: string[];
}

export interface ModConflictReport {
  checked?: boolean;
  reason?: string;
  detail?: string;
  conflicts?: ModConflict[];
  total?: number;
  /** True when a cap was hit: the list is a prefix, not the whole truth. */
  truncated?: boolean;
  mods_scanned?: number;
  skipped_symlinked?: number;
}

export interface ModLayoutState {
  checked?: boolean;
  exists?: boolean;
  is_symlink?: boolean;
  device?: number | null;
  game_device?: number | null;
  entries?: number;
  symlinked?: string[];
  symlinked_count?: number;
  reasons?: string[];
  explain?: string;
}

export interface LoaderLogData {
  available: boolean;
  reason?: string;
  /**
   * The failure branches set this; the success branch does not. Declared so a
   * bad log can say why in the panel's own words instead of a bare "unusable".
   */
  detail?: string;
  loaded?: number;
  content_packs?: number;
  skipped?: number;
  patched?: number;
  /**
   * Round 93: mods the log never mentioned. `loaderlog.summarize()` has
   * computed this since Round 40 and `LoaderLogData` never declared it, so the
   * one number that means "installed but the game did not load it" was
   * unreachable from the panel.
   */
  unknown?: number;
  truncated?: boolean;
}

export interface StateInfo {
  // RimWorld (xml_list)
  activeMods?: string[];
  fp?: string;
  error?: string;
  detail?: string;
  // file_drop (Stardew / SMAPI and any descriptor-driven game)
  strategy?: string;
  /** Legacy (pre-Step2) entries were [{dir}]; now richer ModListEntry. */
  mods?: ModListEntry[];
  /**
   * Round 25: mods parked in the sibling .decky-disabled/ directory. They are
   * NOT loaded by the game but the plugin still owns them, so the UI must list
   * them with an Enable action instead of letting them vanish.
   */
  disabled_mods?: ModListEntry[];
  external_manager?: boolean;
  loader_detected?: boolean;
  launch_options?: string;
  read_only?: boolean;
  layout?: ModLayoutState;
  /**
   * Round 47: relative paths shipped by more than one mod. Reported, never
   * resolved -- load order needs per-game knowledge this plugin does not have,
   * and pretending otherwise would be worse than saying nothing.
   */
  conflicts?: ModConflictReport;
  /**
   * Round 48: what sits in the quarantine, and which of it can still come
   * back. A folder whose uninstall record has left the journal holds data no
   * code path can restore -- the user believes it is recoverable.
   */
  quarantine?: QuarantineReport;
  running?: RunningReport;
  /** Step 2: [uid, [dirs]] pairs for duplicate UniqueIDs. */
  duplicate_ids?: [string, string[]][];
  /** Step 2: dependency ids referenced but not present in the mod set. */
  missing_dependencies?: string[];
  /** Round 66: dependency ids that are installed but parked (disabled). */
  parked_dependencies?: string[];
  /**
   * Round 67: dependencies that are installed but OLDER than the mod
   * needing them. SMAPI skips the dependent mod in this state, so staying
   * silent meant the panel called a refused mod healthy. A third list
   * because the remedy is a third verb: update it -- not download it (it
   * is here) and not enable it (it is running).
   */
  outdated_dependencies?: OutdatedDependency[];
}

/** Round 67: one "installed but too old" dependency fact. */
export interface OutdatedDependency {
  from: string;
  id: string;
  required: string;
  installed: string;
}

/**
 * Round 71: one mod that requires another one. `id` is the UniqueID when the
 * manifest has one, otherwise the folder name -- the caller only ever shows
 * `name` when it is known, so an unreadable mod still gets a stable handle.
 */
export interface DependentMod {
  id: string;
  name: string;
  dir: string;
}

export interface ManagedMod {
  packageId: string;
  name: string;
  version: string;
  enabled: boolean;
  dir: string;
  txn: string;
  installed_at?: number;
}

/**
 * P0 (round 2): read-only browse-by-category game catalog entry.
 * Display-only descriptor metadata. `enabled` marks the single active game;
 * planned / unsupported rows are grey "catalog-only, not installable".
 * Showing more games here never lifts the single-active-game write gate.
 */
/** Round 79: a loader the panel can open a download page for (loader catalog). */
export interface LoaderOffer {
  id: string;
  name: string;
  browse_url: string;
  version: string;
  hint: string;
  hint_note: string;
  /** stat-fit against the game's Unity flavour (GameAssembly/Assembly-CSharp) */
  hint_fits: boolean;
  installed: boolean;
  /**
   * Round 104: the exact Steam launch-option line this loader needs, or "".
   *
   * Four descriptors declare one, and three user-facing sentences ("the panel
   * shows the text and you paste it into Steam yourself") promised it while
   * nothing read the field. The plugin never writes a launch option --
   * `launch_option_edit` is false in every descriptor -- it only shows this.
   */
  launch_options_template?: string;
  /** Round 104: true when that line only makes sense under Proton. */
  needs_proton?: boolean;
}

/** Round 77: what the panel needs to configure a game it ships no descriptor for. */
export interface GameSetupData {
  appid: number;
  name: string;
  install_path: string;
  candidates: Array<{ path: string; exists: boolean }>;
  refused: boolean;
  configured: boolean;
  write_roots: string[];
  /** Round 79: loaders with an official page, fit-ranked for this game. */
  loaders?: LoaderOffer[];
}

/** Round 79: result of installing a loader ZIP (uninstallable like any mod). */
export interface LoaderInstallData {
  installed: string;
  packageId: string;
  files: number;
  replaced: number;
  txn: string;
}

/** Round 76: result of switching which supported game the panel manages. */
export interface SwitchGameData {
  active_game: string;
  changed: boolean;
  previous?: string | null;
}

export interface CatalogEntry {
  id: string;
  name: string;
  appid: number | null;
  platform: string;
  status: string;
  enabled: boolean;
  active: boolean;
  operable: boolean;
  engine: string;
  display_label: string;
  loaders: string[];
  /** Nexus site prefix for this game (e.g. "stardewvalley"), from the
   *  descriptor's download source. null when the game declares none. */
  nexus_domain?: string | null;
  capabilities: Record<string, boolean>;
}

export interface StatusData {
  game: GameInfo;
  paths: StatusPaths;
  state: StateInfo;
  installed: ManagedMod[];
  pending_recovery: string[];
  recovery_needed: boolean;
  capabilities: Record<string, boolean>;
  known_limitations: string[];
  /** Stable i18n keys (LIMIT_*) for the localized known-limitations lines. */
  known_limitation_keys?: string[];
  /** Round 40: what the game actually loaded on its last launch. */
  loader_log?: LoaderLogData;
  log_path: string;
  /** Optional: older backends omit it; UI degrades gracefully (no catalog button). */
  catalog?: CatalogEntry[];
}

export interface InboxItem {
  name: string;
  path: string;
  size: number | null;
  /**
   * Round 42: which declared root this file came from.
   *
   * Optional because a plugin-internal caller may build an item by hand; the
   * backend always sets it, and the UI must treat "absent" as "unknown origin"
   * rather than guessing the inbox.
   */
  root?: string;
}

/** Round 42: one directory the import list reads (inbox first). */
export interface ImportRoot {
  label: string;
  path: string;
  exists: boolean;
}

export interface InboxData {
  inbox: string;
  items: InboxItem[];
  /** Round 42: the declared roots, so the panel can say where it looked. */
  roots?: ImportRoot[];
  log_path: string;
}

export interface ModMeta {
  packageId: string;            // shared wire key (also SMAPI UniqueID)
  name: string;
  version: string;
  version_is_fallback: boolean;
  supportedVersions: string[];
  badges: {
    // RimWorld About.xml
    loadAfter?: string[];
    dependencies?: string[];
    // SMAPI manifest.json
    author?: string | null;
    minimumApiVersion?: string | null;
    entryDll?: string | null;
  };
  install_relpath: string;
  strip_single_root: string | null;
  compressed_size: number;
  uncompressed_size: number;
  entry_count: number;
  // SMAPI-only extras (JSON-safe)
  uniqueId?: string;
  dir_name?: string;
  members?: Record<string, { orig: string; size: number }>;
}

/** Round 28 (criterion 3): parsed FOMOD moduleconfig.xml descriptor. */
export interface FomodFile {
  source: string;
  destination: string;
  kind?: string;
}
export interface FomodOption {
  name: string;
  description: string;
  selected: boolean;
  files: FomodFile[];
}
export interface FomodGroup {
  name: string;
  mode: "single" | "multi";
  options: FomodOption[];
}
export interface FomodStep {
  name: string;
  groups: FomodGroup[];
}
export interface FomodDescriptor {
  present: boolean;
  usable?: boolean;
  reason?: string;
  steps?: FomodStep[];
  warnings?: string[];
}

export interface InspectData {
  mod: ModMeta;
  conflict: {
    duplicate: boolean;
    file_collision: boolean;
    managed: ManagedMod | null;
    same_unique_id_dirs?: string[];
  };
  targets: { w1_state_file: string | null; w2_install_dir: string };
  confirm_text: string;
  log_path: string;
  /** Present when the archive carries fomod/moduleconfig.xml. */
  fomod?: FomodDescriptor;
  /** Round 94: answered by the root_merge engine, which installs file by file
   *  and therefore reports the file set it is about to write. `file_drop`
   *  omits all three -- it installs a whole directory and describes it through
   *  `mod` instead. Declared because they are on the wire; the panel does not
   *  read them yet. */
  files?: InspectFile[];
  /** The targets that already exist and would be backed up first. */
  replaces?: string[];
  /** Members the plan skipped, as [member, reason] pairs. */
  ignored?: Array<[string, string]>;
}

/** One file root_merge would place, as inspect reports it. */
export interface InspectFile {
  /** Path inside the archive. */
  member: string;
  /** Where it lands, relative to the game root. */
  target: string;
  bytes: number;
}

/**
 * Round 84: one mod root inside an archive that holds several.
 *
 * `root` is the path prefix inside the archive; the empty string means the
 * archive root itself (a ZIP whose mods sit at the top level). It is passed
 * back verbatim to install() as `memberRoot`.
 */
export interface ArchiveModRoot {
  root: string;
  /** From the mod's own manifest; empty when that root has no readable one. */
  name: string;
  version: string;
  /** Manifest path relative to `root`; empty when none was found. */
  manifest: string;
  files: number;
}

/** Round 84: response of the read-only `archive_mods` RPC. */
export interface ArchiveModsData {
  path: string;
  /** "zip" or "7z". */
  format: string;
  count: number;
  roots: ArchiveModRoot[];
}

export interface ConfirmPlan {
  op: string;
  packageId?: string;
  name?: string;
  version?: string;
  from?: string;
  to?: string;
  w1?: string;
  w2?: string;
  quarantine?: string;
  was_enabled?: boolean;
  free_w1?: number | null;
  free_w2?: number | null;
  fs_posix?: boolean;
  core_first?: string;
  /** Round 102: fourteen keys the engines put on this object that the type never
   *  named. Every one of them was already being sent -- `plan` is built inside
   *  the engines and shipped whole, so nothing forced the two sides to agree.
   *  The panel reads none of them yet; they are declared because "the backend
   *  sends it" and "a reader can see it" are different facts, and only the
   *  first one was true. */
  dir?: string;
  uniqueId?: string;
  strategy?: string;
  parked?: boolean;
  previously_managed?: boolean;
  note?: string;
  fomod_warnings?: string[];
  fomod_selected?: boolean;
  /** `reclaim` plans carry the same three totals the reply does. */
  txns?: string[];
  bytes?: number;
  files?: number;
  refused?: Record<string, string>;
  /** `handover` plans name the transaction and the entries that would move. */
  txn?: string;
  moved?: string[];
}

/** Phase-1 (dry-run) payload for any two-phase operation. */
export interface ConfirmData {
  phase: "confirm";
  plan: ConfirmPlan;
  confirm_text: string;
  /** Stable i18n key (CONFIRM_*); when present the modal localizes via t(). */
  confirm_key?: string;
  /** JSON-safe placeholder values for confirm_key's {vars}. */
  confirm_vars?: Record<string, string>;
  /** Absolute W1/W2 (or quarantine) paths. Values may be null (file_drop W1). */
  targets: Record<string, string | null>;
  log_path: string;
  /** Round 94: the file-by-file engines answer the confirm question with the
   *  plan's size, not just its name. `file_drop` installs a whole directory and
   *  omits all four; `root_merge` sends them, so they belong on the wire. */
  files?: number;
  total_bytes?: number;
  /** Targets that already exist and would be backed up first. */
  replaces?: string[];
  /** Members the plan skipped, as [member, reason] pairs. */
  ignored?: Array<[string, string]>;
  /** Round 94: `set_enabled`/`uninstall` warn about the mods that depend on the
   *  one being turned off. `confirm_text` already names them in prose; this is
   *  the structured form, kept for a UI that could link to them. */
  dependents?: DependentMod[];
}

export interface OpResultData {
  packageId?: string;
  dir?: string;
  enabled?: boolean;
  noop?: boolean;
  txn?: string;
  quarantine?: string;
  restored?: string;
  recovered?: boolean;
  rollback_hint?: string;
  log_path?: string;
  /** Round 54: reclaim_quarantine's commit report. */
  phase?: string;
  removed?: string[];
  accepted?: string[];
  failed?: Record<string, string>;
  refused?: Record<string, string>;
  bytes?: number;
  /** Round 55: handover's report -- moved names, or why it refused.
   * quarantine/txn already exist above; only the new fields belong here. */
  count?: number;
  moved?: string[];
  blocking?: string[];
  explain?: string;
  movable?: Array<{ kind: string; name: string; path: string }>;
  /** Round 94: `install_loader` reports how much it wrote, and the panel's
   *  loader toast already reads `files` -- it was simply undeclared. The other
   *  two describe what the plan replaced. */
  files?: number;
  installed?: string;
  replaced?: number;
  /** Round 94: `install` answers with the same identity `inspect` used --
   *  `uniqueId` beside `packageId`, and `dir_name` for the folder it created.
   *  `parked` says the install landed disabled because a dependency was. */
  uniqueId?: string;
  dir_name?: string;
  parked?: boolean;
  /** FOMOD selections the installer could not apply, in the user's words. */
  fomod_warnings?: string[];
  /** Round 94: `rollback` names the copy it restored from, whether the new
   *  install's files had to be removed first, and -- when the restored folder's
   *  manifest disagrees with the one recorded -- both ids so the panel can say
   *  which it found instead of which it expected. */
  restored_from?: string;
  removed_new?: boolean;
  restored_uid?: string;
  expected_uid?: string;
  note?: string;
}

export interface HistoryItem {
  event: string;
  txn: string;
  op?: string;
  packageId?: string;
  quarantine?: string;
  from_path?: string;
  enabled?: boolean;
  detail?: Record<string, unknown>;
  plan?: ConfirmPlan;
}

export interface HistoryData {
  items: HistoryItem[];
  log_path: string;
}

export interface RecoveryData {
  pending: string[];
  /** Round 72: transactions whose rollback already ran and did not finish.
   *  Separate from `pending`: these do not block new writes, but their
   *  quarantine folder holds the only remaining copy of the old version. */
  stuck?: string[];
  log_path: string;
}

export interface ErrorCodeRow {
  code: string;
  category: string;
  message: string;
  rollback_available: boolean;
}

export interface ErrorCodesData {
  codes: ErrorCodeRow[];
  count: number;
}

/**
 * Round 19: download sources. The legacy credential surface was retired, so the
 * Key* payloads are gone; these describe the GitHub search / release views and
 * the shared tri-state download payload instead.
 *
 * Every field here mirrors exactly what deckymod/github_source.py returns —
 * nothing is invented, and nothing optional is assumed present.
 */

/** One `gh_search` result row (description already truncated server-side). */
export interface GhSearchItem {
  owner: string;
  repo: string;
  full_name: string;
  stars: number;
  description: string | null;
  updated_at: string | null;
  archived: boolean;
}

export interface GhSearchData {
  total_count: number;
  page: number;
  items: GhSearchItem[];
}

/**
 * One release asset. `usable` is decided by the BACKEND (`.zip` name plus one
 * of the accepted binary content types) — the UI must not re-derive it, only
 * present it: tapping an unusable asset is disabled, not hidden.
 */
export interface GhAsset {
  id: number;
  name: string;
  size: number;
  content_type: string | null;
  download_count: number;
  usable: boolean;
}

export interface GhRelease {
  id: number;
  tag_name: string;
  name: string | null;
  prerelease: boolean;
  draft: boolean;
  published_at: string | null;
  assets: GhAsset[];
}

export interface GhReleasesData {
  owner: string;
  repo: string;
  releases: GhRelease[];
}

/** What actually landed in the inbox after a download. */
export interface GhDownloaded {
  name: string;
  size: number;
  sha256: string;
  /**
   * Which integrity checks actually RAN ("size" and/or "sha256"). Empty means
   * the source declared nothing to compare against — the UI must not call that
   * "verified", because measuring a file is not the same as checking it.
   */
  verified?: string[];
}

/**
 * Round 96: what `gh_download` and `download_url` actually answer with.
 *
 * Both used to be declared `ConfirmData | OpResultData`, which is neither of the
 * two shapes they send. `download_and_import` returns `phase="inspect"` for the
 * read-only half-chain and `phase="confirm"` for the confirm step — so it LOOKS
 * like a `ConfirmData` until you notice it carries `downloaded`/`mod`/`inspect`
 * and no `targets`/`plan.confirm_key`. The third phase forwards
 * `engine.install()`'s envelope unchanged, which IS an `OpResultData`.
 *
 * Every field is optional because the three phases are genuinely different
 * documents, exactly like `ConfirmData | OpResultData`. Nothing in the panel
 * reads any of this today (the two wrappers have zero call sites), which is why
 * the wrong declaration survived: `as Promise<Envelope<...>>` silences the
 * compiler at the one place that could have noticed.
 */
export interface DownloadFlowData {
  /** "inspect" (read-only), "confirm" (still nothing written), or the engine's
   *  own commit phase when both flags were set. */
  phase?: string;
  /** False in the inspect phase, true once the caller allowed a write. */
  install_allowed?: boolean;
  /** Which download route produced this: "url" or "github". */
  source?: string;
  downloaded?: GhDownloaded;
  /** The manifest this download turned out to contain. */
  mod?: ModMeta;
  /** The full `inspect` payload the dry run produced. */
  inspect?: InspectData | null;
  confirm_text?: string;
  plan?: Record<string, unknown>;
  note?: string;
}

/** One dependency row, as `deckymod/deps.py` writes it. */
export interface DepRow {
  uniqueId?: string;
  name?: string | null;
  nexusID?: number | null;
  repo?: string | null;
  resolvable?: boolean;
  candidates?: Array<Record<string, unknown>>;
  /** Why this row could not be fetched: "no_repo_in_index", "no_zip_asset",
   *  "unresolvable", "install_refused", "install_raised",
   *  "candidate_failed", "no_candidate_matched". */
  reason?: string;
  installed?: boolean;
  detail?: string;
  /** The release asset that finally worked, when one did. */
  asset?: string | null;
  round?: number;
}

/**
 * Round 96: what `fetch_dependencies` answers with.
 *
 * Three phases again, and none of them is `ConfirmData`:
 *   * "inspect" — the plan only, plus `install_allowed: false`;
 *   * "confirm" — the plan plus `confirm_text` and two `warnings` sentences;
 *   * "installed" — per-dependency results, `attempted`, `rounds`, and the ids
 *     still missing afterwards.
 * It was declared `ConfirmData | OpResultData`, so `installed` here is a COUNT
 * while `OpResultData.installed` is a package id string. Two different facts
 * under one name is precisely the drift the RPC-shape tests exist to catch;
 * giving the flow its own type is what makes both facts truthful.
 */
export interface DepResultData {
  phase?: string;
  /** The plan rows (inspect/confirm) or the result rows (installed). */
  deps?: DepRow[];
  fetchable?: number;
  total?: number;
  install_allowed?: boolean;
  confirm_text?: string;
  warnings?: string[];
  attempted?: number;
  /** How many were installed — a NUMBER, unlike `OpResultData.installed`. */
  installed?: number;
  rounds?: number;
  max_rounds?: number;
  still_missing?: string[];
  note?: string;
}


/**
 * Goal item 2: one Steam library root. `removable` is derived from whether the
 * path lives outside the user's home, so it is accurate for an SD card without
 * hard-coding /run/media.
 */
export interface SteamLibrary {
  path: string;
  source: string;
  removable: boolean;
}

/**
 * One installed Steam game. An `appmanifest_<appid>.acf` is the only proof of
 * installation, so a folder under steamapps/common with no manifest is absent.
 * `state` is "installed" (StateFlags 4), "incomplete", or "unknown" when the
 * manifest could not be parsed — the UI must not pretend the latter two are
 * playable. `compatdata` is null for native Linux titles, which is normal.
 */
/** Read-only identification of a game's Mod directory (standard 4).
 *  `adapted=false` means no template: the UI must say "not adapted" and must
 *  NOT guess a path. `writable=false` (identification-only templates) must
 *  never be shown as an operable/modifiable game.
 */
export interface GameTemplateDir {
  path: string;
  exists: boolean;
  /** Round 37: folder names already inside this directory (read-only scan). */
  mods?: string[];
  /** How many folders were found in this directory. */
  count?: number;
  /** True when the scan hit its cap and stopped early -- the UI must say so
   *  rather than present a partial list as complete. */
  truncated?: boolean;
}
export interface GameTemplate {
  adapted: boolean;
  appid: number | null;
  name?: string;
  mod_dirs: GameTemplateDir[];
  loader: string | null;
  writable: boolean;
  note: string;
  /** Round 36: phrase that finds this game's mods in the GitHub search box.
   *  `null` for a game with no template -- the UI must not invent one. */
  search_hint?: string | null;
  /** Round 37: total folders found across all of this game's mod dirs. */
  total_mods?: number;
}

export interface SteamGame {
  appid: number;
  name: string;
  installdir: string;
  library: string;
  install_path: string;
  compatdata: string | null;
  state: "installed" | "incomplete" | "unknown";
  state_flags: number | null;
  size_on_disk: number | null;
  manifest: string;
  removable: boolean;
  template?: GameTemplate;
}

export interface SteamLibData {
  libraries: SteamLibrary[];
  games: SteamGame[];
  library_count: number;
  game_count: number;
  removable_count: number;
  with_prefix_count: number;
}

/**
 * Non-committing payload shared by gh_download / download_url phases 1 and 2.
 * `phase` tells the UI which step it is looking at; `install_allowed` is the
 * backend's answer, not a UI opinion.
 */
export interface GhFetchData {
  phase: "inspect" | "confirm";
  install_allowed: boolean;
  source: "github" | "url";
  downloaded: GhDownloaded;
  mod: ModMeta;
  confirm_text?: string;
  plan?: ConfirmPlan;
}

export interface ProgressPayload {
  stage: string;
  op: string;
  packageId: string;
  pct: number;
}

/** Round 41: result of asking the Steam client to display a mod page. */
export interface OpenModPageData {
  url: string;
  opened: boolean;
}

/**
 * Round 43: a keyword search handed to the real search page.
 *
 * `opened` reports whether the client accepted the address, not whether pages
 * loaded — the plugin cannot see that, and claiming otherwise would be a lie.
 */
export interface SearchPageData { url: string; query: string; opened: boolean }

/** Round 73: no-key browse page (trending / newest / updated). */
export interface BrowsePageData { url: string; sort: string; opened: boolean }
/** Union for a two-phase op result: either the confirm payload or the commit. */
export type OpEnvelope = Envelope<ConfirmData | OpResultData>;

export function isConfirmData(d: ConfirmData | OpResultData | null): d is ConfirmData {
  return !!d && (d as ConfirmData).phase === "confirm";
}
