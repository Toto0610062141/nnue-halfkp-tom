# nnue-halfkp-tom — Évaluation NNUE HalfKP en TOM

Un module d'évaluation NNUE **HalfKP 256x2-32-32** écrit en **TOM 1.6**
(compilé par **tomc 2.0.0**), qui charge un fichier `.nnue` prêt à l'emploi
de l'ère Stockfish 12 et évalue des positions d'échecs en arithmétique
entière exacte.

Le module a été écrit d'après la spécification du format (en-tête, ordre
des tenseurs, quantifications, indices HalfKP relatifs au roi), pas par
traduction d'un code existant.

## Contenu du dépôt

| Fichier | Rôle |
|---|---|
| `nnue_eval.tom` | Le module TOM et son programme de démonstration |
| `nn-04cf2b4ed1da.nnue` | Le réseau de poids (voir provenance plus bas) |
| `positions.txt` | Les 6 positions témoins de la porte de parité |
| `scores-tom.txt` | Scores rendus par le module TOM |
| `scores-etalons-c.txt` | Scores rendus par l'étalon C (nnue-probe) |
| `scores-etalons-python.txt` | Scores rendus par l'implémentation Python indépendante |
| `nnue_ref.py` | Implémentation Python indépendante, écrite séparément d'après la même spécification (contrôle croisé) |
| `RAPPORT.md` | Le rapport complet du chantier : format, mesures, limites |

## Compiler et lancer

Prérequis : le compilateur **tomc 2.0.0** (langage TOM 1.6).

```sh
tomc build nnue_eval.tom -o nnue_eval
./nnue_eval < positions.txt
```

Le programme lit, sur l'entrée standard, une position par ligne au format
FEN et affiche son score (en centipions approximatifs, relatif au camp au
trait). La ligne `bench N` évalue N fois la position initiale et affiche le
temps écoulé et le débit. Le fichier réseau est cherché sous le nom
`nn-04cf2b4ed1da.nnue` dans le dossier courant : lancez le programme depuis
la racine du dépôt.

Contrôle croisé en Python (aucune dépendance hors bibliothèque standard) :

```sh
python3 nnue_ref.py
```

## Porte de parité — prouvée

Les scores du module TOM ont été comparés à ceux du binaire C de référence
**nnue-probe** de Daniel Shawul, compilé et exécuté localement pour cette
vérification (son code n'est **pas** inclus dans ce dépôt ; il a servi
d'étalon local seulement) :
<https://github.com/dshawul/nnue-probe>

| Position | Score (C, TOM et Python) |
|---|---|
| Initiale, trait aux Blancs | 42 |
| Kiwipete, trait aux Blancs | −240 |
| Kiwipete, trait aux Noirs | 204 |
| Finale roi+pion contre roi | 152 |
| Milieu de partie asymétrique | −57 |
| Finale de dames, trait aux Noirs | 128 |

**6 positions sur 6 égales, écart maximal 0.**

## Provenance et licence du réseau

Le fichier `nn-04cf2b4ed1da.nnue` (21 022 697 octets, SHA-256
`04cf2b4ed1da5af054bbba92d559b43d41be8fdbc174b63a4bdaaec140a465c2`)
provient du dépôt officiel des réseaux de Stockfish,
<https://github.com/official-stockfish/networks>, où il est publié sous
licence **CC0** (domaine public). Il a été entraîné sur des données du
projet Leela Chess Zero, publiées sous licence ODbL.

## Vitesse mesurée et limites

Évaluation complète depuis zéro, backend C11, machine virtuelle partagée :
**de l'ordre de 2 000 à 3 000 évaluations par seconde**. C'est lent, et
c'est dit tel quel : les poids sont décodés à la volée à chaque évaluation
et il n'y a **pas d'accumulateur incrémental**. Les marches suivantes sont
décrites dans `RAPPORT.md` (pré-décodage des poids, accumulateur
incrémental, branchement sur un moteur).

## Droits

Code TOM et Python de ce dépôt : **© Thomas — tous droits réservés**.
Le fichier réseau `.nnue` reste sous sa licence d'origine, **CC0**.
