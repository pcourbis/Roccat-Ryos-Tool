#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Roccat Ryos MK Tool - (c) P. Courbis 2026 - https://github.com/pcourbis/Roccat-Ryos-Tool
# Protocole et tables issus de roccat-tools (Stefan Achatz, GPL v2).
"""ryos_tool - sauvegarde / restauration des profils d'un clavier Roccat Ryos MK
(MK, MK Glow, MK Pro) sous forme de fichiers JSON éditables.

Exemples :
  python ryos_tool.py list
  python ryos_tool.py dump -o mon_clavier.json
  python ryos_tool.py diff mon_clavier.json
  python ryos_tool.py restore mon_clavier.json --dry-run
  python ryos_tool.py restore mon_clavier.json --device 1 --map 3:1
"""
import argparse
import datetime
import json
import struct
import sys
import time

try:
    import hid
except ImportError:  # pragma: no cover
    hid = None

import ryos_codec as C
from ryos_tables import (CODE_NAMES, KEY_TYPE_NAMES, HID_NAMES, LIGHT_LAYERS,
                         code_name, ILLUMINATION_MODES)

VID = 0x1E7D
PIDS = {0x3138: "Ryos MK", 0x31CE: "Ryos MK Glow", 0x3232: "Ryos MK Pro"}
PID_PRO = 0x3232
PROFILE_NUM = 5
__version__ = "1.0"
FORMAT = "roccat-ryos-mk-config"
STATUS = {0: "critique", 2: "invalide", 4: "critique (2)"}

# Ordre de lecture/écriture repris de roccat-tools.
BLOCK_ORDER = ["keys_primary", "keys_macro", "keys_function", "keys_extra",
               "keys_thumbster", "keys_easyzone", "key_mask", "light"]
SECTIONS = BLOCK_ORDER + ["macros", "light_macro", "stored_lights"]


class DeviceError(IOError):
    pass


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# =============================================================================
# Accès matériel
# =============================================================================
class Ryos:
    """Interface de contrôle (rapports « feature ») d'un clavier Ryos."""

    def __init__(self, path, pid, verbose=False):
        self.path, self.pid, self.verbose = path, pid, verbose
        self.h = hid.device()
        self.h.open_path(path)

    @property
    def is_pro(self):
        return self.pid == PID_PRO

    @property
    def model(self):
        return PIDS.get(self.pid, f"0x{self.pid:04x}")

    def close(self):
        self.h.close()

    # --- primitives ---
    def get(self, rid, size):
        try:
            data = bytes(self.h.get_feature_report(rid, size))
        except (OSError, ValueError) as e:
            raise DeviceError(f"lecture du rapport 0x{rid:02x} impossible : {e}")
        if len(data) < size or data[0] != rid:
            raise DeviceError(f"rapport 0x{rid:02x} : réponse inattendue ({len(data)} octets)")
        if self.verbose:
            log(f"  < 0x{rid:02x} {data[:16].hex(' ')}{' ...' if size > 16 else ''}")
        return data[:size]

    def send(self, buf):
        if self.verbose:
            log(f"  > 0x{buf[0]:02x} {bytes(buf[:16]).hex(' ')}{' ...' if len(buf) > 16 else ''}")
        try:
            n = self.h.send_feature_report(bytes(buf))
        except (OSError, ValueError) as e:
            raise DeviceError(f"écriture du rapport 0x{buf[0]:02x} impossible : {e}")
        if n < 0:
            raise DeviceError(f"écriture du rapport 0x{buf[0]:02x} refusée")

    def check_write(self, init_wait=0.15, tolerate=False):
        """Attend que le clavier confirme l'opération (rapport control 0x04)."""
        time.sleep(init_wait)
        wait, deadline = 0.01, time.monotonic() + 10
        while True:
            status = self.get(C.R_CONTROL, 3)[1]
            if status == 1:
                return True
            if status == 3 and time.monotonic() < deadline:  # occupé
                time.sleep(wait)
                wait += 0.01
                continue
            if tolerate:
                return False
            raise DeviceError(f"le clavier a répondu : statut {STATUS.get(status, status)}")

    def select(self, profile, request, tolerate=False):
        self.send(bytes([C.R_CONTROL, profile, request]))
        return self.check_write(0.15, tolerate)

    def write(self, buf):
        self.send(buf)
        self.check_write(0.15)

    # --- lectures de haut niveau ---
    def info(self):
        b = self.get(C.R_INFO, 8)
        return {"firmware": f"{b[2] // 100}.{b[2] % 100:02d}", "dfu_version": b[3],
                "raw": b.hex()}

    def active_profile(self):
        return self.get(C.R_PROFILE, 3)[2]

    def set_active_profile(self, profile):
        self.write(bytes([C.R_PROFILE, 3, profile]))

    def read_block(self, profile, name):
        rid, size, req, _ = C.BLOCKS[name]
        # roccat-tools ignore un statut invalide pour keys_extra (bug firmware)
        self.select(profile, req, tolerate=(name == "keys_extra"))
        return self.get(rid, size)

    def read_macro(self, profile, index):
        self.select(profile, index)
        return self.get(C.R_MACRO, C.MACRO_SIZE)

    def read_light_macro(self, profile):
        self.select(profile, C.REQ_LIGHT_MACRO, tolerate=True)
        return self.get(C.R_LIGHT_MACRO, C.MACRO_SIZE)

    def read_stored_lights(self, profile, mode):
        self.select(profile, C.REQ_STORED_LIGHTS[mode])
        return self.get(C.R_STORED_LIGHTS, C.STORED_LIGHTS_SIZE)


def find_devices():
    if hid is None:
        sys.exit("Le module 'hid' est absent : installez-le avec  py -m pip install hidapi")
    found = []
    for d in hid.enumerate(VID, 0):
        if d["product_id"] not in PIDS:
            continue
        # Chaque clavier expose plusieurs collections HID : on garde celle qui
        # répond au rapport « info » (sous Windows : usage page 0x0B).
        try:
            h = hid.device()
            h.open_path(d["path"])
            ok = len(h.get_feature_report(C.R_INFO, 8)) == 8
            h.close()
        except (OSError, ValueError):
            ok = False
        if ok:
            found.append(d)
    return found


def open_device(args):
    devs = find_devices()
    if not devs:
        sys.exit("Aucun clavier Roccat Ryos MK détecté (fermez le logiciel Roccat Swarm s'il tourne).")
    if args.device >= len(devs):
        sys.exit(f"--device {args.device} : seulement {len(devs)} clavier(s) détecté(s) (voir 'list').")
    d = devs[args.device]
    dev = Ryos(d["path"], d["product_id"], verbose=args.verbose)
    log(f"Clavier #{args.device} : {dev.model}, firmware {dev.info()['firmware']}")
    return dev


# =============================================================================
# Profil complet <-> JSON
# =============================================================================
def _get(obj, path):
    for p in path:
        obj = obj[p]
    return obj


def read_profile(dev, p):
    """Lit un profil (index 0..4) et retourne sa représentation JSON."""
    prof = {}
    for name in BLOCK_ORDER:
        buf = dev.read_block(p, name)
        if not C.checksum_ok(buf):
            log(f"  attention : somme de contrôle incorrecte pour {name} (profil {p + 1})")
        prof[name] = C.DECODERS[name](buf)
    for name, base in C.MACRO_INDEX_BASE.items():
        for path, idx in C.button_slots(name):
            btn = _get(prof[name], path)
            if btn["type"] == "MACRO":
                buf = dev.read_macro(p, base + idx)
                if not C.checksum_ok(buf, C.macro_used_size(buf) - 2):
                    log(f"  attention : somme de contrôle incorrecte pour la macro {name}.{'.'.join(path)}")
                btn["macro"] = C.dec_macro(buf)
    if dev.is_pro:
        if prof["light"]["dimness_type"] == "macro":
            prof["light_macro"] = C.dec_macro(dev.read_light_macro(p))
        prof["stored_lights"] = {m: C.dec_stored_lights(dev.read_stored_lights(p, m))
                                 for m in ("manual", "automatic")}
    return prof


def read_all(dev, profiles):
    data = {
        "_format": FORMAT, "_version": 1,
        "_aide": "Noms de touches = usages HID QWERTY US (voir 'ryos_tool.py names'). "
                 "Les clés commençant par '_' sont ignorées.",
        "device": {"model": dev.model, "product_id": f"0x{dev.pid:04x}", **dev.info()},
        "active_profile": dev.active_profile() + 1,
        "dumped_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "profiles": {},
    }
    for p in profiles:
        log(f"Lecture du profil {p + 1}...")
        data["profiles"][str(p + 1)] = read_profile(dev, p)
    return data


def encode_profile(prof, p, is_pro, sections=None):
    """Traduit un profil JSON en liste d'opérations d'écriture.

    Chaque opération : (libellé, kind, arg, bytes) avec kind dans
    block / macro / light_macro / stored_lights."""
    want = lambda s: sections is None or s in sections
    ops = []

    def add_block(name):
        if name in prof and want(name):
            ops.append((name, "block", name, C.ENCODERS[name](prof[name], p)))

    def add_macros(name):
        if name not in prof or not want("macros"):
            return
        base = C.MACRO_INDEX_BASE[name]
        for path, idx in C.button_slots(name):
            btn = _get(prof[name], path)
            if not isinstance(btn, dict) or str(btn.get("type", "")).upper() != "MACRO":
                continue
            label = f"macro {name}.{'.'.join(path)}"
            if "macro" not in btn:
                log(f"  attention : {label} est de type MACRO sans contenu 'macro' -> ignorée")
                continue
            ops.append((label, "macro", base + idx,
                        C.enc_macro(btn["macro"], C.R_MACRO, p, base + idx)))

    for name in BLOCK_ORDER:
        add_block(name)
        if name in C.MACRO_INDEX_BASE:
            add_macros(name)

    has_lights = "light_macro" in prof or "stored_lights" in prof
    if has_lights and not is_pro:
        log("  note : le clavier cible n'est pas un MK Pro -> éclairage par touche ignoré")
    if is_pro:
        if "light_macro" in prof and want("light_macro"):
            lm = dict(prof["light_macro"], macroset_name="", loop=0)
            ops.append(("light_macro", "light_macro", None,
                        C.enc_macro(lm, C.R_LIGHT_MACRO, p, 0)))
        if "stored_lights" in prof and want("stored_lights"):
            for mode, code in (("manual", 1), ("automatic", 0)):
                if mode in prof["stored_lights"]:
                    ops.append((f"stored_lights.{mode}", "stored_lights", mode,
                                C.enc_stored_lights(prof["stored_lights"][mode], p, code)))
    return ops


# Erreurs possibles lors de l'encodage d'un profil JSON invalide.
ENCODE_ERRORS = (ValueError, KeyError, TypeError, IndexError, struct.error)


def read_for_op(dev, p, kind, arg):
    if kind == "block":
        return dev.read_block(p, arg)
    if kind == "macro":
        return dev.read_macro(p, arg)
    if kind == "light_macro":
        return dev.read_light_macro(p)
    return dev.read_stored_lights(p, arg)


def compare_len(kind, buf):
    return C.macro_used_size(buf) if kind in ("macro", "light_macro") else len(buf)


# =============================================================================
# Formatage JSON compact et lisible
# =============================================================================
def _scalar(v):
    return not isinstance(v, (dict, list))


def to_json(o, ind=0, width=110):
    sp = "  " * ind
    if isinstance(o, dict):
        if not o:
            return "{}"
        flat = json.dumps(o, ensure_ascii=False)
        if all(_scalar(v) or (isinstance(v, list) and all(map(_scalar, v))) for v in o.values()) \
                and len(flat) + len(sp) <= width:
            return flat
        items = [f"{sp}  {json.dumps(k, ensure_ascii=False)}: {to_json(v, ind + 1, width)}"
                 for k, v in o.items()]
        return "{\n" + ",\n".join(items) + "\n" + sp + "}"
    if isinstance(o, list):
        flat = json.dumps(o, ensure_ascii=False)
        if all(map(_scalar, o)) or len(flat) + len(sp) <= width:
            return flat
        items = [f"{sp}  {to_json(v, ind + 1, width)}" for v in o]
        return "[\n" + ",\n".join(items) + "\n" + sp + "]"
    return json.dumps(o, ensure_ascii=False)


def save_json(data, path):
    with open(path, "w", encoding="utf-8") as f:
        f.write(to_json(data) + "\n")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if data.get("_format") != FORMAT:
        sys.exit(f"{path} : ce n'est pas un fichier {FORMAT}")
    return data


def json_diff(a, b, path=""):
    """Différences entre deux structures JSON (a = fichier, b = clavier)."""
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in list(a) + [k for k in b if k not in a]:
            if str(k).startswith("_"):
                continue
            if k not in a:
                out.append(f"{path}.{k}: absent du fichier")
            elif k not in b:
                out.append(f"{path}.{k}: absent du clavier")
            else:
                out += json_diff(a[k], b[k], f"{path}.{k}")
    elif a != b:
        out.append(f"{path}: fichier={json.dumps(a, ensure_ascii=False)}  "
                   f"clavier={json.dumps(b, ensure_ascii=False)}")
    return out


# =============================================================================
# Commandes
# =============================================================================
def parse_profiles(text):
    if not text:
        return list(range(PROFILE_NUM))
    out = []
    for t in text.split(","):
        n = int(t)
        if not 1 <= n <= PROFILE_NUM:
            sys.exit(f"profil {n} invalide (1..{PROFILE_NUM})")
        out.append(n - 1)
    return out


def parse_map(args, data):
    """Retourne la liste (profil source dans le fichier, profil cible 0..4)."""
    available = sorted(int(k) for k in data["profiles"])
    if args.map:
        pairs = []
        for item in ",".join(args.map).split(","):
            src, _, dst = item.partition(":")
            src, dst = int(src), int(dst or src)
            if src not in available:
                sys.exit(f"--map : le profil {src} n'existe pas dans le fichier ({available})")
            if not 1 <= dst <= PROFILE_NUM:
                sys.exit(f"--map : profil cible {dst} invalide")
            pairs.append((src, dst - 1))
        return pairs
    wanted = parse_profiles(args.profiles)
    return [(p + 1, p) for p in wanted if p + 1 in available]


def cmd_list(args):
    devs = find_devices()
    if not devs:
        print("Aucun clavier Ryos MK détecté.")
    for i, d in enumerate(devs):
        dev = Ryos(d["path"], d["product_id"])
        try:
            print(f"#{i}  {dev.model}  firmware {dev.info()['firmware']}  "
                  f"profil actif {dev.active_profile() + 1}\n    {d['path'].decode(errors='replace')}")
        finally:
            dev.close()


def cmd_info(args):
    dev = open_device(args)
    print(json.dumps({"model": dev.model, "product_id": f"0x{dev.pid:04x}", **dev.info(),
                      "active_profile": dev.active_profile() + 1}, indent=2))


def cmd_names(args):
    print("# Types d'action (champ 'type' des boutons)")
    print(", ".join(sorted(KEY_TYPE_NAMES.values())))
    print("\n# Touches (codes HID, disposition QWERTY US) — utilisables aussi comme 'type'")
    print(", ".join(HID_NAMES[c] for c in sorted(HID_NAMES)))
    print("\nToute valeur peut aussi s'écrire en hexadécimal : \"0x2c\".")
    print("Modificateurs de raccourci (SHORTCUT) : CTRL, SHIFT, ALT, WIN")
    print("Couches d'éclairage : " + ", ".join(LIGHT_LAYERS))


def cmd_dump(args):
    dev = open_device(args)
    data = read_all(dev, parse_profiles(args.profiles))
    out = args.output or f"ryos_{datetime.datetime.now():%Y%m%d_%H%M%S}.json"
    save_json(data, out)
    log(f"Configuration enregistrée dans {out}")


def cmd_diff(args):
    data = load_json(args.file)
    dev = open_device(args)
    total = 0
    for src, dst in parse_map(args, data):
        prof = data["profiles"][str(src)]
        try:
            ops = encode_profile(prof, dst, dev.is_pro)
        except ENCODE_ERRORS as e:
            sys.exit(f"Erreur dans le profil {src} du fichier : {e}")
        changed = [lab for lab, kind, arg, buf in ops
                   if read_for_op(dev, dst, kind, arg)[:compare_len(kind, buf)]
                   != buf[:compare_len(kind, buf)]]
        if not changed:
            print(f"Profil fichier {src} -> clavier {dst + 1} : identique")
            continue
        total += len(changed)
        print(f"Profil fichier {src} -> clavier {dst + 1} : {len(changed)} bloc(s) différent(s)")
        current = read_profile(dev, dst)
        for line in json_diff(prof, current)[:args.max_lines]:
            print("   ", line)
    sys.exit(1 if total else 0)


def cmd_restore(args):
    data = load_json(args.file)
    sections = set(args.sections.split(",")) if args.sections else None
    if sections and not sections <= set(SECTIONS):
        sys.exit(f"--sections : valeurs possibles {SECTIONS}")
    pairs = parse_map(args, data)
    if not pairs:
        sys.exit("Aucun profil à écrire.")

    # Encodage complet AVANT de toucher au clavier : une erreur dans le JSON
    # n'entraîne aucune écriture partielle.
    dev = open_device(args) if not args.offline else None
    is_pro = dev.is_pro if dev else True
    plan = []
    for src, dst in pairs:
        try:
            ops = encode_profile(data["profiles"][str(src)], dst, is_pro, sections)
        except ENCODE_ERRORS as e:
            sys.exit(f"Erreur dans le profil {src} du fichier : {e}")
        plan.append((src, dst, ops))
        log(f"Profil fichier {src} -> clavier {dst + 1} : {len(ops)} bloc(s) : "
            + ", ".join(o[0] for o in ops))
    if args.dry_run or dev is None:
        log("Mode --dry-run : rien n'a été écrit (le JSON est valide).")
        return

    if not args.no_backup:
        backup = f"ryos_backup_{datetime.datetime.now():%Y%m%d_%H%M%S}.json"
        log("Sauvegarde préalable du clavier cible...")
        save_json(read_all(dev, list(range(PROFILE_NUM))), backup)
        log(f"Sauvegarde : {backup}")

    errors = 0
    for src, dst, ops in plan:
        log(f"Écriture du profil {dst + 1}...")
        for label, kind, arg, buf in ops:
            dev.write(buf)
            if not args.no_verify:
                n = compare_len(kind, buf)
                back = read_for_op(dev, dst, kind, arg)[:n]
                if back != buf[:n]:
                    errors += 1
                    log(f"  ÉCHEC de vérification : {label}")
                    if args.verbose:
                        log(f"    écrit : {buf[:n].hex()}\n    relu  : {back.hex()}")
    if args.set_active and "active_profile" in data:
        dev.set_active_profile(int(data["active_profile"]) - 1)
        log(f"Profil actif : {data['active_profile']}")
    if errors:
        sys.exit(f"Terminé avec {errors} erreur(s) de vérification.")
    log("Terminé, toutes les écritures ont été vérifiées." if not args.no_verify else "Terminé.")


def cmd_selftest(args):
    """Lecture seule : vérifie que décodage puis ré-encodage redonne les octets lus."""
    dev = open_device(args)
    bad = 0
    for p in parse_profiles(args.profiles):
        prof = read_profile(dev, p)
        for label, kind, arg, buf in encode_profile(prof, p, dev.is_pro):
            n = compare_len(kind, buf)
            raw = read_for_op(dev, p, kind, arg)[:n]
            ok = raw == buf[:n]
            bad += not ok
            if not ok or args.verbose:
                log(f"  profil {p + 1} {label}: {'OK' if ok else 'DIFFÉRENT'}")
                if not ok:
                    diffs = [i for i in range(n) if raw[i] != buf[i]]
                    log(f"    octets différents : {diffs[:20]}")
        log(f"Profil {p + 1} : vérifié")
    # Même flux (stderr) que les messages de progression, pour garder l'ordre.
    log("Auto-test réussi : l'aller-retour JSON est sans perte." if not bad
        else f"Auto-test : {bad} bloc(s) non identique(s).")
    sys.exit(1 if bad else 0)


def cmd_profile(args):
    """Affiche ou change le profil actif : N (1..5), next, prev."""
    dev = open_device(args)
    current = dev.active_profile()
    target = (args.profile or "").strip().lower()
    if not target:
        print(current + 1)
        return
    if target in ("next", "suivant", "+"):
        new = (current + 1) % PROFILE_NUM
    elif target in ("prev", "previous", "precedent", "précédent", "-"):
        new = (current - 1) % PROFILE_NUM
    elif target.isdigit() and 1 <= int(target) <= PROFILE_NUM:
        new = int(target) - 1
    else:
        sys.exit(f"profil invalide {args.profile!r} : 1..{PROFILE_NUM}, next ou prev")
    if new != current:
        dev.set_active_profile(new)
    print(f"Profil actif : {current + 1} -> {dev.active_profile() + 1}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Sauvegarde/restauration JSON des claviers Roccat Ryos MK (Pro).")
    ap.add_argument("-d", "--device", type=int, default=0, help="numéro du clavier (voir 'list'), défaut 0")
    ap.add_argument("-v", "--verbose", action="store_true", help="affiche les échanges HID")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="liste les claviers détectés").set_defaults(func=cmd_list)
    sub.add_parser("info", help="firmware et profil actif").set_defaults(func=cmd_info)
    sub.add_parser("names", help="noms de touches et d'actions utilisables").set_defaults(func=cmd_names)

    s = sub.add_parser("dump", help="lit la configuration du clavier vers un JSON")
    s.add_argument("-o", "--output", help="fichier de sortie")
    s.add_argument("-p", "--profiles", help="profils à lire, ex. 1,3 (défaut : tous)")
    s.set_defaults(func=cmd_dump)

    for name, func, hlp in (("restore", cmd_restore, "écrit un JSON dans le clavier"),
                            ("diff", cmd_diff, "compare un JSON avec le clavier")):
        s = sub.add_parser(name, help=hlp)
        s.add_argument("file")
        s.add_argument("-p", "--profiles", help="profils du fichier à traiter, ex. 1,2")
        s.add_argument("-m", "--map", action="append",
                       help="SOURCE:CIBLE, ex. 3:1 (profil 3 du fichier -> profil 1 du clavier)")
        s.set_defaults(func=func)
        if name == "restore":
            s.add_argument("-n", "--dry-run", action="store_true", help="valide le JSON sans écrire")
            s.add_argument("--offline", action="store_true", help="avec --dry-run : sans clavier branché")
            s.add_argument("-s", "--sections", help="sous-ensemble : " + ",".join(SECTIONS))
            s.add_argument("--set-active", action="store_true", help="applique aussi le profil actif du fichier")
            s.add_argument("--no-backup", action="store_true", help="pas de sauvegarde préalable")
            s.add_argument("--no-verify", action="store_true", help="pas de relecture de contrôle")
        else:
            s.add_argument("--max-lines", type=int, default=60)

    s = sub.add_parser("selftest", help="(lecture seule) vérifie l'aller-retour clavier -> JSON -> octets")
    s.add_argument("-p", "--profiles")
    s.set_defaults(func=cmd_selftest)

    s = sub.add_parser("profile", aliases=["set-profile"],
                       help="affiche le profil actif, ou le change : 1..5, next, prev")
    s.add_argument("profile", nargs="?", help="1..5, next ou prev (vide : affiche le profil actif)")
    s.set_defaults(func=cmd_profile)

    args = ap.parse_args(argv)
    if getattr(args, "offline", False):
        args.dry_run = True
    try:
        args.func(args)
    except DeviceError as e:
        sys.exit(f"Erreur clavier : {e}")


if __name__ == "__main__":
    main()
