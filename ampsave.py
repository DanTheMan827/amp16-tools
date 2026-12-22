#!/usr/bin/env python3
"""
Convert Amplitude (2016) campaign saves between PS3 and PS4.

Usage:
    python3 ampsave.py ps3-to-ps4 INPUT OUTPUT
    python3 ampsave.py ps4-to-ps3 INPUT OUTPUT

The file is ``amp_profile_campaign.bin`` (PS3 title NPUB31810, PS4 title CUSA02480).
The layout below was worked out from the PS3 executable's load and save code and
checked against real saves from both platforms: each one decodes and re-encodes to
an identical file.


FILE LAYOUT
-----------
Both platforms use the same Harmonix "z-stream" container:

    offset  size  contents
    0       1     'z' (0x7A)  - stream marker
    1       4     outer version, always 0
    5       4     encryption key
    9       ...   encrypted body (see below)
    end-1   1     '{' (0x7B)  - outer terminator, written after encryption is
                                switched off, so it is NOT encrypted

The encrypted body is itself a z-stream:

    'z'                     inner marker
    u32  inner version      always 1
    campaign section        see read_campaign()
    settings section        see read_settings()
    (PS3 only) zero bytes   pads the whole file to exactly 32 KB
    '{'                     inner terminator


ENCRYPTION
----------
Each body byte is XORed with the low byte of the next value from a Park-Miller
"minimal standard" random generator (multiplier 16807, modulus 2^31 - 1), seeded
from the key. The key is read as a signed 32-bit number: 0 becomes 1 and a
negative key is negated. There is no checksum or hash.


PLATFORM DIFFERENCES
--------------------
                        PS3                 PS4
    byte order          big-endian          little-endian
    file size           fixed 32,768        exactly the data length
    campaign revision   26                  25

Revision 26 adds a single byte (``rev26_flag``) that revision 25 does not have.
Converting to PS4 drops it; converting to PS3 writes it as 0.


FIELD NAMES
-----------
Fields whose purpose is clear from the game data are named after it. The rest
are named after where the game stores them in its in-memory campaign object
(for example ``flag_0x90`` is the byte at offset 0x90). Their values are copied
unchanged, so the exact meaning does not matter for conversion.
"""

import struct
import sys
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

STREAM_MARKER = 0x7A        # 'z' - starts every z-stream
STREAM_TERMINATOR = 0x7B    # '{' - ends every z-stream
HEADER_SIZE = 9             # marker (1) + outer version (4) + key (4)

CAMPAIGN_SLOT_COUNT = 15    # Regions 1-3: four songs and one bonus song each
MAX_STRING_LENGTH = 0x10000 # the game rejects longer strings

PLATFORMS = {
    # byte_order: struct prefix; file_size: fixed size or None;
    # campaign_revision: revision this platform's game writes
    'ps3': {'byte_order': '>', 'file_size': 0x8000, 'campaign_revision': 26},
    'ps4': {'byte_order': '<', 'file_size': None,   'campaign_revision': 25},
}


# ---------------------------------------------------------------------------
# Encryption
# ---------------------------------------------------------------------------

def next_random(state):
    """Advance the Park-Miller generator one step (Schrage's method, as the game does)."""
    state = (state % 127773) * 16807 - (state // 127773) * 2836
    if state <= 0:
        state += 0x7FFFFFFF
    return state


def seed_from_key(key):
    """Turn a stored key into the generator's starting state, exactly as the game does."""
    signed_key = struct.unpack('<i', struct.pack('<I', key & 0xFFFFFFFF))[0]
    if signed_key == 0:
        return 1
    return -signed_key if signed_key < 0 else signed_key


def xor_with_keystream(data, key):
    """Encrypt or decrypt (the operation is its own inverse)."""
    state = seed_from_key(key)
    output = bytearray()
    for byte in data:
        state = next_random(state)
        output.append(byte ^ (state & 0xFF))
    return bytes(output)


# ---------------------------------------------------------------------------
# Binary reader / writer with a selectable byte order
# ---------------------------------------------------------------------------

class Reader:
    def __init__(self, data, byte_order):
        self.data = data
        self.position = 0
        self.byte_order = byte_order

    def u8(self):
        value = self.data[self.position]
        self.position += 1
        return value

    def u16(self):
        value = struct.unpack_from(self.byte_order + 'H', self.data, self.position)[0]
        self.position += 2
        return value

    def u32(self):
        value = struct.unpack_from(self.byte_order + 'I', self.data, self.position)[0]
        self.position += 4
        return value

    def raw(self, length):
        value = self.data[self.position:self.position + length]
        self.position += length
        return value

    def string(self):
        """A u32 length followed by that many bytes (no terminator)."""
        length = self.u32()
        if length >= MAX_STRING_LENGTH:
            raise ValueError('implausible string length %#x at offset %#x' % (length, self.position))
        return self.raw(length).decode('latin1')


class Writer:
    def __init__(self, byte_order):
        self.data = bytearray()
        self.byte_order = byte_order

    def u8(self, value):
        self.data.append(value & 0xFF)

    def u16(self, value):
        self.data += struct.pack(self.byte_order + 'H', value)

    def u32(self, value):
        self.data += struct.pack(self.byte_order + 'I', value & 0xFFFFFFFF)

    def raw(self, value):
        self.data += value

    def string(self, value):
        encoded = value.encode('latin1')
        self.u32(len(encoded))
        self.data += encoded


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class SongRecord:
    """One best result for a song at one difficulty."""
    song_id: str        # e.g. 'PERFECTBRAIN', or a custom song's ID
    score: int          # u16
    difficulty: int     # 0-4 (one record per song and difficulty)
    stat_a: int         # u8, purpose not confirmed
    stat_b: int         # u8, purpose not confirmed (values look like a percentage)
    stat_c: int         # u8, purpose not confirmed (1 in every record seen)
    stat_d: int         # u8, purpose not confirmed (100 in every record seen)


@dataclass
class CampaignSlot:
    """Progress for one of the 15 campaign songs, in campaign order."""
    score: int          # u16, 0 if not played in campaign
    flag: int           # u8
    difficulty: int     # u8, difficulty it was beaten on


@dataclass
class Campaign:
    revision: int
    legacy_string: str                  # read and discarded by the game
    song_records: list                  # list of SongRecord
    input_map: str                      # e.g. 'input_right_dominant_smart'
    input_values_a: list                # list of u32
    input_values_b: list                # list of u32
    flag_0x90: int
    unlock_tokens: list                 # unlocked items: 'World1', song IDs, ...
    flag_0x91: int
    rev26_flag: int                     # only stored by revision 26 (PS3)
    flag_0x92: int
    counter_0x28: int                   # u32
    value_0x97: int
    value_0x95: int
    value_0x96: int
    symbol_0x2c: str                    # e.g. 'RECESSION'
    value_0x98: int
    value_0x99: int
    campaign_slots: list                # list of CampaignSlot, always 15


@dataclass
class Settings:
    """Small section owned by the game's profile manager."""
    revision: int
    flag: int
    value_bytes: bytes                  # 4 bytes, kept raw and byte-swapped between platforms


@dataclass
class CampaignSave:
    outer_version: int
    key: int
    inner_version: int
    campaign: Campaign
    settings: Settings
    source_byte_order: str = field(default='>')


# ---------------------------------------------------------------------------
# Section readers and writers
# ---------------------------------------------------------------------------

def read_campaign(reader):
    """Mirror of the game's campaign loader (PS3 0x7516c4)."""
    revision = reader.u8()
    if revision < 23:
        raise ValueError('campaign revision %d is older than this tool supports (23+)' % revision)

    legacy_string = reader.string()
    song_records = [
        SongRecord(reader.string(), reader.u16(), reader.u8(), reader.u8(),
                   reader.u8(), reader.u8(), reader.u8())
        for _ in range(reader.u32())
    ]
    input_map = reader.string()
    input_values_a = [reader.u32() for _ in range(reader.u32())]
    input_values_b = [reader.u32() for _ in range(reader.u32())]
    flag_0x90 = reader.u8()
    unlock_tokens = [reader.string() for _ in range(reader.u32())]
    flag_0x91 = reader.u8()
    rev26_flag = reader.u8() if revision > 25 else 0
    flag_0x92 = reader.u8() if revision > 23 else 1
    counter_0x28 = reader.u32()
    value_0x97 = reader.u8()
    value_0x95 = reader.u8()
    value_0x96 = reader.u8() if revision > 24 else 0
    symbol_0x2c = reader.string()
    value_0x98 = reader.u8()
    value_0x99 = reader.u8()
    campaign_slots = [CampaignSlot(reader.u16(), reader.u8(), reader.u8())
                      for _ in range(CAMPAIGN_SLOT_COUNT)]

    return Campaign(revision, legacy_string, song_records, input_map, input_values_a,
                    input_values_b, flag_0x90, unlock_tokens, flag_0x91, rev26_flag,
                    flag_0x92, counter_0x28, value_0x97, value_0x95, value_0x96,
                    symbol_0x2c, value_0x98, value_0x99, campaign_slots)


def write_campaign(writer, campaign, revision):
    """Write the campaign section at the given revision (25 for PS4, 26 for PS3)."""
    writer.u8(revision)
    writer.string(campaign.legacy_string)

    writer.u32(len(campaign.song_records))
    for record in campaign.song_records:
        writer.string(record.song_id)
        writer.u16(record.score)
        for value in (record.difficulty, record.stat_a, record.stat_b, record.stat_c, record.stat_d):
            writer.u8(value)

    writer.string(campaign.input_map)
    for values in (campaign.input_values_a, campaign.input_values_b):
        writer.u32(len(values))
        for value in values:
            writer.u32(value)

    writer.u8(campaign.flag_0x90)
    writer.u32(len(campaign.unlock_tokens))
    for token in campaign.unlock_tokens:
        writer.string(token)
    writer.u8(campaign.flag_0x91)
    if revision > 25:
        writer.u8(campaign.rev26_flag)
    if revision > 23:
        writer.u8(campaign.flag_0x92)
    writer.u32(campaign.counter_0x28)
    writer.u8(campaign.value_0x97)
    writer.u8(campaign.value_0x95)
    if revision > 24:
        writer.u8(campaign.value_0x96)
    writer.string(campaign.symbol_0x2c)
    writer.u8(campaign.value_0x98)
    writer.u8(campaign.value_0x99)

    for slot in campaign.campaign_slots:
        writer.u16(slot.score)
        writer.u8(slot.flag)
        writer.u8(slot.difficulty)


def read_settings(reader):
    """Mirror of the game's settings loader (PS3 0x711444), revision 5 or later."""
    revision = reader.u8()
    if revision < 5:
        raise ValueError('settings revision %d is older than this tool supports (5+)' % revision)
    flag = reader.u8()
    if revision == 5:
        reader.u32()                    # revision 5 has an extra value the game discards
    value_bytes = reader.raw(4)
    return Settings(revision, flag, value_bytes)


def write_settings(writer, settings, source_byte_order):
    writer.u8(6)                        # both platforms write revision 6
    writer.u8(settings.flag)
    if writer.byte_order == source_byte_order:
        writer.raw(settings.value_bytes)
    else:
        writer.raw(settings.value_bytes[::-1])


# ---------------------------------------------------------------------------
# Whole file
# ---------------------------------------------------------------------------

def load_save(path, platform):
    """Read and decrypt a save written by the given platform ('ps3' or 'ps4')."""
    byte_order = PLATFORMS[platform]['byte_order']
    data = open(path, 'rb').read()

    if data[0] != STREAM_MARKER:
        raise ValueError('not an Amplitude save: missing z-stream marker')
    if data[-1] != STREAM_TERMINATOR:
        raise ValueError('not an Amplitude save: missing outer terminator')

    outer_version, key = struct.unpack_from(byte_order + 'II', data, 1)
    body = xor_with_keystream(data[HEADER_SIZE:-1], key)

    reader = Reader(body, byte_order)
    if reader.u8() != STREAM_MARKER:
        raise ValueError('decryption failed: wrong platform or damaged file')
    inner_version = reader.u32()
    campaign = read_campaign(reader)
    settings = read_settings(reader)

    trailing = body[reader.position:]
    if trailing[-1:] != bytes([STREAM_TERMINATOR]) or trailing[:-1].strip(b'\0'):
        raise ValueError('unexpected data after the settings section')

    return CampaignSave(outer_version, key, inner_version, campaign, settings, byte_order)


def build_save(save, platform, key=None):
    """Encode a save for the given platform. Reuses the original key unless one is given."""
    settings = PLATFORMS[platform]
    byte_order = settings['byte_order']
    key = save.key if key is None else key

    body = Writer(byte_order)
    body.u8(STREAM_MARKER)
    body.u32(save.inner_version)
    write_campaign(body, save.campaign, settings['campaign_revision'])
    write_settings(body, save.settings, save.source_byte_order)

    if settings['file_size']:
        # header + inner terminator + outer terminator surround the padded body
        padding = settings['file_size'] - HEADER_SIZE - 2 - len(body.data)
        if padding < 0:
            raise ValueError('save data too large for the %s fixed file size' % platform.upper())
        body.raw(b'\0' * padding)
    body.u8(STREAM_TERMINATOR)

    header = Writer(byte_order)
    header.u8(STREAM_MARKER)
    header.u32(save.outer_version)
    header.u32(key)

    return bytes(header.data) + xor_with_keystream(bytes(body.data), key) + bytes([STREAM_TERMINATOR])


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def main(arguments):
    directions = ('ps3-to-ps4', 'ps4-to-ps3')
    if len(arguments) != 3 or arguments[0] not in directions:
        sys.exit('usage: python3 ampsave.py ps3-to-ps4|ps4-to-ps3 INPUT OUTPUT')

    source_platform, target_platform = arguments[0].split('-to-')
    input_path, output_path = arguments[1], arguments[2]

    save = load_save(input_path, source_platform)
    with open(output_path, 'wb') as output_file:
        output_file.write(build_save(save, target_platform))

    campaign = save.campaign
    print('%s revision %d -> %s revision %d: %d song records, %d unlock tokens, written to %s'
          % (source_platform.upper(), campaign.revision, target_platform.upper(),
             PLATFORMS[target_platform]['campaign_revision'], len(campaign.song_records),
             len(campaign.unlock_tokens), output_path))


if __name__ == '__main__':
    main(sys.argv[1:])