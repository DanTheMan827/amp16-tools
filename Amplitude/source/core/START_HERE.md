# Amplitude Load Loose Files 5.2

> This guide covers the core-only build. Use the collection README and the top-level patches folder for the complete release.


1. Start with a supported executable and extracted game assets in their original paths. No SPRX or executable edits are required. Back up the old patch configuration and disable its scanner, loose files, preview guard, both fallbacks and old navigation hooks.
2. **RPCS3** (NPUB31810 or NPEB02398) — import the complete `dist/RPCS3/custom_songs.yml`. The optional `speed.yml` and `wrap.yml` are independent.
3. **PS4** (CUSA02480) — choose the matching `dist/01.00` or `dist/01.01` folder. Install only its `shadPS4/Amplitude.xml` or `GoldHEN/CUSA02480.xml`. The BothVersions folder is an alternative if your loader filters by AppVer.
4. Enable **Load Loose Files**. This includes registration, loose files, the empty preview event guard, source resource fallback and text DTA fallback. **Faster animation** and **Wrap at both ends** are optional.
5. Extract each song one folder below the custom song directory, then cold boot. Later changes are picked up the next time the song select opens. Use `/dev_hdd0/game/<TITLE_ID>/USRDIR/ps3/custom_songs/` on PS3 or `/app0/ps4/custom_songs/` on PS4.

For example, folder `foo` must contain `foo.moggsong`, `foo.mid` and `foo.mogg`. There is no recursive search or ZIP extraction. PS3 accepts directory entries only. PS4 ignores known regular file types and probes other candidates for the exact filenames. Incomplete folders can log errors and are skipped. Check the paths inside the metadata too. Registration does not rewrite them.

## PS4 diagnostics

Look for `[Amp] PS4 shared C registration 5.2 hook`, individual `registered in World1` messages, a `[Amp] PFS scan` summary and a positive World1 count on the first pass. Candidate counts exclude hidden names and known regular files. They do not guarantee playable songs.

If no songs are added, check the mounted directory, file names and metadata. A later scan can report duplicates.

## Scope and evidence

The patch uses the game's existing sceKernelOpen, sceKernelRead and sceKernelClose imports for directory enumeration. It interprets little-endian PFS records using a 16-byte header and eight-byte alignment. Names are copied by length. Each 64 KiB block is validated before its candidates are registered. The scanner accepts short reads, stops on large zero-filled tails to avoid repeated directory data, and caps traversal at 16 blocks (1 MiB). A malformed block stops discovery and any songs from previous blocks stay registered.

The automated tests reconstruct the first /app0/assets/misc read from the [PS4 firmware 11.52 directory trace](https://github.com/user-attachments/files/24341030/Enderman_01.00__OFW11.52.log) and check its SHA-256 against that capture. The sample contains 42 entries including dot entries and regular files. The test executes the parser bytes from both XML formats for both game versions. Additional host tests simulate song directories, read errors, repeated data, incomplete trios and empty scans. The [rb4 PFS implementation](https://github.com/LlysiX/shadPS4/blob/2a3c5c9c8e1f791fa954fcd7a71a778d7dba7f6a/src/core/file_sys/directories/pfs_directory.cpp) informed the simulated records.

These checks do not establish live compatibility. Actual game loading, folder enumeration and playback have not been tested in shadPS4 or on a PS4. To roll back, restore your previous patch configuration and its associated files.

Use NPUB31810 for the US game or NPEB02398 for the European game in place of <TITLE_ID>. The scanner follows the game’s region setting. If that setting is unavailable, it tries the US directory first and then the European directory.
