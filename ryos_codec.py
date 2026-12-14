# SPDX-License-Identifier: GPL-2.0-or-later
# Roccat Ryos MK Tool - (c) P. Courbis 2026 - https://github.com/pcourbis/Roccat-Ryos-Tool
# Protocole et tables issus de roccat-tools (Stefan Achatz, GPL v2).
"""Encodage/décodage des rapports HID du Ryos MK <-> structures JSON éditables."""
import struct

from ryos_tables import (
    KT_MACRO, KT_SHORTCUT, SHORTCUT_MODIFIERS, code_name, parse_code,
    PRIMARY_POSITIONS, PRIMARY_DEFAULT, LIGHT_POSITIONS, FUNCTION_POSITIONS,
    MACRO_POSITIONS, THUMBSTER_POSITIONS, EASYZONE_POSITIONS, KEY_MASK_BITS,
    LIGHT_LAYERS, LAYER_EFFECTS, ILLUMINATION_MODES, DIMNESS_TYPES,
    KEYSTROKE_ACTIONS, enum_name, enum_parse,
)

# report id, taille, requête de sélection (control 0x04)
R_CONTROL = 0x04
R_PROFILE = 0x05
R_INFO = 0x0F
BLOCKS = {
    #  nom               rid   taille  requête  taille sur 16 bits
    "keys_primary":    (0x06, 0x7D,   0xA0,    False),
    "keys_function":   (0x07, 0x5F,   0xA1,    False),
    "keys_macro":      (0x08, 0x23,   0xA2,    False),
    "keys_thumbster":  (0x09, 0x17,   0xA3,    False),
    "keys_extra":      (0x0A, 0x08,   0xB2,    False),
    "keys_easyzone":   (0x0B, 0x126,  0xA5,    True),
    "key_mask":        (0x0C, 0x06,   0xB0,    False),
    "light":           (0x0D, 0x10,   0xB1,    False),
}
R_MACRO, R_LIGHT_MACRO, R_STORED_LIGHTS = 0x0E, 0x19, 0x17
MACRO_SIZE = 0x7D2
STORED_LIGHTS_SIZE = 0x566
REQ_STORED_LIGHTS = {"automatic": 0xC0, "manual": 0xD0}
REQ_LIGHT_MACRO = 0xE0
MACRO_KEYSTROKES_MAX = 480

# index de macro par emplacement de touche (cf. roccat-tools)
MACRO_INDEX_BASE = {"keys_macro": 0x00, "keys_thumbster": 0x0A, "keys_easyzone": 0x10}


class CodecError(ValueError):
    pass


def checksum(buf):
    return sum(buf) & 0xFFFF


def checksum_ok(buf, end=None):
    end = len(buf) - 2 if end is None else end
    return struct.unpack_from("<H", buf, end)[0] == checksum(buf[:end])


def finalize(buf, report_id, profile, size16):
    """Remplit report_id / taille / profil et recalcule la somme de contrôle."""
    buf[0] = report_id
    if size16:
        struct.pack_into("<H", buf, 1, len(buf))
        buf[3] = profile
    else:
        buf[1] = len(buf)
        buf[2] = profile
    struct.pack_into("<H", buf, len(buf) - 2, checksum(buf[:-2]))
    return bytes(buf)


def _int(v, what, lo=0, hi=0xFF):
    """Convertit en entier et vérifie les bornes (pas de troncature silencieuse)."""
    if isinstance(v, bool):
        raise CodecError(f"{what}: valeur invalide {v!r}")
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise CodecError(f"{what}: entier attendu, reçu {v!r}")
    if not lo <= n <= hi:
        raise CodecError(f"{what}: {n} hors de {lo}..{hi}")
    return n


def _clean(d):
    """Ignore les clés commençant par '_' (commentaires)."""
    return {k: v for k, v in d.items() if not str(k).startswith("_")}


def _keyed(obj, positions, what, default=None):
    obj = _clean(obj)
    unknown = set(obj) - set(positions)
    if unknown:
        raise CodecError(f"{what}: touches inconnues {sorted(unknown)}")
    out = []
    for i, p in enumerate(positions):
        if p in obj:
            out.append(obj[p])
        elif default is not None:
            out.append(default(i))
        else:
            raise CodecError(f"{what}: touche manquante {p!r}")
    return out


# --- boutons (RoccatButton : type, modifier, key) -----------------------------
def dec_button(b):
    t, m, k = b
    d = {"type": code_name(t)}
    if t == KT_SHORTCUT:
        mods = [SHORTCUT_MODIFIERS[i] for i in range(4) if m & (1 << i)]
        if m & 0xF0:
            mods.append(m & 0xF0)
        d["modifiers"] = mods
        d["key"] = code_name(k)
    elif m or k:
        d["modifier"] = m
        d["key"] = code_name(k)
    return d


def enc_button(d, what):
    if isinstance(d, str):
        d = {"type": d}
    d = _clean(d)
    t = parse_code(d.get("type", 0), f"{what}.type")
    k = parse_code(d.get("key", 0), f"{what}.key")
    if "modifiers" in d:
        m = 0
        for mod in d["modifiers"]:
            if isinstance(mod, int) and not isinstance(mod, bool):
                m |= _int(mod, f"{what}.modifiers")
            elif str(mod).upper() in SHORTCUT_MODIFIERS:
                m |= 1 << SHORTCUT_MODIFIERS.index(str(mod).upper())
            else:
                raise CodecError(f"{what}.modifiers: {mod!r} inconnu ({SHORTCUT_MODIFIERS})")
    else:
        m = _int(d.get("modifier", 0), f"{what}.modifier")
    return bytes([t, m, k])


# --- blocs de touches ----------------------------------------------------------
def dec_keys_primary(buf):
    return {p: code_name(buf[3 + i]) for i, p in enumerate(PRIMARY_POSITIONS)}


def enc_keys_primary(obj, profile):
    vals = _keyed(obj, PRIMARY_POSITIONS, "keys_primary",
                  default=lambda i: PRIMARY_DEFAULT[i])
    buf = bytearray(BLOCKS["keys_primary"][1])
    for i, v in enumerate(vals):
        buf[3 + i] = parse_code(v, f"keys_primary.{PRIMARY_POSITIONS[i]}")
    return finalize(buf, 0x06, profile, False)


def _dec_buttons(buf, offset, positions, layers):
    """layers=True -> {"normal": {...}, "easyshift": {...}}."""
    n = len(positions)
    btn = lambda i: dec_button(buf[offset + 3 * i: offset + 3 * i + 3])
    if not layers:
        return {p: btn(i) for i, p in enumerate(positions)}
    return {"normal": {p: btn(i) for i, p in enumerate(positions)},
            "easyshift": {p: btn(n + i) for i, p in enumerate(positions)}}


def _enc_buttons(obj, positions, layers, what):
    if layers:
        obj = _clean(obj)
        seq = (_keyed(obj.get("normal", {}), positions, f"{what}.normal")
               + _keyed(obj.get("easyshift", {}), positions, f"{what}.easyshift"))
        names = [f"normal.{p}" for p in positions] + [f"easyshift.{p}" for p in positions]
    else:
        seq = _keyed(obj, positions, what)
        names = list(positions)
    return [enc_button(b, f"{what}.{n}") for b, n in zip(seq, names)]


BUTTON_BLOCKS = {
    # nom: (positions, deux couches normal/easyshift, offset des données)
    "keys_function": (FUNCTION_POSITIONS, True, 3),
    "keys_macro": (MACRO_POSITIONS, True, 3),
    "keys_thumbster": (THUMBSTER_POSITIONS, True, 3),
    "keys_easyzone": (EASYZONE_POSITIONS, False, 4),
}


def button_slots(name):
    """Liste (chemin JSON, index de bouton) pour un bloc de boutons."""
    positions, layers, _ = BUTTON_BLOCKS[name]
    if not layers:
        return [((p,), i) for i, p in enumerate(positions)]
    n = len(positions)
    return ([(("normal", p), i) for i, p in enumerate(positions)]
            + [(("easyshift", p), n + i) for i, p in enumerate(positions)])


def dec_button_block(name, buf):
    positions, layers, off = BUTTON_BLOCKS[name]
    return _dec_buttons(buf, off, positions, layers)


def enc_button_block(name, obj, profile):
    positions, layers, off = BUTTON_BLOCKS[name]
    rid, size, _, size16 = BLOCKS[name]
    buf = bytearray(size)
    for i, b in enumerate(_enc_buttons(obj, positions, layers, name)):
        buf[off + 3 * i: off + 3 * i + 3] = b
    return finalize(buf, rid, profile, size16)


def dec_keys_extra(buf):
    return {"capslock": code_name(buf[3]), "fn": code_name(buf[4]), "unused": buf[5]}


def enc_keys_extra(obj, profile):
    obj = _clean(obj)
    buf = bytearray(BLOCKS["keys_extra"][1])
    buf[3] = parse_code(obj.get("capslock", "EASYSHIFT"), "keys_extra.capslock")
    buf[4] = parse_code(obj.get("fn", "FN"), "keys_extra.fn")
    buf[5] = _int(obj.get("unused", 0), "keys_extra.unused")
    return finalize(buf, 0x0A, profile, False)


def dec_key_mask(buf):
    m = buf[3]
    d = {n: bool(m & (1 << i)) for i, n in enumerate(KEY_MASK_BITS)}
    if m & 0xC0:
        d["other_bits"] = m & 0xC0
    return d


def enc_key_mask(obj, profile):
    obj = _clean(obj)
    unknown = set(obj) - set(KEY_MASK_BITS) - {"other_bits"}
    if unknown:
        raise CodecError(f"key_mask: clés inconnues {sorted(unknown)}")
    m = _int(obj.get("other_bits", 0), "key_mask.other_bits")
    for i, n in enumerate(KEY_MASK_BITS):
        if obj.get(n, True):
            m |= 1 << i
    buf = bytearray(BLOCKS["key_mask"][1])
    buf[3] = m
    return finalize(buf, 0x0C, profile, False)


_LIGHT_FIELDS = ["brightness", "dimness", "timeout_minutes", "unknown1", "unknown2",
                 "unknown3", "unknown4", "illumination_mode", "macro_exec_feedback",
                 "dimness_type", "unknown5"]


def dec_light(buf):
    d = dict(zip(_LIGHT_FIELDS, buf[3:14]))
    d["illumination_mode"] = enum_name(ILLUMINATION_MODES, d["illumination_mode"])
    d["dimness_type"] = enum_name(DIMNESS_TYPES, d["dimness_type"])
    d["macro_exec_feedback"] = bool(d["macro_exec_feedback"]) if d["macro_exec_feedback"] in (0, 1) else d["macro_exec_feedback"]
    return d


def enc_light(obj, profile):
    obj = _clean(obj)
    unknown = set(obj) - set(_LIGHT_FIELDS)
    if unknown:
        raise CodecError(f"light: clés inconnues {sorted(unknown)}")
    vals = []
    for f in _LIGHT_FIELDS:
        if f not in obj:
            raise CodecError(f"light: champ manquant {f!r}")
        v = obj[f]
        if f == "illumination_mode":
            v = enum_parse(ILLUMINATION_MODES, v, "light.illumination_mode")
        elif f == "dimness_type":
            v = enum_parse(DIMNESS_TYPES, v, "light.dimness_type")
        elif f == "macro_exec_feedback" and isinstance(v, bool):
            v = int(v)  # décodé en booléen quand il vaut 0 ou 1
        vals.append(_int(v, f"light.{f}"))
    if not 0 <= vals[0] <= 5:
        raise CodecError("light.brightness doit être entre 0 et 5")
    buf = bytearray(BLOCKS["light"][1])
    buf[3:14] = bytes(vals)
    return finalize(buf, 0x0D, profile, False)


# --- éclairage par touche (stored lights, Ryos MK Pro uniquement) -------------
def dec_stored_lights(buf):
    layers = {}
    for li, lname in enumerate(LIGHT_LAYERS):
        off = 5 + li * 125
        keys = buf[off + 2: off + 125]
        layer = {"effect": enum_name(LAYER_EFFECTS, buf[off]), "fade_delay": buf[off + 1],
                 "on": [LIGHT_POSITIONS[i] for i, v in enumerate(keys) if v & 1],
                 "blink": [LIGHT_POSITIONS[i] for i, v in enumerate(keys) if v & 2]}
        other = {LIGHT_POSITIONS[i]: v for i, v in enumerate(keys) if v & 0xFC}
        if other:
            layer["raw_values"] = other
        layers[lname] = layer
    return layers


def enc_stored_lights(obj, profile, mode):
    obj = _clean(obj)
    unknown = set(obj) - set(LIGHT_LAYERS)
    if unknown:
        raise CodecError(f"stored_lights: couches inconnues {sorted(unknown)}")
    buf = bytearray(STORED_LIGHTS_SIZE)
    buf[4] = mode
    for li, lname in enumerate(LIGHT_LAYERS):
        layer = _clean(obj.get(lname, {}))
        off = 5 + li * 125
        buf[off] = _int(enum_parse(LAYER_EFFECTS, layer.get("effect", "off"), f"{lname}.effect"),
                        f"stored_lights.{lname}.effect")
        buf[off + 1] = _int(layer.get("fade_delay", 0), f"stored_lights.{lname}.fade_delay")
        vals = [0] * 123
        for key, bit in (("on", 1), ("blink", 2)):
            for name in layer.get(key, []):
                if name not in LIGHT_POSITIONS:
                    raise CodecError(f"stored_lights.{lname}.{key}: touche inconnue {name!r}")
                vals[LIGHT_POSITIONS.index(name)] |= bit
        for name, v in layer.get("raw_values", {}).items():
            if name not in LIGHT_POSITIONS:
                raise CodecError(f"stored_lights.{lname}.raw_values: touche inconnue {name!r}")
            vals[LIGHT_POSITIONS.index(name)] = _int(v, f"stored_lights.{lname}.raw_values.{name}")
        buf[off + 2: off + 125] = bytes(vals)
    return finalize(buf, R_STORED_LIGHTS, profile, True)


# --- macros ---------------------------------------------------------------------
def _dec_name(raw):
    s, _, rest = raw.partition(b"\0")
    if any(rest) or any(c < 0x20 for c in s):
        return "hex:" + raw.hex()
    return s.decode("latin-1")


def _enc_name(v, what):
    if v.startswith("hex:"):
        raw = bytes.fromhex(v[4:])
    else:
        raw = v.encode("latin-1")
        if len(raw) > 23:
            raise CodecError(f"{what}: 23 caractères maximum")
    if len(raw) > 24:
        raise CodecError(f"{what}: trop long")
    return raw.ljust(24, b"\0")


def macro_used_size(buf):
    count = min(struct.unpack_from("<H", buf, 78)[0], MACRO_KEYSTROKES_MAX)
    return 80 + 4 * count + 2


def dec_macro(buf):
    count = min(struct.unpack_from("<H", buf, 78)[0], MACRO_KEYSTROKES_MAX)
    strokes = []
    for i in range(count):
        key, action, period = struct.unpack_from("<BBH", buf, 80 + 4 * i)
        strokes.append([code_name(key), enum_name(KEYSTROKE_ACTIONS, action), period])
    return {"macroset_name": _dec_name(buf[14:38]), "macro_name": _dec_name(buf[54:78]),
            "loop": buf[5], "default_action": buf[6],
            "unknown1": buf[7:14].hex(), "unknown2": buf[38:54].hex(),
            "keystrokes": strokes}


def enc_macro(obj, report_id, profile, button_index):
    obj = _clean(obj)
    strokes = obj.get("keystrokes", [])
    if len(strokes) > MACRO_KEYSTROKES_MAX:
        raise CodecError(f"macro: {len(strokes)} actions, maximum {MACRO_KEYSTROKES_MAX}")
    buf = bytearray(MACRO_SIZE)
    buf[0] = report_id
    buf[3] = profile
    buf[4] = button_index
    buf[5] = _int(obj.get("loop", 1), "macro.loop")
    buf[6] = _int(obj.get("default_action", 0), "macro.default_action")
    buf[7:14] = bytes.fromhex(obj.get("unknown1", "00" * 7)).ljust(7, b"\0")[:7]
    buf[14:38] = _enc_name(obj.get("macroset_name", ""), "macroset_name")
    buf[38:54] = bytes.fromhex(obj.get("unknown2", "00" * 16)).ljust(16, b"\0")[:16]
    buf[54:78] = _enc_name(obj.get("macro_name", ""), "macro_name")
    struct.pack_into("<H", buf, 78, len(strokes))
    for i, s in enumerate(strokes):
        if isinstance(s, dict):
            s = [s["key"], s["action"], s.get("delay_ms", 0)]
        key = parse_code(s[0], f"macro.keystrokes[{i}].key")
        action = _int(enum_parse(KEYSTROKE_ACTIONS, s[1], f"macro.keystrokes[{i}].action"),
                      f"macro.keystrokes[{i}].action")
        delay = _int(s[2], f"macro.keystrokes[{i}].delay_ms", 0, 0xFFFF)
        struct.pack_into("<BBH", buf, 80 + 4 * i, key, action, delay)
    end = 80 + 4 * len(strokes)
    struct.pack_into("<H", buf, 1, end + 2)
    struct.pack_into("<H", buf, end, checksum(buf[:end]))
    return bytes(buf)


# --- table générique pour les blocs fixes ---------------------------------------
DECODERS = {
    "keys_primary": dec_keys_primary,
    "keys_function": lambda b: dec_button_block("keys_function", b),
    "keys_macro": lambda b: dec_button_block("keys_macro", b),
    "keys_thumbster": lambda b: dec_button_block("keys_thumbster", b),
    "keys_extra": dec_keys_extra,
    "keys_easyzone": lambda b: dec_button_block("keys_easyzone", b),
    "key_mask": dec_key_mask,
    "light": dec_light,
}
ENCODERS = {
    "keys_primary": enc_keys_primary,
    "keys_function": lambda o, p: enc_button_block("keys_function", o, p),
    "keys_macro": lambda o, p: enc_button_block("keys_macro", o, p),
    "keys_thumbster": lambda o, p: enc_button_block("keys_thumbster", o, p),
    "keys_extra": enc_keys_extra,
    "keys_easyzone": lambda o, p: enc_button_block("keys_easyzone", o, p),
    "key_mask": enc_key_mask,
    "light": enc_light,
}
