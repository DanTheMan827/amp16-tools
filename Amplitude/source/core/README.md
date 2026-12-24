# Amplitude Load Loose Files for PS3 (5.5) and PS4 (5.2)

> This guide covers the core-only build. Use the collection README and the top-level patches folder for the complete release.

See START_HERE.md for installation.

Start with a supported executable and keep a backup of your patch configuration. Disable earlier versions of these features including any scanner or old scroll hooks. Cold boot after changes. No game files are bundled. The test fixture has empty media files and is for automated tests only.

## Try one song first

1. For CUSA02480 choose dist/01.00 or dist/01.01 matching the running app. Install just that folder's shadPS4/Amplitude.xml or GoldHEN/CUSA02480.xml in your patch manager. BothVersions is an alternative containing both version sets. The shadPS4 entries ship disabled. For RPCS3 import the complete desired YAML files from dist/RPCS3 for NPUB31810 or NPEB02398. Never paste a partial payload.
2. For custom song playback use extracted game assets retaining original paths. Enable **Load Loose Files**. The source resource and text DTA fallbacks affect shared loaders. Keep existing retail DTBs and platform-specific resources.
3. Use the folder under the running game's mounted asset tree. On PS4 this is /app0/ps4/custom_songs and on PS3 it is /dev_hdd0/game/<TITLE_ID>/USRDIR/ps3/custom_songs. Extract each archive. Example relative paths follow.

```
heatwave_boogienights/heatwave_boogienights.moggsong
heatwave_boogienights/heatwave_boogienights.mogg
heatwave_boogienights/heatwave_boogienights.mid
```

Use the same case for the folder and file stems. IDs accept 1–64 ASCII letters, digits, underscores and hyphens. IDs are uppercased for registration. Use trusted text .moggsong files below 16 KiB with valid song metadata. No song.dta, artwork, donor resolution or external registration utility is required by the scanner. Registration does not guarantee that a chart or environment will play.

## Debugging shadPS4

Look for these guest messages after a fresh boot with guest output captured.

- `[Amp] PS4 shared C registration 5.2 hook` means the database hook ran. If absent, check that the correct XML version and Load Loose Files toggle were applied and guest output is visible.
- `missing database arrays` means the patch could not locate the expected database structure.
- The PFS summary reports candidate folders and blocks read. Only direct child folders are scanned.
- Look for file errors, rejected metadata or `registered in World1`. The summary counts additions per invocation. A later zero after a successful pass can reflect duplicate detection. If registration succeeded but the song is invisible, capture the log through opening Song Select and report the game mode.

## Build settings

In `src/features.h`, set any of these defaults to 0 to omit that feature and rebuild. The builder runs the target C preprocessor for each platform. It includes only the selected hooks and instruction edits. All six default to 1. Turning them all off omits the Load Loose Files entry. Individual switches are independent, except that AMP_REFRESH_SONGS needs AMP_REGISTER_SONGS. Disabling a loader can leave registered songs unplayable.

| C macro | Effect |
| --- | --- |
| AMP_REGISTER_SONGS | Scan and register songs in World1 |
| AMP_LOOSE_FILES | Load extracted assets and check local files |
| AMP_SKIP_EMPTY_EVENTS | Skip empty event vectors in the preview tick calculation for all songs |
| AMP_SOURCE_RESOURCES | Allow the source resource fallback |
| AMP_TEXT_DTA | Allow text DTA fallback for serialized data |
| AMP_REFRESH_SONGS | Rescan custom songs whenever the song select opens |

Faster animation (50 ms per step) and Wrap at both ends remain separate optional patch entries. Neither changes the number of input events.

## Source layout

Each C source compiles independently. No implementation files are included by the preprocessor. Both platform builds and the PS4 host harness use the source lists in `tools/sources.py`.

| Files | Responsibility |
| --- | --- |
| `src/registration.c` and `registration.h` | Song metadata, validation, database insertion and scratch storage |
| `src/scan.h` and `src/io.h` | Shared scanner and file operation interfaces |
| `src/platform.h` and each platform’s `engine.h` | Select the engine ABI and declare platform calls and layouts |
| `src/ps3/scan.c` and `src/ps4/scan.c` | Directory enumeration and PFS scanning |
| `src/ps3/io.c` and `src/ps4/io.c` | File access, logging and array updates |
| `src/preview.c` and `preview.h` | Check the event range before reading the last tick |
| `src/text.h` | Inline string utilities for freestanding builds |
| `src/scroll.c` and `scroll.h` | Animation time and wrap flag |
| `registration.S` and `ui.S` in each platform folder | Hook entry and register handling |
| `src/ps3/calls.h` | Assembly-only macros for calling game functions |
| `src/ps4/pfs.c` and `pfs.h` | PFS record layout, validation and padding |

The PS3 builder resolves calls across objects and processes each object's constant references separately. The PS4 builder links the selected objects with GNU ld at the version-specific addresses. Linker scripts and assembly remain separate from the C implementations.

## Build and test

Use Python 3.10+ on x86-64 Linux with GCC and GNU binutils. Run from the project root in a virtual environment.

```sh
python -m pip install -r requirements.txt
python build.py all
python test.py
```

Use `python build.py ps3` for RPCS3 or `python build.py ps4` for both PS4 versions. Choose `100` or `101` for one PS4 version. Run the full test suite after an all build.

Optional original-image checks use `python build.py all --elf EBOOT.elf --v100 base.zip --v101 update.zip`. PS4 accepts raw eboot.bin or ZIP containing it at the root. The checks validate expected hashes and hook instructions. Build without optimization flags on Python so assertions run.

The C code handles scanning, registration, the preview guard and list settings. Assembly bridges preserve registers and replay displaced instructions. The existing fixed loader redirects, native file checks and branch edits live in tools/static.py. PS3 uses a freestanding PPC32 C payload with PPU save/restore bridges. PS4 uses position-independent x86-64 code in the FMOD wrapper area. That area must remain unused by the game and other patches.

Tests execute generated UI and preview hooks, model PPU64 saves on a PPC32 emulator, and exercise the PS4 scanner with host C mocks and reconstructed PFS records. They run the song select rescan on both consoles (PS4 on the host with AddressSanitizer, PS3 on the PPC32 emulator), run the PS3 text DTA hook, and check patch grouping across all 64 switch combinations. They do not run the real menus, emulator patch manager, resource loaders or audio playback.

Use NPUB31810 for the US game or NPEB02398 for the European game in place of <TITLE_ID>. The scanner follows the game’s region setting. If that setting is unavailable, it tries the US directory first and then the European directory.
