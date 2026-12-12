# SPDX-License-Identifier: GPL-2.0-or-later
# Roccat Ryos MK Tool - (c) P. Courbis 2026 - https://github.com/pcourbis/Roccat-Ryos-Tool
# Protocole et tables issus de roccat-tools (Stefan Achatz, GPL v2).
"""Tables de noms pour le Roccat Ryos MK / MK Glow / MK Pro.

Source du protocole : roccat-tools (Stefan Achatz, GPLv2) et le pilote Linux
hid-roccat-ryos. Les noms de touches sont les noms d'usage HID (disposition
QWERTY US) : sur un clavier AZERTY, la touche marquée « A » s'appelle « Q ».
"""

# --- Codes d'usage HID clavier (page 0x07) + pseudo-codes Roccat -------------
HID_NAMES = {}
for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
    HID_NAMES[0x04 + i] = c
for i, c in enumerate("1234567890"):
    HID_NAMES[0x1E + i] = c
HID_NAMES.update({
    0x28: "ENTER", 0x29: "ESC", 0x2A: "BACKSPACE", 0x2B: "TAB", 0x2C: "SPACE",
    0x2D: "MINUS", 0x2E: "EQUAL", 0x2F: "LEFTBRACE", 0x30: "RIGHTBRACE",
    0x31: "BACKSLASH", 0x32: "NONUS_HASH", 0x33: "SEMICOLON", 0x34: "APOSTROPHE",
    0x35: "GRAVE", 0x36: "COMMA", 0x37: "DOT", 0x38: "SLASH", 0x39: "CAPSLOCK",
    0x46: "PRINTSCREEN", 0x47: "SCROLLLOCK", 0x48: "PAUSE", 0x49: "INSERT",
    0x4A: "HOME", 0x4B: "PAGEUP", 0x4C: "DELETE", 0x4D: "END", 0x4E: "PAGEDOWN",
    0x4F: "RIGHT", 0x50: "LEFT", 0x51: "DOWN", 0x52: "UP", 0x53: "NUMLOCK",
    0x54: "KP_SLASH", 0x55: "KP_ASTERISK", 0x56: "KP_MINUS", 0x57: "KP_PLUS",
    0x58: "KP_ENTER", 0x62: "KP_0", 0x63: "KP_DOT", 0x64: "NONUS_BACKSLASH",
    0x65: "APPLICATION", 0x66: "POWER", 0x67: "KP_EQUAL",
    0x74: "EXECUTE", 0x75: "HELP", 0x76: "MENU", 0x77: "SELECT", 0x78: "STOP",
    0x79: "AGAIN", 0x7A: "UNDO", 0x7B: "CUT", 0x7C: "COPY", 0x7D: "PASTE",
    0x7E: "FIND", 0x7F: "MUTE",
    0x85: "KP_COMMA", 0x87: "INTL1_RO", 0x88: "INTL2_KATAKANA", 0x89: "INTL3_YEN",
    0x8A: "INTL4_HENKAN", 0x8B: "INTL5_MUHENKAN", 0x90: "LANG1", 0x91: "LANG2",
    0xE0: "LEFTCTRL", 0xE1: "LEFTSHIFT", 0xE2: "LEFTALT", 0xE3: "LEFTWIN",
    0xE4: "RIGHTCTRL", 0xE5: "RIGHTSHIFT", 0xE6: "RIGHTALT", 0xE7: "RIGHTWIN",
    # pseudo-codes Roccat
    0xAA: "M1", 0xAB: "M2", 0xAC: "M3", 0xAD: "M4", 0xAE: "M5",
    0xF1: "FN", 0xF2: "T1", 0xF3: "T2", 0xF4: "T3",
})
for i in range(12):
    HID_NAMES[0x3A + i] = f"F{i + 1}"
    HID_NAMES[0x68 + i] = f"F{i + 13}"
for i in range(9):
    HID_NAMES[0x59 + i] = f"KP_{i + 1}"

# --- Types de touches (RyosKeyType) -------------------------------------------
KEY_TYPE_NAMES = {
    0x00: "DISABLED", 0x81: "SYSTEM_SHUTDOWN", 0x82: "SYSTEM_SLEEP",
    0x83: "SYSTEM_WAKE", 0x8C: "TALK_EASYSHIFT_ALL", 0xA3: "LIGHT",
    0xA7: "RECORD", 0xB0: "PROFILE_UP", 0xB1: "PROFILE_DOWN",
    0xB2: "PROFILE_CYCLE", 0xB3: "PROFILE_1", 0xB4: "PROFILE_2",
    0xB5: "PROFILE_3", 0xB6: "PROFILE_4", 0xB7: "PROFILE_5", 0xB8: "SHORTCUT",
    0xB9: "QUICKLAUNCH", 0xBA: "MACRO_PLAY_PAUSE", 0xBC: "TIMER",
    0xBD: "TIMER_STOP", 0xBE: "MACRO", 0xBF: "LED_MACRO", 0xC0: "APP_EMAIL",
    0xC1: "APP_CALCULATOR", 0xC2: "APP_MY_COMPUTER", 0xC3: "APP_BROWSER",
    0xC4: "WWW_SEARCH", 0xC5: "WWW_HOME", 0xC6: "WWW_BACK", 0xC7: "WWW_FORWARD",
    0xC8: "WWW_STOP", 0xC9: "WWW_REFRESH", 0xCA: "WWW_FAVORITES",
    0xCB: "MEDIA_OPEN_PLAYER", 0xCC: "MEDIA_PLAY_PAUSE", 0xCD: "MEDIA_NEXT_TRACK",
    0xCE: "MEDIA_PREV_TRACK", 0xCF: "MEDIA_STOP", 0xD0: "VOLUME_UP",
    0xD1: "VOLUME_DOWN", 0xD2: "VOLUME_MUTE", 0xD3: "STANDARD_SHIFT_1",
    0xD4: "STANDARD_SHIFT_2", 0xD5: "STANDARD_SHIFT_3", 0xD6: "STANDARD_SHIFT_4",
    0xD7: "STANDARD_SHIFT_5", 0xD8: "STANDARD_CTRL_1", 0xD9: "STANDARD_CTRL_2",
    0xDA: "STANDARD_CTRL_3", 0xDB: "STANDARD_CTRL_4", 0xDC: "STANDARD_CTRL_5",
    0xDD: "OPEN_DRIVER", 0xF1: "FN", 0xF5: "TALK_EASYSHIFT",
    0xF6: "TALK_EASYSHIFT_LOCK", 0xF7: "TALK_EASYAIM_1", 0xF8: "TALK_EASYAIM_2",
    0xF9: "TALK_EASYAIM_3", 0xFA: "TALK_EASYAIM_4", 0xFB: "TALK_EASYAIM_5",
    0xFF: "EASYSHIFT",
}
KT_SHORTCUT = 0xB8
KT_MACRO = 0xBE

# Espace de noms unique : types de touches prioritaires, puis codes HID.
CODE_NAMES = dict(HID_NAMES)
CODE_NAMES.update(KEY_TYPE_NAMES)
NAME_CODES = {}
for _code, _name in CODE_NAMES.items():
    assert _name not in NAME_CODES, f"nom dupliqué: {_name}"
    NAME_CODES[_name] = _code
# alias pratiques
NAME_CODES.update({"WIN": 0xE3, "LWIN": 0xE3, "RWIN": 0xE7, "102ND": 0x64,
                   "NONE": 0x00, "MENU_KEY": 0x65})

SHORTCUT_MODIFIERS = ["CTRL", "SHIFT", "ALT", "WIN"]  # bits 0..3 (RyosKeyModifier)


def code_name(code):
    return CODE_NAMES.get(code, f"0x{code:02x}")


def parse_code(value, what="code"):
    if isinstance(value, bool):
        raise ValueError(f"{what}: valeur invalide {value!r}")
    if isinstance(value, int):
        if not 0 <= value <= 0xFF:
            raise ValueError(f"{what}: {value} hors de 0..255")
        return value
    if isinstance(value, str):
        v = value.strip()
        if v.lower().startswith("0x"):
            return parse_code(int(v, 16), what)
        if v.upper() in NAME_CODES:
            return NAME_CODES[v.upper()]
    raise ValueError(f"{what}: nom inconnu {value!r} (utilisez un nom de la "
                     f"commande 'names' ou une valeur hexadécimale '0x..')")


# --- Positions physiques (valeurs par défaut de roccat-tools) -----------------
# keys_primary : 120 positions, nommées par leur code HID d'usine.
_PRIMARY_DEFAULT = bytes([
    0xaa, 0x29, 0x3a, 0x3c, 0x3e, 0x40, 0x42, 0x43, 0x44, 0x46, 0x53, 0x55, 0x35,
    0x1e, 0x3b, 0x3d, 0x3f, 0x41, 0x27, 0x2e, 0x45, 0x47, 0x54, 0x56, 0xab, 0x1f,
    0x20, 0x21, 0x23, 0x25, 0x2d, 0x2f, 0x89, 0x48, 0x5f, 0x61, 0x2b, 0x14, 0x08,
    0x22, 0x24, 0x26, 0x12, 0x30, 0x2a, 0x49, 0x60, 0x57, 0xac, 0x1a, 0x15, 0x17,
    0x1c, 0x0c, 0x13, 0x34, 0x31, 0x4a, 0x5c, 0x5e, 0x39, 0x04, 0x07, 0x0a, 0x18,
    0x0e, 0x0f, 0x32, 0x28, 0x4b, 0x5d, 0x85, 0xad, 0x16, 0x09, 0x0b, 0x0d, 0x10,
    0x33, 0x38, 0xe5, 0x4c, 0x59, 0x5b, 0xe1, 0x64, 0x1b, 0x19, 0x11, 0x36, 0x37,
    0x87, 0xe4, 0x4d, 0x5a, 0x58, 0xae, 0x1d, 0x06, 0x05, 0x8b, 0x8a, 0x90, 0x65,
    0x50, 0x4e, 0x62, 0x63, 0xe0, 0xe3, 0xe2, 0x91, 0x2c, 0x88, 0xe6, 0xf1, 0x51,
    0x52, 0x4f, 0xe7,
])
assert len(_PRIMARY_DEFAULT) == 120
PRIMARY_POSITIONS = [code_name(c) for c in _PRIMARY_DEFAULT]
assert len(set(PRIMARY_POSITIONS)) == 120
PRIMARY_DEFAULT = list(_PRIMARY_DEFAULT)

# Couches d'éclairage : 120 positions primaires + 3 touches Thumbster.
LIGHT_POSITIONS = PRIMARY_POSITIONS + ["T1", "T2", "T3"]

FUNCTION_POSITIONS = [code_name(0x3A + i) for i in range(15)]  # F1..F12, PRINT, SCROLL, PAUSE
MACRO_POSITIONS = ["M1", "M2", "M3", "M4", "M5"]
THUMBSTER_POSITIONS = ["T1", "T2", "T3"]
_EASYZONE_DEFAULT = [
    0x35, 0x1e, 0x1f, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x2d, 0x2e,
    0x89, 0x2a, 0x2b, 0x14, 0x1a, 0x08, 0x15, 0x17, 0x1c, 0x18, 0x0c, 0x12, 0x13,
    0x2f, 0x30, 0x31, 0x04, 0x16, 0x07, 0x09, 0x0a, 0x0b, 0x0d, 0x0e, 0x0f, 0x33,
    0x34, 0x32, 0x28, 0xe1, 0x64, 0x1d, 0x1b, 0x06, 0x19, 0x05, 0x11, 0x10, 0x36,
    0x37, 0x38, 0x87, 0xe5, 0xe0, 0xe3, 0xe2, 0x8b, 0x91, 0x2c, 0x90, 0x8a, 0x88,
    0xe6, 0x65, 0xe4, 0x49, 0x4a, 0x4b, 0x4c, 0x4d, 0x4e, 0x52, 0x50, 0x51, 0x4f,
    0x53, 0x54, 0x55, 0x56, 0x5f, 0x60, 0x61, 0x57, 0x5c, 0x5d, 0x5e, 0x85, 0x59,
    0x5a, 0x5b, 0x58, 0x62, 0x63,
]
assert len(_EASYZONE_DEFAULT) == 96
EASYZONE_POSITIONS = [code_name(c) for c in _EASYZONE_DEFAULT]
assert len(set(EASYZONE_POSITIONS)) == 96

KEY_MASK_BITS = ["TAB", "CAPSLOCK", "LEFTWIN", "RIGHTWIN", "APPLICATION", "LEFTSHIFT"]

LIGHT_LAYERS = ["NORMAL", "LEFT_SHIFT", "RIGHT_SHIFT", "LEFT_CTRL", "RIGHT_CTRL",
                "LEFT_ALT", "RIGHT_ALT", "LEFT_WIN", "RIGHT_WIN", "EASY_SHIFT", "FN"]
LAYER_EFFECTS = {0: "off", 1: "fade", 2: "ripple"}
ILLUMINATION_MODES = {0: "automatic", 1: "manual"}
DIMNESS_TYPES = {0: "value", 1: "starlit_sky", 2: "macro", 3: "fall_asleep"}
KEYSTROKE_ACTIONS = {1: "press", 2: "release"}


def enum_name(table, value):
    return table.get(value, value)


def enum_parse(table, value, what):
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    for k, v in table.items():
        if v == value:
            return k
    raise ValueError(f"{what}: valeur inconnue {value!r} (attendu: {list(table.values())})")
