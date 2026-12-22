# Simple branch/value edits and direct calls to the game file-stat implementation.
loose3 = (
    # Dispatch all normal opens to the existing AsyncFilePS3 path.
    (0x179090, 0x41820054, 0x48000054),
    # Skip the header stat and retain the packaged asset naming mode.
    (0x19910C, 0x63C30000, 0x48000080),
    # Preserve the empty archive constructor and skip its header reader.
    (0x19F228, 0x4BFFF749, 0x60000000),
    # With no hash table, take the standard miss path that clears outputs.
    (0x19F438, 0x41820014, 0x41820080),
    # Audio (mogg_path): pass original path in r3, stat buffer at SP+184 in r4.
    # Call native stat. Nonzero takes the original failure path, zero continues.
    (0x709644, 0x31010090, 0x61230000),
    (0x709648, 0x61240000, 0x388100B8),
    (0x70964C, 0x4BA95D79, 0x4BA73CB9),
    (0x709658, 0x41820110, 0x40820110),
    (0x70965C, 0x80610088, 0x48000018),
    # Platform UI layout: pass original path in r3, stat buffer at SP+184 in r4.
    # Call native stat. Nonzero takes the original failure path, zero continues.
    (0x70971C, 0x80630E34, 0x60830000),
    (0x709720, 0x31010090, 0x388100B8),
    (0x709724, 0x4BA95CA1, 0x4BA73BE1),
    (0x709734, 0x41820020, 0x40820020),
    (0x709738, 0x80610088, 0x48000018),
)

simple4 = {
    ('01.00', 'loose'): ('Load loose files (no ARK or HDR)', 'Requires extracted PS4 assets with original paths under the game root.', [
        (0x006535ba, bytes.fromhex("eb3d")),
        (0x00675c0b, bytes.fromhex("e94e0000009090")),
        (0x00644474, bytes.fromhex("9090909090")),
        (0x006454e7, bytes.fromhex("eb46")),
        (0x00412fa0, bytes.fromhex("488bbd60ffffff488db520ffffffe85d38240085c00f8501010000e92700000090909090909090909090909090909090")),
        (0x00412fd0, bytes.fromhex("9090909090909090909090909090909090909090909090")),
        (0x00413078, bytes.fromhex("488bbd18ffffff488db520ffffffe88537240085c00f94c3e92900000090909090909090909090909090909090909090")),
        (0x004130a8, bytes.fromhex("909090909090909090909090909090")),
    ]),
    ('01.01', 'loose'): ('Load loose files (no ARK or HDR)', 'Requires extracted PS4 assets with original paths under the game root.', [
        (0x00653eba, bytes.fromhex("eb3d")),
        (0x00676590, bytes.fromhex("e94e0000009090")),
        (0x00644d74, bytes.fromhex("9090909090")),
        (0x00645de7, bytes.fromhex("eb46")),
        (0x00412fa0, bytes.fromhex("488bbd60ffffff488db520ffffffe85d41240085c00f8501010000e92700000090909090909090909090909090909090")),
        (0x00412fd0, bytes.fromhex("9090909090909090909090909090909090909090909090")),
        (0x00413078, bytes.fromhex("488bbd18ffffff488db520ffffffe88540240085c00f94c3e92900000090909090909090909090909090909090909090")),
        (0x004130a8, bytes.fromhex("909090909090909090909090909090")),
    ]),
    ('01.00', 'text_dta'): ('Load text DTA when compiled file is missing', 'If a _dta_ps4 file is missing but its text source exists (e.g. a .moggsong), parse the text. Needs Load loose files.', [
        (0x00612a95, bytes.fromhex("4885c0740931c0eb13")),
        (0x00612aa3, bytes.fromhex("31c990909090")),
    ]),
    ('01.00', 'resources'): ('Build _ps4 resources from source when compiled file is missing', 'Experimental. If a _ps4 file is missing but its source exists (e.g. .mid without .mid_ps4), build it at load time. Needs Load text DTA and Load loose files.', [
        (0x006125d4, bytes.fromhex("e9d5000000909090")),
        (0x006126b6, bytes.fromhex("9090909090909090")),
    ]),
    ('01.01', 'text_dta'): ('Load text DTA when compiled file is missing', 'If a _dta_ps4 file is missing but its text source exists (e.g. a .moggsong), parse the text. Needs Load loose files.', [
        (0x00613395, bytes.fromhex("4885c0740931c0eb13")),
        (0x006133a3, bytes.fromhex("31c990909090")),
    ]),
    ('01.01', 'resources'): ('Build _ps4 resources from source when compiled file is missing', 'Experimental. If a _ps4 file is missing but its source exists (e.g. .mid without .mid_ps4), build it at load time. Needs Load text DTA and Load loose files.', [
        (0x00612ed4, bytes.fromhex("e9d5000000909090")),
        (0x00612fb6, bytes.fromhex("9090909090909090")),
    ]),
}

# Keep existing DTBs. Compare zero against the raw timestamp only when missing.
text3=[(0x12b7b4,0x88a5edf8,0x40860020),(0x12b7b8,0x2c050000,0x4800000c)]
# Follow the existing source loader path through both retail gates.
resources3=[(0x12d440,0x4182008c,0x4800008c),(0x12d4e0,0x40820400,0x60000000)]
