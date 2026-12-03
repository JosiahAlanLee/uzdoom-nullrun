# Null Run Score Plugins

Score plugins let new Pure Data / Heavy (`hvcc`) generative soundtracks be added to UZDoom Null Run — or override existing built-in scores — without rebuilding the engine.

Each score plugin is a self-contained shared library (`.so` on Linux, `.dll` on Windows) paired with a JSON manifest (`<name>.score.json`) dropped into `<game dir>/scores/`.

---

## 1. C Plugin ABI (`src/nr_score_plugin.h`)

The plugin boundary is **strictly C99/C11**, versioned, and exposes a single symbol:

```c
#define NR_SCORE_PLUGIN_ABI_VERSION 1u
#define NR_SCORE_PLUGIN_ENTRYPOINT  "nr_score_plugin_v1"

NR_SCORE_PLUGIN_EXPORT const NRScorePluginV1* nr_score_plugin_v1(void);
```

### `NRScorePluginV1` Struct

```c
typedef struct NRScoreInstance NRScoreInstance;

typedef void (*NRScorePrintHook)(void* user_data, const char* print_name, const char* message);
typedef void (*NRScoreSendHook)(void* user_data, const char* send_name, uint32_t send_hash,
                                float value, int has_float);

typedef struct NRScorePluginV1 {
    uint32_t abi_version;        /* Must equal NR_SCORE_PLUGIN_ABI_VERSION (1) */
    uint32_t struct_size;        /* Must equal (uint32_t)sizeof(NRScorePluginV1) */
    const char* name;            /* Canonical score name, e.g. "croydon_vault" */
    double default_bpm;          /* Default tempo in BPM, e.g. 138.0 */

    NRScoreInstance* (*create)(double sample_rate, int pool_kb, int in_queue_kb, int out_queue_kb);
    void (*destroy)(NRScoreInstance* inst);

    int (*process_interleaved)(NRScoreInstance* inst, float* in_interleaved,
                               float* out_interleaved, int frames);

    int (*send_float)(NRScoreInstance* inst, const char* receiver_name, float value);
    int (*send_bang)(NRScoreInstance* inst, const char* receiver_name);

    void (*set_print_hook)(NRScoreInstance* inst, NRScorePrintHook hook, void* user_data);
    void (*set_send_hook)(NRScoreInstance* inst, NRScoreSendHook hook, void* user_data);
} NRScorePluginV1;
```

### Isolation Invariants

1. **Private Heavy runtime per plugin:** Every plugin compiles and links its own copy of the Heavy runtime (`Hv*.c`, `HeavyContext.cpp`, `HvHeavy.cpp`, `Heavy_<patch>.cpp`).
2. **Never cross-call Heavy functions:** The engine never passes an `NRScoreInstance*` to its own statically linked `hv_*` functions. No C++ classes, vtables, `std::` objects, or `HvMessage*` pointers cross the ABI boundary.
3. **Single exported symbol on Linux:** Plugins are compiled with `-fPIC -fvisibility=hidden -fvisibility-inlines-hidden` and linked with `-shared -Wl,-Bsymbolic -Wl,--version-script=exports.map` where `exports.map` exports only `nr_score_plugin_v1` and localizes `*`. The engine loads plugins with `dlopen(path, RTLD_NOW | RTLD_LOCAL)`.
4. **64-frame scheduling quantum:** The engine calls `create(48000, 64, 16, 0)` and invokes `process_interleaved(inst, NULL, out, n)` in chunks of at most 64 stereo frames, matching Pure Data's native block size.

### Standard Receivers

`src/nr_heavy_dsp.cpp` drives every score (built-in and plugin alike) via five named float receivers, sent on the first process call and whenever a value changes:

| Receiver | Heavy Hash | Range | Meaning |
| --- | --- | --- | --- |
| `nr_section` | `0x98F7B925` | `0..299` | Score section or direct bar offset |
| `nr_intensity` | `0x53D4722D` | `0..1` | Combat / encounter intensity |
| `nr_menace` | `0xF0309589` | `0..1` | Threat / dread level |
| `nr_room` | `0xF1CF7D4C` | `0..5` | Room / acoustic zone index |
| `nr_seed` | `0xBB04757C` | `0..99999999` | Deterministic run seed |

Inside the plugin, `send_float` and `send_bang` hash `receiver_name` using the plugin's own `hv_stringToHash()`.

---

## 2. Manifest Format (`<name>.score.json`)

Each plugin is accompanied by `<name>.score.json` in the same directory:

```json
{
  "schema_version": 1,
  "name": "croydon_vault",
  "plugin": "croydon_vault.so",
  "gain": 0.46,
  "bpm": 138.0,
  "source": "/path/to/croydon_vault",
  "lufs_measured": -14.7,
  "lufs_target": -21.5,
  "lufs_method": "ffmpeg-ebur128",
  "hvcc_version": "0.17.3"
}
```

### Validation Rules

- **Required:** `name` (non-empty ASCII without whitespace or path separators), `gain` (finite number in `(0, 100]`), `bpm` (finite number in `(0, 1000]`).
- **Optional:** `schema_version` (must be `1` if present), `plugin` (relative filename inside the scores directory; no `..` or absolute paths; defaults to `<stem>.so` / `<stem>.dll`), `source` (string), `lufs_measured` (finite number or `null`). Unknown extra metadata keys are skipped cleanly if valid JSON.
- **Bad manifests / bad plugins:** Malformed JSON, missing required fields, missing library file, `dlopen` failure, missing `nr_score_plugin_v1`, wrong `abi_version` or `struct_size`, or NULL required function pointers emit a `NR_SCORE_PLUGIN_WARN:` console/log line and are skipped without crashing or aborting startup. A broken manifest also claims its default `<stem>.so` so it cannot silently load uncalibrated at `gain=1.0`.

---

## 3. Engine Discovery, Registry & CVars

At startup (`NRHeavy::Init()`, called in `src/d_main.cpp` right after `exec->ExecCommands()` and `S_InitData()` so CLI `+set` cvars are already applied), the engine scans these directories in order (deduplicated by canonical path):

1. `<progdir>/scores/` (the directory containing the `uzdoom` binary)
2. `<cwd>/scores/` (the working directory, e.g. `<play dir>/scores/` when launched via `./fork-runtime/uzdoom` from `<play dir>`)
3. Any paths listed in `nr_score_dir` (`:`-separated on Linux/macOS, `;`-separated on Windows)

### Registration & Replacement

- All 29 built-in scores are registered first at indices `0..28`.
- When a plugin has the **same name** (case-insensitive ASCII) as an existing built-in (or earlier plugin), it **replaces that slot in-place**, preserving existing numeric indices.
- When a plugin has a **new name**, it is **appended** after the built-ins (`index >= 29`).
- When `scores/` is missing or empty and `nr_score_name` is empty, all existing behaviour is unchanged.

### CVars & Console Commands

| Name | Type | Default | Behaviour |
| --- | --- | --- | --- |
| `nr_score_name` | `String` | `""` | Select score by name (case-insensitive). **Wins over `nr_score`** when non-empty. If unknown, warns once and falls back to `nr_score`. |
| `nr_score` | `Int` | `0` | Select score by registry index (`0 .. NRScoreCount()-1`). |
| `nr_score_dir` | `String` | `""` | Optional extra plugin directory (or `:` / `;`-separated list). |
| `nr_score_list` | `CCMD` | — | Print all `NR_SCORE_REGISTRY` lines to the console on demand. |

### Startup Registry Log

At startup, the engine prints one `NR_SCORE_REGISTRY` line per registered score:

```text
NR_SCORE_REGISTRY index=0 name=bhairav kind=builtin gain=1.0000 bpm=120.00
...
NR_SCORE_REGISTRY index=25 name=croydon_vault kind=plugin replaces=builtin gain=0.4600 bpm=138.00 lufs=-14.70 path=/path/to/scores/croydon_vault.so
NR_SCORE_REGISTRY index=29 name=deep_cistern kind=plugin gain=0.6120 bpm=124.00 lufs=-17.24 path=/path/to/scores/deep_cistern.so
```

---

## 4. Importing a Score (`tools/nr_score_import.py`)

Input is either a Leviathan `--export-heavy` output directory or any directory containing `nr_score.pd` plus its Pd abstractions.

### One-Command Import & Install

```bash
python3 tools/nr_score_import.py /path/to/leviathan-export \
  --render-host /path/to/build/src/nr_score_pd/nr_heavy_render \
  --comfort-check \
  --install /path/to/play-dir
```

What it does in one step:

1. Auto-detects `--name` and `--bpm` from Leviathan banner comments (`[name / nr_name] — 138.00 BPM`), optional metadata JSON, or Pd `metro` tick interval (all overridable via `--name` / `--bpm`).
2. Runs `hvcc` (`-g c -n nr_<name>`) into a temporary build directory.
3. Compiles all generated C/C++ files plus the C-ABI bridge with the **exact engine math and optimization flags** (`-O3 -DNDEBUG -DHV_SIMD_NONE=1 -ffp-contract=off -fPIC -fvisibility=hidden`, C++20 `-fomit-frame-pointer -fvisibility-inlines-hidden`) using the engine's conda GCC toolchain (`x86_64-conda-linux-gnu-cc/c++`), and links with `-shared -Wl,-Bsymbolic -Wl,--version-script=exports.map` so audio is bit-identical to built-ins.
4. Renders 60 s at `gain=1.0` through `nr_heavy_render --plugin <name>.so --gain 1.0`, and measures ITU-R BS.1770-4 integrated LUFS (`ffmpeg ebur128`, with a pure-numpy BS.1770-4 fallback).
5. Computes `gain = 10^((-21.5 - lufs_raw) / 20)` (or uses `--gain` if explicitly passed) and writes `<name>.score.json`.
6. With `--comfort-check`, renders the calibrated 60 s audio to a temporary WAV and runs `~/dev/shared/claude/audio-taste/comfort_check.py`.
7. With `--install <play dir>`, copies `<name>.so` and `<name>.score.json` into `<play dir>/scores/`.

### Offline Plugin Rendering (`nr_heavy_render`)

```bash
# Built-in score by index (unchanged legacy CLI)
nr_heavy_render out_builtin.f32 60 25

# Direct plugin render using manifest gain
nr_heavy_render --plugin scores/croydon_vault.so --manifest scores/croydon_vault.score.json out_plugin.f32 60

# Scan a scores directory and select by name
nr_heavy_render --scores-dir /path/to/play-dir/scores --score-name croydon_vault out_named.f32 60

# Inspect registry (built-ins + plugins)
nr_heavy_render --scores-dir /path/to/play-dir/scores --list
```

---

## 5. Windows `.dll` Notes & MinGW Cross-Compile Design

The ABI (`src/nr_score_plugin.h`) and engine loader (`src/nr_heavy_dsp.cpp`) already include Win32 support (`__declspec(dllexport)`, `LoadLibraryA`, `GetProcAddress`, `FreeLibrary`, `.dll` scan suffix, and `;`-separated `nr_score_dir`).

### Key Windows Considerations

1. **Heavy's `HV_EXPORT` macro:** In `HvUtils.h`, `#if HV_WIN` defines `#define HV_EXPORT __declspec(dllexport)`. That would export all `hv_*` functions from the DLL unless suppressed. To keep the DLL exporting **only** `nr_score_plugin_v1`:
   - Pass a `.def` file (`exports.def`) alongside `-Wl,--exclude-all-symbols` (MinGW ld), or compile with `exports.def` so only `nr_score_plugin_v1` is placed in the PE export directory:
     ```def
     EXPORTS
       nr_score_plugin_v1
     ```
   - Even if internal symbols remain hidden or unimported, Windows PE binds intra-DLL calls to the DLL's own definitions by default (unlike ELF global interposition), and the engine only ever calls `GetProcAddress(h, "nr_score_plugin_v1")`.
2. **Allocator / CRT boundary:** `NRScoreInstance` is allocated inside `create()` and freed inside `destroy()` using the plugin DLL's own CRT heap, so the host and plugin never free across mismatched CRTs.
3. **Zero external runtime DLLs:** Link with `-static-libgcc -static-libstdc++` (and `-Wl,-Bstatic -lwinpthread -Wl,-Bdynamic` if the MinGW toolchain uses `winpthreads`) so `<name>.dll` runs on stock Windows without shipping extra MinGW runtime DLLs.

### Reference MinGW Cross-Compile Flags (Linux -> Windows x86_64)

```bash
CC=x86_64-w64-mingw32-gcc
CXX=x86_64-w64-mingw32-g++

COMMON_FLAGS=(
  -O3 -DNDEBUG
  -DHV_SIMD_NONE=1
  -ffp-contract=off
  -fvisibility=hidden
  -I"$HV_C_DIR" -I"$REPO/src"
)

# Compile Heavy C files
for f in "$HV_C_DIR"/*.c; do
  "$CC" "${COMMON_FLAGS[@]}" -c "$f" -o "$OBJ/$(basename "$f").o"
done

# Compile Heavy C++ files + nr_score_plugin_entry.cpp
for f in "$HV_C_DIR"/*.cpp "$WORK/nr_score_plugin_entry.cpp"; do
  "$CXX" "${COMMON_FLAGS[@]}" -std=c++20 -fomit-frame-pointer \
    -fvisibility-inlines-hidden -c "$f" -o "$OBJ/$(basename "$f").o"
done

# Link standalone Windows DLL exporting only nr_score_plugin_v1
"$CXX" -shared \
  -static-libgcc -static-libstdc++ \
  -Wl,--exclude-all-symbols \
  -Wl,--kill-at \
  "$OBJ"/*.o "$WORK/exports.def" \
  -lm \
  -o "${SCORE_NAME}.dll"
```

And in `<name>.score.json`, either omit `"plugin"` (the engine automatically resolves `<stem>.so` on POSIX and `<stem>.dll` on Windows!) or set `"plugin": "<name>.dll"` in Windows packages.
