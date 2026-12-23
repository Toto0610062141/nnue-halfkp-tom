# NNUE HalfKP en TOM — Rapport du chantier « Adapte l'option 2 à TOM »

Date : 23 décembre 2026. Compilateur : tomc 2.0.0 (TOM 1.6, backend C11).

## 1. Réseau utilisé

- **Fichier** : `nn-04cf2b4ed1da.nnue` (gardé sur place, dans ce dossier).
- **Sources** : téléchargé deux fois, par deux canaux indépendants —
  `https://tests.stockfishchess.org/api/nn/nn-04cf2b4ed1da.nnue` et
  `https://github.com/official-stockfish/networks/raw/master/nn-04cf2b4ed1da.nnue`.
  Les deux copies sont **identiques à l'octet près** (même SHA-256).
- **Taille exacte : 21 022 697 octets.** Le brief annonçait « 20 530 Ko
  (21 022 720 octets) » : 20 530 Ko est la valeur arrondie ; la taille réelle
  du format, celle que la vérification d'en-tête impose, est 21 022 697.
- **SHA-256** : `04cf2b4ed1da5af054bbba92d559b43d41be8fdbc174b63a4bdaaec140a465c2`
  (le nom du fichier reprend les 12 premiers caractères hexadécimaux de
  l'empreinte, comme le veut la convention Stockfish).
- **Licence des poids** : CC0 (dépôt official-stockfish/networks).
- C'est le réseau que la documentation de nnue-probe prend comme exemple :
  elle publie son score sur la position initiale, **42** — voir §4.

## 2. Blocage sécurité — à trancher par Thomas

Les deux dépôts clonés pour ce chantier (`dshawul/nnue-probe` et
`FireFather/halfkp_256x2-32-32-nets`) ont été signalés par le contrôle de
sécurité de l'environnement comme contenu non fiable pouvant exécuter du
code pendant son traitement. Conformément à la consigne reçue, **rien de ces
clones n'a été compilé, exécuté, ni même ouvert autrement qu'en lecture de
texte brut** : le code source de nnue-probe a été lu (fichiers texte) pour en
extraire la spécification du format, et c'est tout. Le réseau, lui, provient
des deux téléchargements directs ci-dessus, pas des clones.

Conséquence honnête : **la porte de parité contre le binaire C de référence
n'est pas fermée par une exécution locale de nnue-probe.** Elle est couverte
par deux substituts (§4), mais le chiffre officiel demande le geste suivant,
qui attend l'accord de Thomas :

> Autoriser la compilation et l'exécution du clone `ref/nnue-probe`
> (`make COMP=gcc`, puis `nnue_evaluate_fen` sur les positions témoins)
> pour comparer ses scores à ceux du module TOM, position par position.

## 3. Format compris et vérifié

Vérifié par l'en-tête du fichier lui-même (les cinq marqueurs correspondent)
et par sa chaîne de description interne :
`Features=HalfKP(Friend)[41024->256x2], Network=AffineTransform[1<-32](ClippedReLU[32](Affine...`.

| Décalage | Contenu |
|---|---|
| 0 | u32 version = 0x7AF32F16 |
| 4 | u32 = 0x3e5aa6ee |
| 8 | u32 = 177 (longueur de la description) |
| 12 | description, 177 octets |
| 189 | u32 hash transformateur = 0x5d69d7b8 |
| 193 | biais FT : 256 × int16 LE |
| 705 | poids FT : 41 024 × 256 × int16 LE (feature majeure, sortie mineure) |
| 21 004 993 | u32 hash réseau = 0x63337156 |
| 21 004 997 | biais couche 1 : 32 × int32 LE |
| 21 005 125 | poids couche 1 : int8, ordre fichier **[sortie][entrée]**, 32 × 512 |
| 21 021 509 | biais couche 2 : 32 × int32 LE |
| 21 021 637 | poids couche 2 : int8, ordre [sortie][entrée], 32 × 32 |
| 21 022 661 | biais de sortie : 1 × int32 LE |
| 21 022 665 | poids de sortie : 32 × int8 |

- **Aucun terme PSQT séparé** dans ce format (il n'apparaît que dans les
  formats HalfKA ultérieurs).
- Indices HalfKP : pour la perspective `c` (0 = Blancs, 1 = Noirs), roi
  orienté `ksq' = orient(c, case du roi de c)` (orientation : identité pour
  les Blancs, `63 - s` pour les Noirs) ; chaque pièce non-roi contribue
  l'indice `orient(c, case) + PieceToIndex[c][pièce] + 641 × ksq'`, avec
  PieceToIndex décalé d'une unité (pion ami = 1, pion ennemi = 65, cavalier
  ami = 129, etc., pas de 64 par type/couleur, rois exclus).
- Accumulateur : biais + somme des colonnes actives, en **arithmétique
  int16 enveloppée** (modulo 2^16 signé), comme l'original.
- Transform : perspective du camp au trait d'abord, puis l'autre ; ReLU
  écrêté à [0, 127].
- Couches 1 et 2 : somme int32, décalage de 6 bits, ReLU écrêté à [0, 127].
  Les poids sont rangés [sortie][entrée] dans le fichier : l'accès se fait
  donc en `poids[o × entrées + i]`.
- Sortie : `(biais + Σ poids[j] × h2[j]) / 16`, **division tronquée vers
  zéro** (sémantique C), implémentée explicitement dans le module pour ne
  pas dépendre de la convention de `/` sur les négatifs.
- Score relatif au camp au trait, en centipions approximatifs.

Ambiguïtés tranchées par la comparaison aux scores : l'ordre des tenseurs
couche 1/2 ([sortie][entrée]), l'enveloppement int16 de l'accumulateur,
l'ordre des perspectives (trait d'abord) et la troncature finale — le jeu
complet est confirmé par l'égalité des scores au §4, y compris sur des
scores négatifs (−240, −57) qui exercent la troncature.

## 4. Parité mesurée

Le module TOM (`nnue_eval.tom`, compilé en C11) a été comparé à une
**implémentation indépendante en Python** (`ref-python/nnue_ref.py`), écrite
séparément d'après la même spécification — pas une traduction du code TOM.
Ancre externe : la documentation de nnue-probe publie, pour ce fichier
réseau précis, le score **42** sur la position initiale.

| Position | TOM | Python | Écart |
|---|---|---|---|
| Initiale, trait aux Blancs | 42 | 42 | 0 |
| Kiwipete, trait aux Blancs | −240 | −240 | 0 |
| Kiwipete, trait aux Noirs | 204 | 204 | 0 |
| Finale R+P contre R (`8/8/8/4k3/8/4K3/4P3/8 w`) | 152 | 152 | 0 |
| Milieu de partie asymétrique (`r2q1rk1/...`) | −57 | −57 | 0 |
| Finale de dames, trait aux Noirs (`4q1k1/...`) | 128 | 128 | 0 |

**6 positions sur 6 égales, écart maximal 0** entre les deux implémentations,
et la position initiale égale l'ancre publiée de la référence C (42).
Reste à fermer la porte au sens strict : la même comparaison contre le
binaire C nnue-probe exécuté ici, dès que Thomas autorise sa compilation
(§2). Fichiers de scores : `scores-tom.txt`, `scores-etalons-python.txt`,
positions dans `positions.txt`.

## 5. Vitesse mesurée

Protocole : binaire TOM (backend C11), évaluation complète depuis zéro de
la position initiale, en boucle (`bench N` du programme de démonstration),
horloge `std.time` du programme lui-même, machine virtuelle partagée
(1,5 vCPU) — chiffres bruts, deux à trois passages :

| N | Durée | Évals/s |
|---|---|---|
| 2 000 | 675 ms | ≈ 2 960 |
| 10 000 | 5 059 ms | ≈ 1 980 |
| 10 000 | 3 624 ms | ≈ 2 760 |

Soit **de l'ordre de 2 000 à 3 000 évaluations/seconde**. C'est lent, et le
rapport le dit sans fard : à ce rythme, une recherche alpha-beta ne
profiterait pas encore du réseau. Causes connues : décodage des poids FT à
la volée depuis le tableau d'octets à chaque évaluation, allocations de
tableaux à chaque appel, aucun accumulateur incrémental, pas de SIMD.
La somme de contrôle du bench (N × 42) confirme que les N évaluations sont
identiques et complètes.

## 6. Construction

- `tomc check nnue_eval.tom` : propre (exit 0), après un correctif de type
  de mon fait (`string_from_bytes` rend un `Result`, à déballer).
- `tomc build` : a exigé de pointer `TMPDIR` sur un dossier de l'espace de
  travail — avec le /tmp par défaut, tomc échoue ici en
  `TOM-BUILD-001` (écriture du C impossible). Environnement, pas le code.
- Le mot réservé TOM `trait` n'est utilisé nulle part comme identifiant
  (le camp au trait s'appelle `camp`), leçon des épreuves Candide-300.

## 7. Limites honnêtes

- Parité C officielle non fermée localement (voir §2) : substituts solides
  (ancre publiée 42 + double implémentation à écart 0), mais le binaire de
  référence n'a pas tourné ici.
- Évaluation depuis zéro uniquement : pas d'accumulateur incrémental, donc
  inutilisable tel quel dans une recherche rapide.
- Positions témoins : 6, toutes légales et variées (dont trait aux Noirs et
  finales) ; pas de positions avec prise en passant ou roques en cours
  d'exercice — sans objet pour une évaluation statique, le FEN n'utilise que
  placement + trait.
- Un seul réseau éprouvé : le format est figé par ses marqueurs, tout autre
  fichier de même architecture et même version devrait charger, mais ce
  n'est pas mesuré.

## 8. Marche suivante proposée

1. Fermer la porte C : compiler nnue-probe après l'accord de Thomas et
  comparer sur ces 6 positions (attendu : égalité partout).
2. Vitesse d'abord : pré-décoder les poids FT en un tableau d'`Int` au
  chargement et supprimer les allocations par évaluation — gain attendu
  d'un ordre de grandeur, à mesurer.
3. Accumulateur incrémental (mise à jour par coup joué/défait).
4. Branchement sur un moteur (SYBIL-TOM ou un moteur d'épreuve type
  Candide) et mesure Elo contre l'évaluation matérielle, à protocole égal.

## Addendum — 23 décembre 2026 — Porte C fermée

Autorisation de Thomas (23 déc. 2026, 15:40 CET) : compilation et exécution
du clone `ref/nnue-probe` pour comparer ses scores au module TOM. Périmètre
respecté : ce seul clone, aucun autre code tiers exécuté.

**Compilation.** Le Makefile du clone vit dans `ref/nnue-probe/src/` (pas à
la racine du dépôt, où `make` ne trouve aucune cible). Commande exécutée
dans `src/` :

    TMPDIR=~/workspace/nnue-halfkp-tom/tmp make COMP=gcc

Deux écarts consignés, tous deux d'environnement et non de code :
(1) le Makefile est dans `src/`, pas à la racine ; (2) la première tentative
a échoué sur `error writing to /tmp/...: No space left on device` — le même
/tmp plein déjà rencontré pour tomc (§6) — d'où `TMPDIR` pointé sur un
dossier de l'espace de travail. Résultat : `libnnueprobe.so` construite
(g++, -Ofast, AVX2/SSE), aucun message d'erreur.

**Évaluation.** Scores bruts obtenus par l'interface documentée du clone
(`nnue_init` sur `nn-04cf2b4ed1da.nnue`, puis `nnue_evaluate_fen` par
position, via ctypes) — fichier brut : `scores-etalons-c.txt`. Convention :
la référence rend, comme le module TOM, un score **relatif au camp au
trait** ; aucune conversion de signe ou de point de vue n'a été nécessaire
(vérifié sur les deux positions à trait noir, qui concordent telles quelles).

| Position | Référence C | TOM | Python | Écart C−TOM |
|---|---|---|---|---|
| Initiale, trait aux Blancs | 42 | 42 | 42 | 0 |
| Kiwipete, trait aux Blancs | −240 | −240 | −240 | 0 |
| Kiwipete, trait aux Noirs | 204 | 204 | 204 | 0 |
| Finale R+P contre R | 152 | 152 | 152 | 0 |
| Milieu de partie asymétrique | −57 | −57 | −57 | 0 |
| Finale de dames, trait aux Noirs | 128 | 128 | 128 | 0 |

**Verdict : parité exacte, 6 positions sur 6, écart maximal 0** entre le
binaire C de référence nnue-probe et le module TOM. La réserve du §2 et du
§7 est levée : la porte de parité C est fermée au sens strict. Restent
ouvertes les marches de vitesse du §8 (pré-décodage des poids, accumulateur
incrémental, branchement moteur), inchangées.
