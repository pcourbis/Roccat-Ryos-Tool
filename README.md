# Roccat Ryos MK Tool

*Sauvegarde, édition et restauration des profils des claviers Roccat Ryos MK,
MK Glow et MK Pro sous forme de fichiers JSON, sans le logiciel Roccat Swarm.*

(c) P. Courbis 2026 — Licence GPL v2 ou ultérieure (voir [LICENSE](LICENSE))

## Sommaire

- [Présentation](#présentation)
- [Installation](#installation)
- [Démarrage rapide](#démarrage-rapide)
- [Référence des commandes](#référence-des-commandes)
- [Format du fichier JSON](#format-du-fichier-json)
- [Recettes](#recettes)
- [Sécurité des écritures](#sécurité-des-écritures)
- [Problèmes connus et limites](#problèmes-connus-et-limites)
- [Dépannage](#dépannage)
- [Fonctionnement interne](#fonctionnement-interne)
- [Historique](#historique)
- [Crédits](#crédits)

## Présentation

Le Ryos MK Pro stocke dans sa mémoire interne 5 profils complets (affectation
des touches, macros, éclairage par touche...). Roccat ne fournit plus de
logiciel maintenu pour ces claviers ; cet outil permet de :

- **lire** la configuration complète du clavier vers un fichier JSON lisible ;
- **éditer** ce fichier à la main (remappage de touches, raccourcis, macros,
  éclairage) ;
- **réinjecter** le fichier dans le même clavier ou dans **un autre clavier**
  (cloner un clavier, restaurer après une réinitialisation, partager un profil) ;
- **comparer** un fichier avec le contenu d'un clavier ;
- **changer de profil actif** depuis la ligne de commande.

Modèles pris en charge :

| Modèle | ID USB | Remarque |
|---|---|---|
| Ryos MK | `1E7D:3138` | sans éclairage par touche |
| Ryos MK Glow | `1E7D:31CE` | sans éclairage par touche |
| Ryos MK Pro | `1E7D:3232` | testé (firmware 1.26) |

Les Ryos MK FX et Ryos TKL utilisent un protocole différent et ne sont **pas**
pris en charge.

Systèmes : Windows (testé), Linux et macOS via `hidapi` (non testés).

## Installation

Prérequis : Python 3.8 ou plus récent.

```
git clone https://github.com/pcourbis/Roccat-Ryos-Tool.git
cd Roccat-Ryos-Tool
py -m pip install -r requirements.txt      # Windows
python3 -m pip install -r requirements.txt # Linux / macOS
```

Sous Windows, aucun pilote n'est nécessaire. Sous Linux, l'accès aux
périphériques hidraw demande en général une règle udev, par exemple
`/etc/udev/rules.d/90-roccat-ryos.rules` :

```
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1e7d", ATTRS{idProduct}=="3138|31ce|3232", MODE="0660", TAG+="uaccess"
```

**Fermez Roccat Swarm** (et tout autre logiciel Roccat) avant d'utiliser
l'outil : il dialogue lui aussi avec le clavier et les échanges se mélangeraient.

Dans la suite, `py` désigne l'interpréteur Python (`python3` sous Linux/macOS).

## Démarrage rapide

```
py ryos_tool.py list                       # le clavier est-il détecté ?
py ryos_tool.py dump -o mon_clavier.json   # sauvegarde des 5 profils
# ... édition de mon_clavier.json ...
py ryos_tool.py restore mon_clavier.json --dry-run   # validation sans écriture
py ryos_tool.py restore mon_clavier.json             # écriture + vérification
```

## Référence des commandes

Syntaxe générale :

```
py ryos_tool.py [-d N] [-v] COMMANDE [options]
```

Options globales (à placer **avant** la commande) :

| Option | Effet |
|---|---|
| `-d N`, `--device N` | clavier n° N tel qu'affiché par `list` (défaut 0) |
| `-v`, `--verbose` | affiche les rapports HID échangés |

### `list`

Liste les claviers détectés avec leur numéro, firmware, profil actif et chemin
HID.

```
#0  Ryos MK Pro  firmware 1.26  profil actif 1
    \\?\HID#VID_1E7D&PID_3232&MI_01&Col05#...
```

### `info`

Affiche en JSON le modèle, la version du firmware et le profil actif.

### `dump`

Lit la configuration et l'enregistre en JSON.

| Option | Effet |
|---|---|
| `-o FICHIER` | fichier de sortie (défaut `ryos_AAAAMMJJ_HHMMSS.json`) |
| `-p 1,3` | ne lit que ces profils (défaut : tous) |

La lecture complète prend une dizaine de secondes.

### `restore`

Écrit un fichier JSON dans le clavier.

| Option | Effet |
|---|---|
| `-p 1,2` | n'écrit que ces profils du fichier (dans les mêmes emplacements) |
| `-m SRC:DST` | écrit le profil SRC du fichier dans le profil DST du clavier ; répétable ou séparé par des virgules (`-m 3:1,4:2`) |
| `-s SECTIONS` | n'écrit que certaines sections (voir ci-dessous) |
| `-n`, `--dry-run` | encode et valide le fichier sans rien écrire |
| `--offline` | comme `--dry-run`, sans clavier branché |
| `--set-active` | applique aussi le profil actif mémorisé dans le fichier |
| `--no-backup` | pas de sauvegarde préalable du clavier |
| `--no-verify` | pas de relecture de contrôle après écriture |

Sections utilisables avec `-s` : `keys_primary`, `keys_macro`,
`keys_function`, `keys_extra`, `keys_thumbster`, `keys_easyzone`, `key_mask`,
`light`, `macros`, `light_macro`, `stored_lights`.

Code de retour : 0 si tout est écrit et vérifié, 1 sinon.

### `diff`

Compare un fichier avec le clavier (lecture seule) et liste les différences
champ par champ. Accepte `-p`, `-m` et `--max-lines N` (défaut 60). Code de
retour : 0 si identique, 1 s'il y a des différences.

```
Profil fichier 1 -> clavier 1 : 1 bloc(s) différent(s)
    .keys_primary.CAPSLOCK: fichier="LEFTCTRL"  clavier="CAPSLOCK"
```

### `profile` (alias `set-profile`)

| Exemple | Effet |
|---|---|
| `py ryos_tool.py profile` | affiche le numéro du profil actif |
| `py ryos_tool.py profile 3` | active le profil 3 |
| `py ryos_tool.py profile next` | profil suivant (5 → 1) |
| `py ryos_tool.py profile prev` | profil précédent (1 → 5) |

Le changement est immédiat (touches et éclairage).

### `names`

Liste tous les noms de touches et d'actions acceptés dans le JSON.

### `selftest`

Lecture seule : lit chaque bloc, le convertit en JSON, le ré-encode et vérifie
que l'on retrouve exactement les octets lus. Utile pour valider l'outil sur un
nouveau firmware ou un autre modèle.

## Format du fichier JSON

### Structure générale

```json
{
  "_format": "roccat-ryos-mk-config",
  "_version": 1,
  "device": {"model": "Ryos MK Pro", "product_id": "0x3232", "firmware": "1.26", ...},
  "active_profile": 1,
  "dumped_at": "2026-12-12T10:07:34",
  "profiles": {
    "1": { ...profil... },
    ...
    "5": { ...profil... }
  }
}
```

- `device` et `dumped_at` sont informatifs et ignorés à la restauration.
- Toute clé commençant par `_` est ignorée : on peut s'en servir pour des
  commentaires (`"_note": "profil jeux"`).
- Un fichier peut ne contenir que certains profils, et un profil que certaines
  sections : seules les sections présentes sont écrites.

### Noms de touches

Les touches sont désignées par leur **usage HID USB, en disposition QWERTY US**,
quel que soit le marquage du clavier. Sur un clavier AZERTY :

| Touche marquée | Nom HID | | Touche marquée | Nom HID |
|---|---|---|---|---|
| A | `Q` | | ² | `GRAVE` |
| Z | `W` | | ) | `MINUS` |
| Q | `A` | | ^ | `LEFTBRACE` |
| M | `SEMICOLON` | | $ | `RIGHTBRACE` |
| W | `Z` | | ù | `APOSTROPHE` |
| , | `M` | | * | `NONUS_HASH` |
| ; | `COMMA` | | < | `NONUS_BACKSLASH` |
| : | `DOT` | | ! | `SLASH` |

Autres noms : `ESC`, `F1`…`F24`, `ENTER`, `BACKSPACE`, `TAB`, `SPACE`,
`CAPSLOCK`, `LEFTCTRL`, `LEFTSHIFT`, `LEFTALT`, `LEFTWIN`, `RIGHTCTRL`,
`RIGHTSHIFT`, `RIGHTALT`, `RIGHTWIN`, `APPLICATION`, `INSERT`, `DELETE`, `HOME`,
`END`, `PAGEUP`, `PAGEDOWN`, `UP`, `DOWN`, `LEFT`, `RIGHT`, `PRINTSCREEN`,
`SCROLLLOCK`, `PAUSE`, `NUMLOCK`, `KP_0`…`KP_9`, `KP_DOT`, `KP_ENTER`,
`KP_PLUS`, `KP_MINUS`, `KP_ASTERISK`, `KP_SLASH`… Touches Roccat : `M1`…`M5`,
`T1`…`T3` (Thumbster, sous la barre d'espace), `FN`.

Toute valeur peut aussi s'écrire en hexadécimal : `"0x2c"`. La liste complète
s'obtient avec `py ryos_tool.py names`. La casse est indifférente.

### Sections d'un profil

| Section | Contenu |
|---|---|
| `keys_primary` | code envoyé par chaque touche physique (remappage) |
| `keys_function` | F1–F12, PRINTSCREEN, SCROLLLOCK, PAUSE : couches `normal` et `easyshift` |
| `keys_macro` | M1–M5 : couches `normal` et `easyshift` |
| `keys_thumbster` | T1–T3 : couches `normal` et `easyshift` |
| `keys_easyzone` | fonction des touches principales quand Easy-Shift est maintenu |
| `keys_extra` | rôle de Verr. Maj et de FN |
| `key_mask` | touches désactivables en mode jeu |
| `light` | luminosité, veille, mode d'éclairage |
| `light_macro` | (MK Pro) macro d'éclairage de veille, si `dimness_type` vaut `macro` |
| `stored_lights` | (MK Pro) éclairage par touche, modes `manual` et `automatic` |

#### `keys_primary` : remappage

Pour chacune des 120 touches : `"touche physique": "code envoyé"`. Par défaut
chaque touche envoie son propre code.

```json
"keys_primary": {
  "CAPSLOCK": "LEFTCTRL",
  "LEFTCTRL": "CAPSLOCK",
  ...
}
```

Une touche absente du fichier reprend sa valeur d'usine.

#### Boutons programmables

`keys_function`, `keys_macro`, `keys_thumbster` et `keys_easyzone` contiennent
des **boutons**. Un bouton est un objet dont le champ `type` vaut soit une
action, soit un nom de touche (le bouton envoie alors cette touche) :

```json
{"type": "VOLUME_UP"}
{"type": "A"}
{"type": "SHORTCUT", "modifiers": ["CTRL", "SHIFT"], "key": "ESC"}
{"type": "DISABLED"}
```

Actions disponibles :

| Catégorie | Actions |
|---|---|
| Désactivation | `DISABLED` |
| Raccourci | `SHORTCUT` (+ `modifiers` parmi `CTRL`, `SHIFT`, `ALT`, `WIN`, et `key`) |
| Macro | `MACRO` (+ objet `macro`, voir plus bas), `MACRO_PLAY_PAUSE`, `RECORD` |
| Profils | `PROFILE_UP`, `PROFILE_DOWN`, `PROFILE_CYCLE`, `PROFILE_1` … `PROFILE_5` |
| Multimédia | `MEDIA_PLAY_PAUSE`, `MEDIA_STOP`, `MEDIA_NEXT_TRACK`, `MEDIA_PREV_TRACK`, `MEDIA_OPEN_PLAYER`, `VOLUME_UP`, `VOLUME_DOWN`, `VOLUME_MUTE` |
| Applications | `APP_EMAIL`, `APP_CALCULATOR`, `APP_MY_COMPUTER`, `APP_BROWSER` |
| Web | `WWW_SEARCH`, `WWW_HOME`, `WWW_BACK`, `WWW_FORWARD`, `WWW_STOP`, `WWW_REFRESH`, `WWW_FAVORITES` |
| Système | `SYSTEM_SHUTDOWN`, `SYSTEM_SLEEP`, `SYSTEM_WAKE` |
| Clavier | `EASYSHIFT`, `FN`, `LIGHT` (F11/F12 avec FN), `STANDARD_SHIFT_1`…`5`, `STANDARD_CTRL_1`…`5` |
| Logiciel Roccat | `QUICKLAUNCH`, `TIMER`, `TIMER_STOP`, `LED_MACRO`, `OPEN_DRIVER`, `TALK_*` |

Les actions de la dernière ligne n'ont d'effet que si le logiciel Roccat
tourne : le clavier se contente de le prévenir.

Exemple, M1 en normal = Ctrl+C, M1 avec Easy-Shift = Ctrl+V :

```json
"keys_macro": {
  "normal":    {"M1": {"type": "SHORTCUT", "modifiers": ["CTRL"], "key": "C"}, ...},
  "easyshift": {"M1": {"type": "SHORTCUT", "modifiers": ["CTRL"], "key": "V"}, ...}
}
```

Les sections à boutons doivent contenir **toutes** leurs touches (c'est le cas
d'un fichier issu de `dump`).

#### Macros

Une macro est attachée au bouton de type `MACRO` :

```json
"M3": {
  "type": "MACRO",
  "macro": {
    "macroset_name": "Bureautique",
    "macro_name": "Signature",
    "loop": 1,
    "keystrokes": [
      ["LEFTSHIFT", "press", 0], ["B", "press", 20], ["B", "release", 20],
      ["LEFTSHIFT", "release", 0], ["O", "press", 20], ["O", "release", 20]
    ]
  }
}
```

- `keystrokes` : liste de `[touche, "press" | "release", délai en ms après l'action]`,
  480 actions au maximum ;
- `loop` : nombre de répétitions ;
- noms : 23 caractères maximum ; s'ils ne peuvent pas être représentés en
  texte, ils apparaissent sous la forme `"hex:..."` ;
- `default_action`, `unknown1`, `unknown2` : à recopier tels quels.

Les macros peuvent être placées sur M1–M5, T1–T3 (couches normal et
easyshift) et sur toutes les touches de `keys_easyzone`.

#### `keys_extra`

```json
"keys_extra": {"capslock": "CAPSLOCK", "fn": "FN", "unused": 0}
```

`capslock` vaut `EASYSHIFT` si Verr. Maj sert de touche Easy-Shift, `CAPSLOCK`
sinon.

#### `key_mask`

```json
"key_mask": {"TAB": true, "CAPSLOCK": true, "LEFTWIN": true, "RIGHTWIN": true, "APPLICATION": true, "LEFTSHIFT": true}
```

`false` désactive la touche (pratique en jeu pour neutraliser la touche Windows).

#### `light`

| Champ | Valeurs |
|---|---|
| `brightness` | 0 à 5 |
| `dimness` | luminosité en veille |
| `timeout_minutes` | délai avant la veille |
| `illumination_mode` | `manual` ou `automatic` : choisit quel jeu de `stored_lights` est actif |
| `macro_exec_feedback` | `true` : les touches clignotent pendant l'exécution d'une macro |
| `dimness_type` | `value`, `starlit_sky`, `macro`, `fall_asleep` |
| `unknown1`…`unknown5` | à recopier tels quels |

#### `stored_lights` (MK Pro)

Deux jeux, `manual` et `automatic`, contenant chacun 11 couches : `NORMAL`,
`LEFT_SHIFT`, `RIGHT_SHIFT`, `LEFT_CTRL`, `RIGHT_CTRL`, `LEFT_ALT`,
`RIGHT_ALT`, `LEFT_WIN`, `RIGHT_WIN`, `EASY_SHIFT`, `FN`. Une couche s'affiche
tant que la touche correspondante est maintenue.

```json
"NORMAL": {
  "effect": "off",
  "fade_delay": 1,
  "on": ["ESC", "F1", "W", "A", "S", "D"],
  "blink": []
}
```

- `effect` : `off`, `fade` (extinction progressive) ou `ripple` (onde) ;
- `fade_delay` : durée en secondes ;
- `on` : touches allumées ; `blink` : touches clignotantes (seulement si
  `effect` vaut `off`) ;
- les touches Thumbster s'appellent `T1`, `T2`, `T3` ;
- `raw_values` n'apparaît que si le clavier contient des valeurs inattendues.

## Recettes

### Cloner un clavier sur un autre

Les deux claviers branchés en même temps :

```
py ryos_tool.py list
py ryos_tool.py -d 0 dump -o source.json
py ryos_tool.py -d 1 restore source.json --set-active
```

Avec un seul port disponible : `dump`, changer de clavier, `restore`.

### Copier un seul profil

```
py ryos_tool.py restore source.json -m 2:4     # profil 2 du fichier -> profil 4
```

### Ne transférer que l'éclairage

```
py ryos_tool.py restore source.json -s light,stored_lights,light_macro
```

### Échanger Verr. Maj et Ctrl gauche dans tous les profils

Dans chaque profil du JSON :

```json
"CAPSLOCK": "LEFTCTRL",
"LEFTCTRL": "CAPSLOCK",
```

et `"keys_extra": {"capslock": "CAPSLOCK", ...}` pour qu'Easy-Shift ne soit plus
sur Verr. Maj. Puis `restore` avec `--dry-run` pour vérifier, et sans pour
écrire.

### Changer de profil avec un raccourci Windows

Créer un raccourci vers :

```
C:\...\pythonw.exe C:\...\ryos_tool.py profile next
```

puis lui attribuer une combinaison de touches dans ses propriétés.

### Revenir en arrière

Chaque `restore` sauvegarde d'abord le clavier dans
`ryos_backup_AAAAMMJJ_HHMMSS.json` :

```
py ryos_tool.py restore ryos_backup_20261212_100830.json
```

## Sécurité des écritures

- **Validation complète avant écriture** : le fichier est entièrement encodé
  avant le premier échange. Une erreur (touche inconnue, champ manquant, valeur
  hors limites) arrête tout sans rien écrire, avec un message qui donne
  l'emplacement de l'erreur.
- **Sauvegarde préalable** du clavier cible (désactivable avec `--no-backup`).
- **Vérification** : chaque bloc écrit est relu et comparé octet par octet.
- **Sommes de contrôle** calculées automatiquement : on n'a jamais à les gérer.
- Seule la configuration est modifiée : le firmware n'est jamais touché.

## Problèmes connus et limites

- Ne sont **pas stockés dans le clavier**, donc ni lus ni copiés : noms des
  profils, chemins des programmes de `QUICKLAUNCH`, minuteurs (`TIMER`), sons
  et effets Talk-FX. Ces actions n'ont d'effet qu'avec le logiciel Roccat.
- Le clavier n'a pas de numéro de série USB : avec deux claviers identiques
  branchés, le numéro `-d` dépend de l'ordre d'énumération. Vérifiez avec
  `list` (profil actif, chemin) avant d'écrire.
- Vers un Ryos MK ou MK Glow, `stored_lights` et `light_macro` sont ignorés.
- La signification de certains octets (`unknown*`) n'est pas connue ; ils sont
  conservés tels quels.
- Testé uniquement sous Windows 11 avec un Ryos MK Pro (firmware 1.26). Les
  lectures/écritures de macros sur le matériel n'ont pas encore été testées
  (le clavier de test n'en contenait pas) ; le codage a été testé hors ligne.

## Dépannage

| Symptôme | Cause probable / solution |
|---|---|
| `Le module 'hid' est absent` | `py -m pip install hidapi` |
| `Aucun clavier Roccat Ryos MK détecté` | clavier non branché, ou Roccat Swarm ouvert ; sous Linux, droits hidraw (règle udev) |
| `le clavier a répondu : statut invalide` | requête refusée par le firmware ; relancer avec `-v` et ouvrir un ticket avec la sortie |
| `ÉCHEC de vérification` | relancer la commande ; si le problème persiste, `-v` montre les octets écrits et relus |
| `touches inconnues [...]` | faute de frappe dans un nom de touche : voir `names` |
| `touche manquante` | une section à boutons doit contenir toutes ses touches |

Pour les rapports de bug, joignez la sortie de `py ryos_tool.py -v selftest -p 1`.

## Fonctionnement interne

Le détail du protocole HID (rapports, séquences de sélection, structures,
sommes de contrôle) est décrit dans [docs/PROTOCOLE.md](docs/PROTOCOLE.md).

Organisation du code :

| Fichier | Rôle |
|---|---|
| `ryos_tool.py` | accès au clavier (hidapi), lecture/écriture des profils, commandes |
| `ryos_codec.py` | conversion octets ⇄ JSON de chaque bloc, sommes de contrôle |
| `ryos_tables.py` | noms des touches et des actions, positions physiques |

## Historique

- **1.0** (décembre 2026) : première version. Lecture/écriture de toutes les
  données stockées dans le clavier, `diff`, `selftest`, changement de profil
  (`profile N|next|prev`), sauvegarde et vérification automatiques.

## Crédits

Le protocole provient du projet [roccat-tools](https://sourceforge.net/projects/roccat/)
de Stefan Achatz (GPL v2) et du pilote Linux `hid-roccat-ryos`. Les tables de
valeurs par défaut en sont reprises, d'où la licence GPL v2 ou ultérieure de
ce projet.

Roccat et Ryos sont des marques de leurs propriétaires respectifs ; ce projet
n'est ni affilié à Roccat ni soutenu par Roccat.
