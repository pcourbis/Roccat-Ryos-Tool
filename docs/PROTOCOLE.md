# Protocole HID du Roccat Ryos MK / MK Glow / MK Pro

Ce document décrit le protocole utilisé par `ryos_tool`. Il vient de
roccat-tools (`ryosmk/libroccatryosmk`, `libroccat/roccat_control.c`) et du
pilote Linux `drivers/hid/hid-roccat-ryos.c`, et a été vérifié sur un
Ryos MK Pro (firmware 1.26).

## Sommaire

- [Interfaces USB](#interfaces-usb)
- [Rapports feature](#rapports-feature)
- [Dialogue : sélection, lecture, écriture](#dialogue--sélection-lecture-écriture)
- [Somme de contrôle](#somme-de-contrôle)
- [Structures](#structures)
- [Index de macros](#index-de-macros)
- [Ordre des opérations](#ordre-des-opérations)

## Interfaces USB

Vendor ID `0x1E7D` ; Product ID `0x3138` (MK), `0x31CE` (MK Glow), `0x3232` (MK Pro).

Le clavier est un périphérique composite :

| Interface | Collections HID | Rôle |
|---|---|---|
| MI_00 | clavier (usage page 0x01, usage 0x06) | frappes |
| MI_01 | consommateur (0x0C), système (0x01/0x80), 0x0A, **0x0B**, souris (0x01/0x02) | touches spéciales, événements, configuration |

Sous Windows, chaque collection est un périphérique distinct. Les rapports de
configuration ne répondent que sur la collection d'**usage page 0x0B** de
MI_01. `ryos_tool` la trouve en envoyant le rapport `0x0F` (info) à chaque
collection. Sous Linux, le pilote noyau passe par l'interface 0.

## Rapports feature

| ID | Nom | Taille | Sens | Requête de sélection |
|---|---|---|---|---|
| 0x03 | special (événements) | 5 | entrée (interrupt) | – |
| 0x04 | control | 3 | lecture/écriture | – |
| 0x05 | profile (profil actif) | 3 | lecture/écriture | – |
| 0x06 | keys_primary | 0x7D (125) | lecture/écriture | 0xA0 |
| 0x07 | keys_function | 0x5F (95) | lecture/écriture | 0xA1 |
| 0x08 | keys_macro | 0x23 (35) | lecture/écriture | 0xA2 |
| 0x09 | keys_thumbster | 0x17 (23) | lecture/écriture | 0xA3 |
| 0x0A | keys_extra | 0x08 | lecture/écriture | 0xB2 (*) |
| 0x0B | keys_easyzone | 0x126 (294) | lecture/écriture | 0xA5 |
| 0x0C | key_mask | 0x06 | lecture/écriture | 0xB0 |
| 0x0D | light | 0x10 (16) | lecture/écriture | 0xB1 |
| 0x0E | macro | 0x7D2 (2002) | lecture/écriture | index de macro (0x00–0x6F) |
| 0x0F | info | 0x08 | lecture | – |
| 0x11 | reset | 3 | écriture | – |
| 0x13 | light_control | 8 | écriture | – |
| 0x16 | talk | 0x10 | écriture | – |
| 0x17 | stored_lights | 0x566 (1382) | lecture/écriture | 0xC0 auto / 0xD0 manuel |
| 0x18 | custom_lights | 0x14 | écriture | – |
| 0x19 | light_macro | 0x7D2 | lecture/écriture | 0xE0 (*) |
| 0x1B/0x1C | mise à jour du firmware | – | – | non utilisé |

(*) le firmware peut répondre « invalide » à la sélection alors que la lecture
qui suit fonctionne ; comme roccat-tools, on ignore ce statut pour ces deux
requêtes.

`ryos_tool` n'utilise ni `reset`, ni les rapports d'éclairage temps réel
(0x13, 0x18), ni la mise à jour du firmware.

## Dialogue : sélection, lecture, écriture

### Rapport control (0x04)

```
octet 0 : 0x04
octet 1 : valeur  (en écriture : index de profil 0..4 ; en lecture : statut)
octet 2 : requête (voir tableau ci-dessus)
```

Statuts lus dans l'octet 1 :

| Valeur | Sens |
|---|---|
| 0 | erreur critique |
| 1 | OK |
| 2 | invalide |
| 3 | occupé : relire plus tard |
| 4 | erreur critique (Ryos MK) |

### Attente de fin d'opération (check_write)

1. attendre 150 ms ;
2. lire le rapport 0x04 ;
3. statut 1 : terminé ; statut 3 : attendre 10 ms, puis 20 ms, 30 ms… et
   recommencer ; autre statut : erreur.

### Lecture d'un bloc d'un profil

```
SET_FEATURE  04 <profil> <requête>
check_write
GET_FEATURE  <id du rapport>, <taille>
```

### Écriture d'un bloc

```
SET_FEATURE  <rapport complet : id, taille, profil, données, somme de contrôle>
check_write
```

Le profil cible se trouve **dans** le rapport : aucune sélection préalable.

### Profil actif

- lecture : `GET_FEATURE 05` → `05 03 <profil>` ;
- écriture : `SET_FEATURE 05 03 <profil>` puis check_write.

### Info

`GET_FEATURE 0F` → `0F 08 <firmware> <dfu> <led_fw> ...`. La version du
firmware vaut `firmware / 100` (0x7E = 126 → 1.26).

## Somme de contrôle

Somme sur 16 bits (modulo 65536) de tous les octets qui précèdent la somme,
identifiant de rapport compris, stockée en little-endian :

```python
checksum = sum(buf[:-2]) & 0xFFFF
```

Pour les macros, la somme couvre les `80 + 4 × count` premiers octets et se
place juste après la dernière action ; le reste du rapport est à zéro.

## Structures

Tous les entiers sur 16 bits sont en little-endian.

### En-tête

Rapports de 255 octets ou moins :

```
0 : id   1 : taille (8 bits)   2 : profil (0..4)
```

Rapports plus grands (`keys_easyzone`, `macro`, `stored_lights`,
`light_macro`) :

```
0 : id   1-2 : taille (16 bits)   3 : profil
```

### Bouton (RoccatButton, 3 octets)

```
0 : type      action (RyosKeyType) ou code HID à envoyer
1 : modifier  pour SHORTCUT : bit0 Ctrl, bit1 Shift, bit2 Alt, bit3 Win
2 : key       pour SHORTCUT : code HID
```

Types (RyosKeyType) : `0x00` désactivé, `0x81–0x83` système, `0x8C`,
`0xA3` éclairage, `0xA7` enregistrement, `0xB0–0xB7` profils, `0xB8`
raccourci, `0xB9` quicklaunch, `0xBA` lecture/pause macro, `0xBC–0xBD`
minuteur, `0xBE` macro, `0xBF` macro LED, `0xC0–0xD2` applications / web /
multimédia, `0xD3–0xDC` standard shift/ctrl, `0xDD` ouvrir le pilote, `0xF1`
FN, `0xF5–0xFB` Talk, `0xFF` Easy-Shift. Toute autre valeur est un code
d'usage HID clavier.

### keys_primary (0x06, 125 octets)

```
0-2   en-tête
3-122 120 codes HID, un par position physique
123-124 somme de contrôle
```

Les positions sont décrites par la table d'usine (`PRIMARY_DEFAULT` dans
`ryos_tables.py`) : position 0 = M1, 1 = Échap, 2 = F1, 3 = F3, ... Pseudo-codes
Roccat : `0xAA–0xAE` M1–M5, `0xF1` FN.

### keys_function (0x07, 95 octets)

En-tête, puis 30 boutons : index 0–14 = F1…F12, Impr. écran, Arrêt défil.,
Pause en couche normale ; index 15–29 = les mêmes en couche Easy-Shift. Somme
de contrôle.

### keys_macro (0x08, 35 octets) / keys_thumbster (0x09, 23 octets)

En-tête, puis 10 boutons (M1–M5 normal, M1–M5 Easy-Shift) ou 6 boutons (T1–T3
normal, T1–T3 Easy-Shift). Somme de contrôle.

### keys_easyzone (0x0B, 294 octets)

En-tête de 4 octets, puis 96 boutons (fonction Easy-Shift des touches
principales, dans l'ordre de `EASYZONE_POSITIONS`), puis la somme de contrôle.
Par défaut, chaque bouton a pour type le code HID de sa touche.

### keys_extra (0x0A, 8 octets)

```
3 : capslock (type : 0xFF Easy-Shift ou 0x39 Verr. Maj)
4 : fn (0xF1)
5 : inutilisé
6-7 : somme de contrôle
```

### key_mask (0x0C, 6 octets)

```
3 : masque  bit0 Tab, bit1 Verr. Maj, bit2 Win gauche, bit3 Win droite,
            bit4 Menu, bit5 Shift gauche   (valeur d'usine 0x3F)
4-5 : somme de contrôle
```

### light (0x0D, 16 octets)

```
3 brightness (0-5)   4 dimness   5 timeout (minutes)   6-9 inconnus
10 illumination_mode (0 auto, 1 manuel)   11 macro_exec_feedback
12 dimness_type (0 valeur, 1 ciel étoilé, 2 macro, 3 endormissement)
13 inconnu   14-15 somme de contrôle
```

### macro (0x0E) / light_macro (0x19), 2002 octets

```
0      id
1-2    taille utile = 80 + 4×count + 2
3      profil
4      index du bouton (0 pour light_macro)
5      loop
6      default_action
7-13   inconnus
14-37  nom du jeu de macros (24 octets, terminé par NUL)
38-53  inconnus
54-77  nom de la macro (24 octets)
78-79  count (≤ 480)
80-…   count × {code HID (1), action (1 : 1 appui, 2 relâchement), délai ms (2)}
…      somme de contrôle (2), puis zéros jusqu'à 2002
```

Le rapport est toujours envoyé avec 2002 octets. En écriture de light_macro,
roccat-tools met à zéro le nom du jeu et `loop`.

### stored_lights (0x17, 1382 octets, MK Pro)

```
0-3      en-tête (taille 16 bits)
4        illumination_mode (forcé à 0 pour automatique, 1 pour manuel en écriture)
5-…      11 couches × 125 octets :
           0 effect (0 aucun, 1 fondu, 2 onde)
           1 fade_delay (secondes)
           2-124 123 octets, un par touche (positions keys_primary + T1, T2, T3) :
                 bit0 allumée, bit1 clignotante
1380-1381 somme de contrôle
```

Ordre des couches : normale, Shift G, Shift D, Ctrl G, Ctrl D, Alt G, Alt D,
Win G, Win D, Easy-Shift, FN.

## Index de macros

| Index | Bouton |
|---|---|
| 0x00–0x04 | M1–M5 (normal) |
| 0x05–0x09 | M1–M5 (Easy-Shift) |
| 0x0A–0x0C | T1–T3 (normal) |
| 0x0D–0x0F | T1–T3 (Easy-Shift) |
| 0x10–0x6F | `keys_easyzone[index − 0x10]` |

Une macro n'est lue ou écrite que si le bouton correspondant est de type
`0xBE` (MACRO).

## Ordre des opérations

Ordre de roccat-tools, repris par `ryos_tool` en lecture comme en écriture :

1. keys_primary
2. keys_macro, puis les macros de M1–M5
3. keys_function
4. keys_extra
5. keys_thumbster, puis les macros de T1–T3
6. keys_easyzone, puis ses macros
7. key_mask
8. light
9. (MK Pro) light_macro si `dimness_type` = 2, stored_lights manuel, puis
   automatique
