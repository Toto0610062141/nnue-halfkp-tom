#!/usr/bin/env python3
"""Implementation independante (Python) de l'inference NNUE HalfKP 256x2-32-32,
ecrite d'apres la specification du format .nnue (en-tete, ordre des tenseurs,
quantifications) telle qu'elle ressort de la lecture du code de reference.
Sert d'implementation croisee : la parite officielle reste a confirmer contre
le binaire C nnue-probe (compilation non autorisee a ce stade).

Format du fichier (21 022 697 octets, little-endian) :
  0    u32  version 0x7AF32F16
  4    u32  hash 0x3e5aa6ee
  8    u32  longueur description = 177
  12   description (177 octets)
  189  u32  hash transformateur 0x5d69d7b8
  193  biais FT : 256 x int16
  705  poids FT : 41024 x 256 x int16   (feature majeure, sortie mineure)
  21004993 u32 hash reseau 0x63337156
  21004997 biais couche1 : 32 x int32
  21005125 poids couche1 : int8, ordre [sortie][entree], 32 x 512
  21021509 biais couche2 : 32 x int32
  21021637 poids couche2 : int8, ordre [sortie][entree], 32 x 32
  21022661 biais sortie : 1 x int32
  21022665 poids sortie : 32 x int8
Pas de terme PSQT dans ce format.
"""
import struct
import sys
from array import array

SIZE = 21022697
FT_IN = 41024  # 64 * 641
HALF = 256

# PieceToIndex[perspective][code piece] ; codes : K=1,Q=2,R=3,B=4,N=5,P=6,
# k=7,q=8,r=9,b=10,n=11,p=12
P2I = [
    {2: 513, 3: 385, 4: 257, 5: 129, 6: 1, 8: 577, 9: 449, 10: 321, 11: 193, 12: 65},
    {2: 577, 3: 449, 4: 321, 5: 193, 6: 65, 8: 513, 9: 385, 10: 257, 11: 129, 12: 1},
]
PIECE_CODE = {'K': 1, 'Q': 2, 'R': 3, 'B': 4, 'N': 5, 'P': 6,
              'k': 7, 'q': 8, 'r': 9, 'b': 10, 'n': 11, 'p': 12}


class Net:
    def __init__(self, path):
        d = open(path, 'rb').read()
        assert len(d) == SIZE, f"taille {len(d)} != {SIZE}"
        assert struct.unpack_from('<I', d, 0)[0] == 0x7AF32F16
        assert struct.unpack_from('<I', d, 4)[0] == 0x3E5AA6EE
        assert struct.unpack_from('<I', d, 8)[0] == 177
        assert struct.unpack_from('<I', d, 189)[0] == 0x5D69D7B8
        assert struct.unpack_from('<I', d, 21004993)[0] == 0x63337156
        self.ft_bias = array('h')
        self.ft_bias.frombytes(d[193:193 + 512])
        self.ft_w = array('h')
        self.ft_w.frombytes(d[705:705 + FT_IN * HALF * 2])
        self.h1_bias = struct.unpack_from('<32i', d, 21004997)
        self.h1_w = array('b')
        self.h1_w.frombytes(d[21005125:21005125 + 32 * 512])
        self.h2_bias = struct.unpack_from('<32i', d, 21021509)
        self.h2_w = array('b')
        self.h2_w.frombytes(d[21021637:21021637 + 32 * 32])
        self.out_bias = struct.unpack_from('<i', d, 21022661)[0]
        self.out_w = array('b')
        self.out_w.frombytes(d[21022665:21022665 + 32])


def parse_fen(fen):
    """Retourne (player, pieces, squares) au format de la reference :
    pieces[0]=roi blanc, pieces[1]=roi noir, puis les autres pieces dans
    l'ordre de balayage rang 8 -> rang 1, fichier a -> h. Cases a1=0..h8=63."""
    parts = fen.split()
    rows = parts[0].split('/')
    player = 0 if len(parts) < 2 or parts[1] == 'w' else 1
    kings = [None, None]
    rest = []
    for ri, row in enumerate(rows):
        rank = 7 - ri
        f = 0
        for ch in row:
            if ch.isdigit():
                f += int(ch)
            else:
                sq = rank * 8 + f
                pc = PIECE_CODE[ch]
                if pc == 1:
                    kings[0] = (pc, sq)
                elif pc == 7:
                    kings[1] = (pc, sq)
                else:
                    rest.append((pc, sq))
                f += 1
    plist = [kings[0], kings[1]] + rest
    return player, [p for p, _ in plist], [s for _, s in plist]


def wrap16(x):
    return ((x + 32768) % 65536) - 32768


def clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def orient(c, s):
    return s if c == 0 else s ^ 0x3F


def evaluate(net, fen):
    player, pieces, squares = parse_fen(fen)
    ksq = [squares[0], squares[1]]
    # accumulateurs des deux perspectives, arithmetique int16 (enveloppement)
    acc = []
    for c in range(2):
        a = list(net.ft_bias)
        ko = orient(c, ksq[c])
        base_ksq = 641 * ko
        row = P2I[c]
        for i in range(2, len(pieces)):
            idx = orient(c, squares[i]) + row[pieces[i]] + base_ksq
            off = idx * HALF
            w = net.ft_w
            for j in range(HALF):
                a[j] += w[off + j]
        acc.append([wrap16(x) for x in a])
    # transform : perspective du trait d'abord, ReLU ecrêté [0,127]
    inp = [0] * 512
    for p in range(2):
        persp = player if p == 0 else 1 - player
        off = HALF * p
        a = acc[persp]
        for j in range(HALF):
            inp[off + j] = clamp(a[j], 0, 127)
    # couche 1 : 512 -> 32, decalage >>6 puis ReLU ecrêté
    h1 = [0] * 32
    for o in range(32):
        t = net.h1_bias[o]
        wo = o * 512
        w = net.h1_w
        for i in range(512):
            if inp[i]:
                t += inp[i] * w[wo + i]
        h1[o] = clamp(t >> 6, 0, 127)
    # couche 2 : 32 -> 32
    h2 = [0] * 32
    for o in range(32):
        t = net.h2_bias[o]
        wo = o * 32
        w = net.h2_w
        for i in range(32):
            if h1[i]:
                t += h1[i] * w[wo + i]
        h2[o] = clamp(t >> 6, 0, 127)
    # sortie : somme / 16, division C (troncature vers zero)
    s = net.out_bias + sum(net.out_w[j] * h2[j] for j in range(32))
    return s // 16 if s >= 0 else -((-s) // 16)


POSITIONS = [
    "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R b KQkq - 0 1",
    "8/8/8/4k3/8/4K3/4P3/8 w - - 0 1",
    "r2q1rk1/pp1bppbp/2np1np1/8/3NP3/2N1BP2/PPP3PP/R2QKB1R w KQ - 0 1",
    "4q1k1/5p1p/6p1/8/8/6Q1/5P1P/6K1 b - - 0 1",
]

if __name__ == '__main__':
    net = Net(sys.argv[1] if len(sys.argv) > 1 else 'nn-04cf2b4ed1da.nnue')
    fens = POSITIONS
    if len(sys.argv) > 2:
        fens = sys.argv[2:]
    for fen in fens:
        print(f"{evaluate(net, fen)}\t{fen}")
