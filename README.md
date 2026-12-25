# Amplitude (2016) Tools

This repo contains a save converter to go between PS3/PS4 format, and a number of patches that can change the game in various ways.

## Patches
- **Loose Loose Files:** Loads game data that has been unpacked from .hdr/ark files and adds the ability to load loose songs from a new `custom_songs` directory.  This also allows loading of certain resources directly rather than needing to be serialized ahead of time.
- **Song Select - Faster animation:** Sets animation time to 50 ms.
- **Song Select - Wrap at both ends:** Enables the native wrap flag.
- **Unlock All Content:** Use the game unlock_all option at startup. Includes the local backer checks. Requires installed assets."
- **FPS Unlock:** Disables the game's internal VSync to allow higher frame rates and potentially reduce input latency.
- **Automatic Backer Unlock:** Enable local backer status, ship and song while active. Requires original assets.
- **Enable Cheats:** Enables the built-in cheat manager at startup.
- **Skip Intro:** Boots straight to the title screen, skipping the logos, rating screen and intro movie.
- **Render Resolution:** Various render resolution patches ranging from 720p to 4320p (8k).  Probably not extremely useful for real systems.

## AI
It was entirely AI-written, so if that's not your thing, you don't have to use it... but feel free to look at the code if you'd like.  **The patches are genuinely useful for people interested in modifying the game scripts, or working with custom songs regardless of the patch code origin.**

Some interesting bits even if you're just interested in knowing where to start for hand-coding might be the linker definitions for the native methods used by the code.

- PS4
    - [syms100.ld](Amplitude/source/core/src/ps4/syms100.ld)
    - [syms101.ld](Amplitude/source/core/src/ps4/syms101.ld)
- PS3
    - [registration.S](Amplitude/source/core/src/ps3/registration.S)