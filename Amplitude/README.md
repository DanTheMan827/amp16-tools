# Amplitude • PS3 and PS4 patch collection

Use the files in **patches/** to play. The **source/** folder contains the C code, platform assembly, linker data, patch generators and tests. No compilation is required for the supplied patches.

| Target | Install from | Game |
| --- | --- | --- |
| RPCS3 | `patches/RPCS3/Amplitude.yml` | NPUB31810 and NPEB02398 |
| shadPS4 | `patches/shadPS4/Amplitude.xml` | CUSA02480, 01.00 or 01.01 |
| GoldHEN | `patches/GoldHEN/CUSA02480.xml` | CUSA02480, 01.00 or 01.01 |

Local builds use `0.1.0` from `source/core/tools/version.py`. Pushing a tag such as `v1.2.3` publishes the three loader ZIPs with patch version `1.2.3`. The workflow changes only the packaged copies.

Back up your current patches and save data. Use a supported executable, remove older copies of these patches from active patch directories and cold boot after changes. Restore your backup to roll back.

## PS4 installation

Install **one XML per loader**. Each file covers both 01.00 and 01.01, with 16 options per version. Each group uses an exact AppVer because addresses differ between builds. Use a version-aware loader. Do not combine the old single-version files with this release.

- **shadPS4 on Windows** — close the launcher. Move old Amplitude XMLs out of the patches directory. Copy Amplitude.xml into `%APPDATA%\shadPS4\patches\shadPS4\` or the portable `user\patches\shadPS4\` directory. Regenerate files.json if needed. There should be only one entry for CUSA02480 in that repository. Reopen Cheats / Patches, select the Patches tab and save your choices. Reopen it to verify they persisted. **Unlock All Content starts enabled.** Re-enable Load Loose Files if you use it. QtLauncher can clear the other version's checkboxes when saving. After switching game versions, check your selections again and save before launch.
- **GoldHEN** — put CUSA02480.xml in the patch loader's XML directory. Preserve any unrelated patches from your existing file. Select the desired options in your loader.

Choose **at most one** resolution. The eight presets are 1280×720, 1600×900, 1920×1080, 2560×1440, 3200×1800, 3840×2160, 5120×2880 and 7680×4320. Disable all presets to restore the game settings. Test 1440p first. Large backbuffers may exceed memory limits and prevent startup. Disable the preset if that happens.

## RPCS3 installation

Remove duplicate older entries and import `patches/RPCS3/Amplitude.yml` once. Enable the options you want individually. The file covers all four PPU hashes and both title IDs. RPCS3 selects the matching hash. If you switch builds, check the enabled options for the new hash. The full build produces the same single YAML automatically.

| PS3 executable | RPCS3 identifier |
|---|---|
| 1.00 US and EU | `PPU-f47e64f348897aac071b44277cbb3f452c946816` |
| 1.01 US and EU | `PPU-0331b4910b3ef76a6e55b9b4c69ae7eaed3a79fb` |
| Original or original keyrev1C | `PPU-9cff2295ee144926f6ca3d10bca94d1f70b955ce` |
| Savedata-patched keyrev04 | `PPU-a29808118bb35b2a118c252d2a536a5168444f34` |

The 1.00 code layout needs different branch targets. The original and keyrev04 pair share one layout and their three differing bytes are left intact. Other modified builds may have different identifiers. No save diagnostics are included.

| Option | Effect |
| --- | --- |
| Load Loose Files | Shared C registration and four supporting loader and preview changes |
| Song Select - Faster animation | 50 ms song selection animation |
| Song Select - Wrap at both ends | Wrap at both ends of the song list |
| Unlock All Content | Activate the game's unlock_all startup option |
| Automatic Backer Unlock | Backer status, ship and song independently of Unlock All |
| Enable Cheats | Enable the game’s native cheat manager at startup |
| Skip Intro | Boot straight to the title screen |
| FPS Unlock | Activate no_vsync and set the game's frame wait to zero |

**FPS Unlock** is optional on both platforms. It disables the game’s internal VSync. The PS4 flag change has been verified in simulation. Actual frame rates and latency still need live testing.

For RPCS3 FPS testing turn off the RPCS3 frame limiter and VSync. Keep the default VBlank frequency and clock settings. Check song timing, audio sync and tearing. The patch cannot override external caps.

On both platforms, Unlock All includes the local backer checks. Use Automatic Backer Unlock alone if you only want those benefits. These options require the original assets. They do not install missing content or explicitly complete campaign saves.

## Enable Cheats

This optional patch clears the game's `disable_cheats` setting during initialization on both consoles. It lets the game initialize its own cheat manager, load `long_cheats` and register its script handlers. Cold boot after enabling it. The patch is independent of Unlock All Content. To test it in isolation, disable Unlock All Content first.

The game data supplies the cheat definitions. The patch adds no new menu, codes or key mappings. If the retail data lacks the required cheat configuration, startup may fail or no codes may be available. Disable the patch and cold boot to restore normal startup. Native cheat-use tracking remains intact. Branch behavior has been simulated. No live code sequence has been confirmed.

## Skip Intro

This optional patch boots straight to the “Press X To Begin” title screen. It skips the Sony and Harmonix logos, the ESRB or PEGI rating screen and the Harmonix intro movie on both consoles.

At boot the game loads `ui/startup/startup.layout`. That screen only plays the intro and then runs `$ui goto "ui/start.layout"`. The patch makes the first load name `ui/start.layout` directly. The boot state already waits for that layout.

Loading the title screen alone is not enough. While the intro plays, the shell's boot preloader requests a fixed list of scenes with the `copy_on_instance` flag set, one at a time. The flag makes each later use of a scene a fresh copy. Every shell layout except the title screen loads its background as a unique resource. The title screen uses the shared `ui/shell/organic.scene` and relies on that flag. Without the intro the title screen loads first and, after you return from the main menu, has no background. So before loading the title screen, the patch queues the leading list entries, up to and including the background, with the same request and flags the preloader uses. The preloader then continues with the rest of the list as usual.

| Target | Hook | Code | Queued before the title screen |
| --- | --- | --- | --- |
| PS3 | `0x7def78` (1.00: `0x7deb60`) | 14-word RPCS3 allocation calling `0x4bf83c` | `ui/shell/organic.scene` (list `0x105cc90`) |
| PS4 01.00 | `0x4cd151` | 74 bytes at `0xa5fa80` calling `0x52b7a0` | `ui/start.scene`, `ui/shell/organic.scene` (list `0x13bcb80`) |
| PS4 01.01 | `0x4cd2c1` | 74 bytes at `0xa606e0` calling `0x52c400` | Same, list `0x13c0b80` |

The PS4 code uses the `intro` region of the FMOD wrapper area, `0x1f80` to `0x20a0`, so Load Loose Files and Skip Intro can be enabled together. The tests run each hook with the request stubbed, and with the original executables they check every instruction and string the patch relies on. The PS3 1.00 addresses follow the known code shift and have not been checked against that executable.

## Load Loose Files

The PS3 and PS4 versions have the same features.

The synchronous DataResource loader prefers the compiled DTB. When it is
absent, the patch tries the logical text path and then the compiled file’s
sibling without the final `_dta_ps3` or `_dta_ps4`. For example, remove or move
`ps4/config/amplitude.dta_dta_ps4` to use `config/amplitude.dta` or
`ps4/config/amplitude.dta` (on PS3, `ps3/config/amplitude.dta_dta_ps3`). This
applies to all names handled by this loader. It uses the game’s runtime parser
and skips the Holmes cache write and reload. Keep backups and preserve the
directory structure for includes. Other resource types keep their previous
behavior.

Custom songs are scanned at boot and again every time the song select opens,
so you can add, edit or remove song folders while the game sits on the title
screen. Each rescan:

- registers new folders;
- replaces a song whose metadata (`.moggsong`) changed, for example a new title;
- unregisters songs whose folder was removed or no longer passes the checks.

A rescan that cannot list the whole folder (missing folder, read error or a
malformed listing) changes nothing. To remove every custom song, leave the
`custom_songs` folder empty instead of deleting it. Changing only the `.mogg`
or `.mid` of an existing song does not count as a change; the game reads those
when the song is played. Retail songs are never touched.

Loads game data that has been unpacked from .hdr/ark files and adds the ability to load loose songs from a new `custom_songs` directory.  This also allows loading of certain resources directly rather than needing to be serialized ahead of time.

Enable Load Loose Files only with the game's extracted data in its original directory structure. Keep platform-specific resources and any DTBs you do not want to replace. Registration, the song select rescan, loose files, empty preview event handling, source resource fallback and text DTA fallback share one toggle. No SPRX is required.

- PS3 uses `/dev_hdd0/game/<TITLE_ID>/USRDIR/ps3/custom_songs/`.
- PS4 uses `/app0/ps4/custom_songs/` on the active mount.

A folder named `foo` must contain `foo.moggsong`, `foo.mid` and `foo.mogg` with matching case. Use 1–64 ASCII letters, digits, underscores or hyphens for the folder name. Check the internal paths in the text metadata. The scanner looks one level deep. PS4 uses only the PFS directory scan. If it fails or finds no valid songs, no new entries are added. See source/core/START_HERE.md for diagnostics. Test fixtures have empty media files and are unsuitable for playback.

## Build with GNU Make

Use GNU Make 4.3 or later, Python 3.10+, GCC and GNU binutils on x86-64 Linux. The Python requirements include Zig for PS3 cross-compilation, PyYAML, pyelftools and Unicorn. Make picks up the local virtual environment automatically.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
make -j4
make -j4 package
```

No game executables or local configuration are needed to build, test or package the patches. The default targets use known patch sites. In particular, the six PS4 backer locations per version are recorded in the generator and checked independently during verification.

| Command | Result |
| --- | --- |
| `make` or `make all` | Build both consoles in `build/patches/` |
| `make ps3` | Generate one `build/patches/RPCS3/Amplitude.yml` |
| `make ps4` | Generate the shadPS4 and GoldHEN XML files |
| `make core` | Build intermediate loader and navigation patches without original executables |
| `make test` | Build the core and run the mocked and simulated tests |
| `make check` | Build both consoles and run the binary-free tests |
| `make compare` | Compare generated patches byte for byte with the shipped `patches/` directory |
| `make verify` | Check both consoles against original executables |
| `make verify-ps3` | Verify one supported PS3 ELF |
| `make verify-ps4` | Verify both supported PS4 versions |
| `make package` | Run checks and create patches-only and full source ZIPs under `build/dist/` |
| `make clean` | Remove generated files under `build/` |
| `make help` | List the targets |

Make tracks C and assembly dependencies, including included headers. Edit `source/core/src/features.h` to customize the loader, then rebuild. Custom builds and different compiler versions may produce expected differences in `make compare`. Run `make clean` after switching compilers. To verify the original distribution, run `sha256sum -c SHA256SUMS` before editing.

### Optional executable verification

Supply the paths on the command line or copy `config.mk.example` to `config.mk` and edit it. Use raw executables. Verification checks the selected inputs, simulates game-specific instructions, and regenerates the patches separately to compare them with the normal build. Run verify-ps3 once per distinct PS3 executable you want to check.

```sh
make verify-ps3 ELF="/path/to/EBOOT.elf"
make verify-ps4 V100="/path/to/01.00/eboot.bin" V101="/path/to/01.01/eboot.bin"
# With all paths set in config.mk
make verify
```

The top-level build keeps the shipped patches intact. Packages omit the local configuration, game binaries and build caches. The legacy `python build.py` command also accepts optional `--elf` and paired `--v100` and `--v101` paths. It verifies supplied inputs and copies a checked build to `rebuilt/` or the directory selected with `--out`.

| Source | Purpose |
| --- | --- |
| Makefile | Compile C and assembly and track dependencies for each console |
| build.py | Validate inputs, merge patches by version and check for overlapping writes |
| package.py | Package generated patches and source |
| source/core/src/features.h | Six C switches for Load Loose Files. Set any to 0 and rebuild. The rescan needs registration. |
| source/core/src/ | Registration, folder scanning, PFS parsing, preview guard, UI settings and platform bridges |
| source/core/tools/ | Compilation, linking, static loader edits and patch output |
| source/core/tests/ | Host mocks, synthetic fixtures, switch combinations and instruction simulation |
| source/cheats/build.py | Native cheat manager startup patches and instruction tests |
| source/intro/build.py | Skip Intro patches and instruction tests |
| source/backer/build_backer.py | Backer patches and tests |
| source/unlocks/build.py | Unlock All, FPS and resolution generators and tests |

Tests cover generated instructions, registration with mocked engine calls, PFS parsing, backbuffer dimensions, frame wait selection and patch compatibility. Actual gameplay, performance, hardware compatibility and QtLauncher save behavior have not been verified in a live session.

Use NPUB31810 for the US game or NPEB02398 for the European game in place of <TITLE_ID>. The scanner follows the game’s region setting. If that setting is unavailable, it tries the US directory first and then the European directory.
