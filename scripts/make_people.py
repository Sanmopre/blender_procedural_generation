"""Makes the people of the streets out of MakeHuman's base mesh (CC0) and writes them to assets/people/.

    git clone --depth 1 https://github.com/makehumancommunity/makehuman
    python scripts/make_people.py makehuman/makehuman/data

The result is in the repository, so this only has to run again to change the people. Every person is the base mesh with a
few of its morphs (age, build, height), a pose, and clothes grown out of the base mesh's own helper surfaces:

  people.npz          <id>_<lod>_{v,f,m,uv}: vertices (metres, standing on z = 0, facing +y), triangles, part of every
                      triangle (index into PARTS) and one uv per corner; <id>_info: json with the pose and the default colours
  skin_<n>.jpg        painted skins; the uv layout is the one of the base mesh
"""

import json, math, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'assets' / 'people'
PARTS = ['skin', 'hair', 'top', 'bottom', 'shoe', 'sole', 'bag', 'gadget', 'inner']
TRIS = {
    0: dict(face=2000, skin=1500, hair=520, top=1500, bottom=1100, shoe=420, sole=120, bag=500, gadget=120, inner=250),
    1: dict(face=330, skin=260, hair=110, top=330, bottom=240, shoe=80, sole=30, bag=110, gadget=12, inner=50),
    2: dict(face=36, skin=50, hair=26, top=70, bottom=56, shoe=20, sole=0, bag=20, gadget=0, inner=0),
}
ARM = ('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal')

# directions in the frame of the person: x to the left hand, y up, z ahead. l / r: thigh, shin, upper arm, forearm, hand
STAND = dict(
    l=[(0.06, -1, 0.02), (0.03, -1, -0.03), (0.20, -1, -0.02), (0.10, -1, 0.22), (0.0, -1, 0.15)],
    r=[(-0.10, -1, 0.05), (-0.05, -1, -0.05), (-0.20, -1, -0.02), (-0.10, -1, 0.22), (0.0, -1, 0.15)],
)
POSES = {
    'stand': STAND,
    'relaxed': dict(
        l=[(0.04, -1, -0.02), (0.02, -1, -0.05), (0.17, -1, 0.02), (0.04, -1, 0.32), (-0.05, -1, 0.25)],
        r=[(-0.22, -1, 0.16), (-0.12, -1, -0.14), (-0.30, -1, -0.22), (0.62, -0.72, 0.50), (0.8, -0.5, 0.3)],
        lean=(-0.03, 0),
        look=(0.25, 0),
    ),
    'walk1': dict(
        l=[(0.02, -1, 0.42), (0.02, -1, 0.10), (0.17, -1, -0.34), (0.10, -1, 0.05), (0.0, -1, 0.1)],
        r=[(-0.02, -1, -0.24), (-0.02, -0.86, -0.62), (-0.17, -1, 0.26), (-0.02, -0.9, 0.55), (0.1, -0.9, 0.5)],
        foot=(0.22, -0.75),
        lean=(0, 0.04),
    ),
    'walk2': dict(
        l=[(0.02, -1, -0.16), (0.02, -0.80, -0.66), (0.17, -1, 0.20), (0.02, -0.9, 0.50), (0.0, -0.9, 0.4)],
        r=[(-0.02, -1, 0.32), (-0.02, -1, -0.02), (-0.17, -1, -0.28), (-0.10, -1, 0.06), (0.0, -1, 0.1)],
        foot=(-0.60, 0.12),
        lean=(0, 0.03),
    ),
    'talk': dict(
        l=[(0.10, -1, 0.04), (0.05, -1, -0.05), (0.22, -1, 0.16), (-0.12, -0.10, 1), (-0.2, 0.15, 1)],
        r=[(-0.10, -1, 0.02), (-0.05, -1, -0.04), (-0.24, -1, 0.05), (0.25, -0.55, 0.9), (0.3, -0.2, 1)],
        look=(-0.2, 0.03),
    ),
    'phone': dict(
        l=[(0.12, -1, 0.05), (0.04, -1, -0.08), (0.16, -1, 0.22), (-0.42, 0.10, 1), (-0.45, 0.35, 0.8)],
        r=[(-0.06, -1, -0.02), (-0.03, -1, -0.03), (-0.20, -1, -0.04), (-0.08, -1, 0.28), (0.0, -1, 0.2)],
        look=(0.1, -0.42),
    ),
    'call': dict(
        l=[(0.05, -1, 0.0), (0.03, -1, -0.05), (0.18, -1, 0.0), (0.05, -1, 0.22), (0.0, -1, 0.15)],
        r=[(-0.20, -1, 0.14), (-0.10, -1, -0.14), (-0.42, -1, 0.42), (0.30, 1, -0.02), (0.25, 1, -0.1)],
        look=(-0.1, 0.02),
    ),
    'sit': dict(
        l=[(0.16, -0.06, 1), (0.05, -1, 0.10), (0.22, -1, 0.16), (-0.25, 0.48, 1), (-0.2, -0.05, 1)],
        r=[(-0.20, -0.06, 1), (-0.08, -1, -0.12), (-0.22, -1, 0.10), (0.18, 0.44, 1), (0.1, -0.05, 1)],
        lean=(0, 0.05),
        look=(0.25, 0),
        sit=1,
    ),
    'sit_rest': dict(
        l=[(0.14, -0.06, 1), (0.05, -1, 0.14), (0.22, -1, 0.22), (-0.30, -0.50, 1), (-0.4, -0.3, 1)],
        r=[(-0.16, -0.06, 1), (-0.08, -1, 0.02), (-0.22, -1, 0.18), (0.30, -0.46, 1), (0.4, -0.3, 1)],
        lean=(0, -0.06),
        look=(-0.25, 0),
        sit=1,
    ),
    'sit_cross': dict(
        l=[(0.05, 0.12, 1), (-0.55, -0.85, 0.35), (0.20, -1, 0.10), (-0.30, 0.46, 1), (-0.3, -0.05, 1)],
        r=[(-0.10, -0.10, 1), (-0.05, -1, 0.02), (-0.25, -1, 0.32), (0.20, 0.35, 1), (0.1, 0.3, 1)],
        lean=(0, -0.12),
        look=(-0.3, 0.02),
        sit=1,
    ),
}

# morph weights are 0..1; weight: -1 thin .. 1 heavy; wear: see clothes(); colours index the palettes of blender/people_kits.py
PEOPLE = [
    dict(
        id='man_walk',
        sex='male',
        age=0.0,
        race='caucasian',
        weight=0.0,
        tall=0.45,
        pose='walk1',
        hair='short',
        wear='shirt jeans sneakers',
        skin=0,
        seed=1,
    ),
    dict(
        id='woman_walk',
        sex='female',
        age=0.0,
        race='caucasian',
        weight=-0.2,
        tall=0.60,
        pose='walk2',
        hair='long',
        wear='tee jeans sneakers handbag',
        skin=1,
        seed=2,
    ),
    dict(
        id='man_jacket',
        sex='male',
        age=0.35,
        race='caucasian',
        weight=0.35,
        tall=0.40,
        pose='walk2',
        hair='short',
        wear='jacket trousers shoes',
        skin=2,
        seed=3,
    ),
    dict(
        id='woman_dress',
        sex='female',
        age=0.1,
        race='caucasian',
        weight=0.0,
        tall=0.60,
        pose='walk1',
        hair='bun',
        wear='dress sandals handbag',
        skin=1,
        seed=4,
    ),
    dict(
        id='old_man',
        sex='male',
        age=1.0,
        race='caucasian',
        weight=0.3,
        tall=0.1,
        pose='stand',
        hair='cap',
        wear='cardigan trousers shoes cane',
        skin=3,
        seed=5,
    ),
    dict(
        id='old_woman',
        sex='female',
        age=1.0,
        race='caucasian',
        weight=0.45,
        tall=0.30,
        pose='walk2',
        hair='bun',
        wear='cardigan skirt shoes shopping',
        skin=4,
        seed=6,
    ),
    dict(
        id='student',
        sex='male',
        age=0.0,
        race='african',
        weight=-0.2,
        tall=0.5,
        pose='walk1',
        hair='crop',
        wear='hoodie jeans sneakers backpack',
        skin=5,
        seed=7,
    ),
    dict(
        id='woman_phone',
        sex='female',
        age=0.0,
        race='asian',
        weight=-0.3,
        tall=0.65,
        pose='phone',
        hair='long',
        wear='jacket slim sneakers phone',
        skin=6,
        seed=8,
    ),
    dict(
        id='man_talk',
        sex='male',
        age=0.2,
        race='caucasian',
        weight=0.1,
        tall=0.4,
        pose='talk',
        hair='short',
        wear='shirt trousers shoes',
        skin=0,
        seed=9,
    ),
    dict(
        id='woman_talk',
        sex='female',
        age=0.3,
        race='caucasian',
        weight=0.25,
        tall=0.55,
        pose='relaxed',
        hair='bob',
        wear='tee skirt sandals',
        skin=1,
        seed=10,
    ),
    dict(
        id='man_call',
        sex='male',
        age=0.25,
        race='caucasian',
        weight=0.2,
        tall=0.45,
        pose='call',
        hair='short',
        wear='suit trousers shoes phone',
        skin=2,
        seed=11,
    ),
    dict(
        id='tourist',
        sex='male',
        age=0.15,
        race='caucasian',
        weight=0.3,
        tall=0.5,
        pose='relaxed',
        hair='short',
        wear='tee shorts sneakers backpack',
        skin=0,
        seed=12,
    ),
    dict(
        id='boy',
        sex='male',
        child=1.0,
        age=0,
        race='caucasian',
        weight=0.0,
        tall=0.4,
        pose='walk2',
        hair='short',
        wear='tee shorts sneakers',
        skin=7,
        seed=13,
    ),
    dict(
        id='girl',
        sex='female',
        child=1.0,
        age=0,
        race='caucasian',
        weight=0.0,
        tall=0.35,
        pose='stand',
        hair='long',
        wear='dress sneakers',
        skin=7,
        seed=14,
    ),
    dict(
        id='sit_man',
        sex='male',
        age=0.3,
        race='caucasian',
        weight=0.3,
        tall=0.4,
        pose='sit',
        hair='short',
        wear='shirt jeans shoes',
        skin=2,
        seed=15,
    ),
    dict(
        id='sit_woman',
        sex='female',
        age=0.1,
        race='caucasian',
        weight=0.0,
        tall=0.55,
        pose='sit_cross',
        hair='long',
        wear='tee slim sandals cup',
        skin=1,
        seed=16,
    ),
    dict(
        id='sit_old',
        sex='male',
        age=1.0,
        race='caucasian',
        weight=0.2,
        tall=0.2,
        pose='sit_rest',
        hair='cap',
        wear='cardigan trousers shoes',
        skin=3,
        seed=17,
    ),
    dict(
        id='sit_friend',
        sex='female',
        age=0.0,
        race='african',
        weight=0.1,
        tall=0.60,
        pose='sit_rest',
        hair='bob',
        wear='shirt jeans sneakers',
        skin=5,
        seed=18,
    ),
]
SKINS = [
    dict(c=(214, 164, 134), male=1, stubble=0.35),
    dict(c=(222, 172, 144), male=0),
    dict(c=(196, 144, 114), male=1, stubble=0.8),
    dict(c=(204, 150, 122), male=1, old=1, stubble=0.2),
    dict(c=(218, 168, 142), male=0, old=1),
    dict(c=(104, 68, 48), male=1, stubble=0.3),
    dict(c=(224, 178, 142), male=0),
    dict(c=(228, 178, 150), male=0, child=1),
]


# ---------------------------------------------------------------- the base mesh
HAIRLINE = (
    [0, 25, 50, 68, 84, 100, 116, 140, 180],
    [21, 23, 21, 6, -12, 6, -4, -34, -34],
)  # azimuth from the face, elevation (degrees)
HEAD = np.array([0, 7.45, 0.25])


class Base:
    def __init__(self, data):
        """reads the body of MakeHuman: points, faces, groups, bones"""
        self.data = data
        v, vt, F, g = [], [], defaultdict(list), None
        for l in (data / '3dobjs/base.obj').read_text().splitlines():
            p = l.split()
            if not p:
                continue
            if p[0] == 'v':
                v.append([float(a) for a in p[1:4]])
            elif p[0] == 'vt':
                vt.append([float(a) for a in p[1:3]])
            elif p[0] == 'g':
                g = p[1]
            elif p[0] == 'f':
                F[g].append([[int(b) - 1 for b in a.split('/')[:2]] for a in p[1:]])
        self.v, self.vt = np.array(v), np.array(vt)
        self.F = {
            k: (np.array([[c[0] for c in f] for f in q]), np.array([[c[1] for c in f] for f in q]))
            for k, q in F.items()
            if not k.startswith('joint') and len({len(f) for f in q}) == 1
        }
        sk = json.loads((data / 'rigs/default.mhskel').read_text())
        self.bones, self.joints = sk['bones'], sk['joints']
        self.order = []

        def walk(p):
            for k, b in self.bones.items():
                if b['parent'] == p:
                    self.order.append(k)
                    walk(k)

        walk(None)
        W = json.loads((data / 'rigs/default_weights.mhw').read_text())['weights']
        self.w = np.zeros((len(v), len(self.order)), np.float32)
        for i, b in enumerate(self.order):
            for vi, x in W.get(b, []):
                self.w[vi, i] = x
        self.w /= np.maximum(self.w.sum(1, keepdims=True), 1e-6)

        def is_(names):
            return self.w[:, [i for i, b in enumerate(self.order) if b.startswith(names)]].sum(1)

        self.arm, self.head = (
            is_(ARM),
            is_(
                (
                    'head',
                    'neck02',
                    'neck03',
                    'jaw',
                    'tongue',
                    'eye',
                    'oculi',
                    'oris',
                    'levator',
                    'risorius',
                    'special',
                    'temporalis',
                    'orbicularis',
                )
            ),
        )
        J = {k: self.v[i].mean(0) for k, i in self.joints.items()}
        self.J = J
        S, E, H = J['upperarm01.L____head'], J['lowerarm01.L____head'], J['wrist.L____head']
        p = self.v * [1, 1, 1]
        p[:, 0] = np.abs(p[:, 0])
        a = ((p - S) @ (E - S)) / ((E - S) @ (E - S))
        b = ((p - E) @ (H - E)) / ((H - E) @ (H - E))
        self.at = np.where(b > 0, 1 + b, np.minimum(a, 1))  # 0 shoulder, 1 elbow, 2 wrist

    def target(self, name):
        d = np.zeros_like(self.v)
        for l in (self.data / 'targets' / (name + '.target')).read_text().splitlines():
            if l.strip() and l[0] != '#':
                i, x, y, z = l.split()
                d[int(i)] += (float(x), float(y), float(z))
        return d

    def shape(self, p):
        """the points of the body for this sex, age, weight and height"""
        v = self.v.copy()
        s = p['sex']
        ages = [('child', p.get('child', 0)), ('old', p['age'])]
        ages.append(('young', 1 - sum(w for _, w in ages)))
        q = p['weight']
        W = [('maxweight' if q > 0 else 'minweight', abs(q)), ('averageweight', 1 - abs(q))]
        t = p['tall'] * 2 - 1
        T = 'maxheight' if t > 0 else 'minheight'
        for a, k in ages:
            if k <= 0:
                continue
            v += k * self.target(f'macrodetails/{p["race"]}-{s}-{a}')
            for w, j in W:
                if j > 0:
                    v += k * j * self.target(f'macrodetails/universal-{s}-{a}-averagemuscle-{w}')
                    v += k * j * abs(t) * 0.5 * self.target(f'macrodetails/height/{s}-{a}-averagemuscle-{w}-{T}')
        return v


# ---------------------------------------------------------------- small mesh maths
def rot_between(a, b):
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    c = a @ b
    x = np.cross(a, b)
    s = np.linalg.norm(x)
    if s < 1e-7:
        return np.eye(3)
    K = np.array([[0, -x[2], x[1]], [x[2], 0, -x[0]], [-x[1], x[0], 0]])
    return np.eye(3) + K + K @ K * ((1 - c) / (s * s))


def euler(rx=0, ry=0, rz=0):
    c, s = math.cos, math.sin
    X = np.array([[1, 0, 0], [0, c(rx), -s(rx)], [0, s(rx), c(rx)]])
    Y = np.array([[c(ry), 0, s(ry)], [0, 1, 0], [-s(ry), 0, c(ry)]])
    Z = np.array([[c(rz), -s(rz), 0], [s(rz), c(rz), 0], [0, 0, 1]])
    return Y @ X @ Z


def normals(v, f):
    n = np.zeros_like(v)
    q = np.cross(v[f[:, 2]] - v[f[:, 0]], v[f[:, -1]] - v[f[:, 1]])
    for k in range(f.shape[1]):
        np.add.at(n, f[:, k], q)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def smooth(v, f, n, keep=None, amount=0.5):
    """moves every vertex towards the mean of its neighbours, n times"""
    e = np.concatenate([np.stack([f[:, k], f[:, (k + 1) % f.shape[1]]], 1) for k in range(f.shape[1])])
    e = np.unique(np.sort(e, 1), axis=0)
    c = np.bincount(e.ravel(), minlength=len(v)).astype(float)
    v = v.copy()
    for _ in range(n):
        s = np.zeros_like(v)
        np.add.at(s, e[:, 0], v[e[:, 1]])
        np.add.at(s, e[:, 1], v[e[:, 0]])
        m = v + amount * (s / np.maximum(c, 1)[:, None] - v)
        m[c == 0] = v[c == 0]
        if keep is not None:
            m[keep] = v[keep]
        v = m
    return v


def noise3(p, seed, f):
    """cheap smooth noise: a sum of waves in random directions"""
    r = np.random.default_rng(seed)
    o = 0
    for _ in range(7):
        d = r.normal(size=3)
        d /= np.linalg.norm(d)
        o = o + np.sin(p @ d * f * r.uniform(0.7, 1.4) + r.uniform(0, 6.3))
    return o / 3.2


# ---------------------------------------------------------------- one person
class Person:
    def __init__(self, base, spec):
        self.b, self.p = base, spec
        self.v = base.shape(spec)
        self.kid = spec.get('child', 0)
        self.parts = defaultdict(list)  # part -> [(v, f, uv per corner or None)]
        self.pose()
        self.wear = spec['wear'].split()
        self.body()
        self.hair()
        self.clothes()
        self.things()

    def pose(self):
        """turns the bones into the pose"""
        b, P = self.b, POSES[self.p['pose']]
        J = {k: self.v[i].mean(0) for k, i in b.joints.items()}
        aim = {}
        for s, S in (('l', '.L'), ('r', '.R')):
            for names, d in zip(
                (
                    ('upperleg01', 'upperleg02'),
                    ('lowerleg01', 'lowerleg02'),
                    ('upperarm01', 'upperarm02'),
                    ('lowerarm01', 'lowerarm02'),
                    ('wrist',),
                ),
                P[s],
            ):
                for _i, n in enumerate(names):
                    aim[n + S] = (np.array(d, float), 1.0)
        old = self.p['age']
        lean, look, foot = P.get('lean', (0, 0)), P.get('look', (0, 0)), P.get('foot', (0, 0))
        fwd = lean[1] + 0.10 * old
        add = {
            'spine03': euler(fwd, 0, lean[0]),
            'spine01': euler(fwd * 0.8),
            'neck01': euler(-look[1] * 0.4 - fwd * 0.5, look[0] * 0.4),
            'head': euler(-look[1] * 0.6 - fwd * 0.5, look[0] * 0.6),
        }
        R, T = {}, {}
        for n in b.order:
            B = b.bones[n]
            h, t = J[B['head']], J[B['tail']]
            q = B['parent']
            Rp, _hp = (R[q], None) if q else (np.eye(3), None)
            pos = T[q][0] + Rp @ (h - T[q][1]) if q else h
            r = Rp
            if n in add:
                r = Rp @ add[n]
            if n in aim:
                r = rot_between(Rp @ (t - h), aim[n][0]) @ Rp
            if n.startswith('foot'):
                a = foot[0 if n.endswith('L') else 1]  # feet stay level, or roll by a (radians, toes up)
                yaw = 0.12 if n.endswith('L') else -0.12
                r = euler(-a, yaw)
            if n.startswith('finger') and not n.startswith('finger1'):  # relaxed fingers
                ax = R[q] @ np.cross(J[b.bones[n]['tail']] - h, (_R_palm := np.array([0, 0, 1.0])))
                k = 0.28 if '-1' in n else 0.38
                c = np.linalg.norm(ax)
                ax = ax / c if c > 1e-6 else ax
                r = rot_about(self.curl_axis(J, n), k, Rp)
            R[n], T[n] = r, (pos, h)
        M = np.stack([R[n] for n in b.order])
        O = np.stack([T[n][0] - R[n] @ T[n][1] for n in b.order])
        self.M, self.O, self.J, self.R, self.T = M, O, J, R, T

    def curl_axis(self, J, n):
        """axis that closes a finger towards the palm, in the rest pose"""
        s = n[-2:]
        k = J['finger2-1' + s + '____head'] - J['finger5-1' + s + '____head']
        k = k / np.linalg.norm(k)
        d = J[self.b.bones[n]['tail']] - J[self.b.bones[n]['head']]
        th = J['finger1-3' + s + '____tail'] - J['finger3-1' + s + '____head']  # the thumb is on the palm's side
        return k if np.cross(k, d) @ th > 0 else -k

    def skin_to(self, v, w):
        return np.einsum('ij,jab,ib->ia', w, self.M, v) + w @ self.O

    def joint(self, bone, end='head'):
        p = self.J[self.b.bones[bone][end]]
        r, (pos, h) = self.R[bone], self.T[bone]
        return pos + r @ (p - h)

    def add(self, part, v, f, uv=None, posed=False, w=None):
        used, inv = np.unique(f, return_inverse=True)
        f = inv.reshape(f.shape)
        v = v[used]
        if not posed:
            v = self.skin_to(v, w[used])
        self.parts[part].append((v, f, uv))

    # ------------------------------------------------------------ skin that shows
    def body(self):
        """the skin that the clothes leave free"""
        b, W = self.b, self.wear
        f, t = b.F['body']
        y, at, arm, _head = b.v[:, 1], b.at, b.arm > 0.5, b.head
        sleeve = self.sleeve = (
            2.02
            if {'jacket', 'suit', 'cardigan', 'hoodie'} & set(W) or ('shirt' in W and self.p['seed'] % 2)
            else 1.05
            if 'shirt' in W
            else 0.62
            if 'tee' in W
            else 0.30
        )
        self.neck = 5.88 if {'tee', 'dress'} & set(W) else 6.02
        self.leg = (
            -7.35
            if {'jeans', 'trousers', 'slim'} & set(W)
            else -3.3
            if 'shorts' in W
            else -3.45
            if 'dress' in W
            else -4.55
        )
        low = self.leg + (0.35 if W and not {'dress', 'skirt'} & set(W) else 0.25)
        show = np.where(
            arm,
            at > sleeve - 0.16,
            np.where(y > 3, y > self.neck - 0.55, (y < low) & (y > (-7.1 if 'sandals' not in W else -99))),
        )
        k = show[f].all(1)
        top = (~arm[f] & (y[f] > 3)).all(1)
        self.add('face', self.v, f[k & top], b.vt[t[k & top]], w=b.w)
        self.add('skin', self.v, f[k & ~top], b.vt[t[k & ~top]], w=b.w)
        for e in ('helper-l-eye', 'helper-r-eye'):
            f, t = b.F[e]
            q = np.unique(f)
            m = (b.v[q].min(0) + b.v[q].max(0)) / 2
            r = np.ptp(b.v[q][:, 0]) / 2
            uv = np.clip((b.v[f][..., :2] - m[:2]) / r * 0.5 + 0.5, 0, 1)
            front = b.v[f][..., 2].mean(1) > m[2]
            f, uv = f[front], uv[front]
            self.add('face', self.v, f, EYE[0] + uv * EYE[1], w=b.w)

    # ------------------------------------------------------------ hair
    def hair(self):
        """hair as a cap over the head, longer or shorter"""
        b, st, sd = self.b, self.p['hair'], self.p['seed']
        f, _ = b.F['body']
        c0 = HEAD
        d = b.v - c0
        d = d / np.linalg.norm(d, axis=1, keepdims=True)
        az = np.degrees(np.arctan2(np.abs(d[:, 0]), d[:, 2]))
        el = np.degrees(np.arcsin(d[:, 1]))
        back = -22 if st in ('short', 'crop', 'cap') else -34
        line = np.interp(az, HAIRLINE[0], [max(a, back) for a in HAIRLINE[1]]) + 2.5 * np.sin(az / 7 + sd)
        in_ = (el > line) & (b.head > 0.5) & (np.linalg.norm(b.v - c0, axis=1) > 0.62)
        g = f[in_[f].all(1)]
        n = normals(self.v, f)
        grow = {'crop': 0.05, 'short': 0.13, 'cap': 0.08, 'bun': 0.12, 'bob': 0.20, 'long': 0.17}[st] * (
            1 + 0.5 * (st == 'short') * np.clip((el - 20) / 60, 0, 1)
        )
        edge = np.clip((el - line) / 16, 0, 1) ** 0.6
        v = self.v + n * (grow * (0.12 + 0.88 * edge) * (1 + 0.30 * noise3(b.v * [1, 0.5, 1], sd, 9)))[:, None]
        v = np.where(in_[:, None], smooth(v, g, 1, amount=0.35), v)
        self.add('hair', v, g, self.strands(b.v[g], c0), w=b.w)
        if st in ('long', 'bob'):  # a curtain from the crown down to the shoulders
            y1 = 6.35 if st == 'bob' else 4.75
            A, H = 21, 11
            o = self.v[f][in_[f].all(1)].reshape(-1, 3)
            r = np.abs(o[:, 0]).max() * 1.10
            cz = (o[:, 2].max() + o[:, 2].min()) / 2
            rz = np.ptp(o[:, 2]) / 2 * 1.05
            top = c0[1] + 0.35 + (self.v[f][in_[f].all(1)].reshape(-1, 3)[:, 1].max() - 8.45)
            V, U = [], []
            y1 += top - (c0[1] + 0.35)
            for j in range(H):
                s = j / (H - 1)
                y = top + (y1 - top) * s
                for i in range(A):
                    a = math.radians(-112 + 224 * i / (A - 1))
                    wv = 1 + 0.05 * math.sin(i * 2.1 + s * 5 + sd) * s
                    q = (1 - 0.26 * math.sin(s * math.pi / 2) ** 2) if y1 < 5.6 else 1 + 0.04 * s
                    V.append(
                        (
                            math.sin(a) * r * q * wv,
                            y + 0.10 * math.sin(i * 1.7) * s,
                            cz - math.cos(a) * rz * q * wv - (0.10 * s),
                        )
                    )
                    U.append((i / 5, 1 - s * 1.3))
            V, U = np.array(V), np.array(U)
            q = np.array(
                [
                    (j * A + i, j * A + i + 1, (j + 1) * A + i + 1, (j + 1) * A + i)
                    for j in range(H - 1)
                    for i in range(A - 1)
                ]
            )
            wh = np.zeros((len(V), len(b.order)), np.float32)
            s = np.repeat(np.linspace(0, 1, H), A) * (1 if st == 'long' else 0.3)
            wh[:, b.order.index('head')] = 1 - s * 0.55
            wh[:, b.order.index('spine01')] = s * 0.55
            q2 = q[:, ::-1]
            vi = V * [0.955, 1, 0.955]
            self.add('hair', V, q, U[q], w=wh)
            self.add('hair', vi, q2, U[q2], w=wh)
        if st == 'bun':
            V, q = ball(
                (0, self.v[f][in_[f].all(1)].reshape(-1, 3)[:, 1].max() - 0.55, o_back(self.v, f, in_) - 0.22),
                0.42,
                0.40,
                10,
            )
            self.head_solid('hair', V, q)
        if st == 'cap':  # flat cap
            o = self.v[g].reshape(-1, 3)
            hi, z0, z1, x1 = o[:, 1].max(), o[:, 2].min(), o[:, 2].max(), np.abs(o[:, 0]).max()
            V, q = ball((0, 0, 0), 1, 1, 16)
            V = V * [x1 * 1.13, 0.55, (z1 - z0) / 2 * 1.22]
            V[:, 1] = np.maximum(V[:, 1], -0.12)
            V = V @ euler(0.16).T + [0, hi - 0.28, (z0 + z1) / 2 + 0.10]
            self.head_solid('bottom', V, q)
            V, q = ball((0, 0, 0), 1, 1, 12)
            V = V * [x1 * 0.80, 0.05, 0.55] @ euler(0.30).T + [0, hi - 0.56, z1 + 0.18]
            self.head_solid('bottom', V, q)

    def strands(self, p, c0):
        d = p - c0
        return np.stack([np.arctan2(d[..., 0], -d[..., 2]) * 0.8, p[..., 1] * 0.5], -1)

    def head_solid(self, part, V, q):
        w = np.zeros((len(V), len(self.b.order)), np.float32)
        w[:, self.b.order.index('head')] = 1
        self.add(part, V, q, (V[q][..., [0, 1]] * 0.6 if part == 'hair' else None), w=w)

    # ------------------------------------------------------------ clothes
    def shell(
        self, part, keep, off, sm, rmin=None, folds=0.03, group='helper-tights', lo=-99, hi=99, sleeve=9, vee=None
    ):
        """surface of the helper body inside `keep`, smoothed, pushed out by off (dm) and folded. Its edges are cut straight at
        the heights lo and hi, at `sleeve` along the arm and, for the opening of a collar, along a V that starts at the height vee"""
        b = self.b
        f, _ = b.F[group]
        y, arm = b.v[:, 1], b.arm > 0.5
        half = (y - vee) * 0.30 if vee else np.full(len(y), -9.0)
        front = b.v[:, 2] > 0.2
        in_ = keep & np.where(arm, b.at < sleeve, (y > lo) & (y < hi) & ~(front & (np.abs(b.v[:, 0]) < half)))
        g = f[in_[f].any(1) & keep[f].all(1)]
        v = self.v.copy()
        a = self.v - b.v  # what sticks out goes back to the edge
        v[:, 1] += np.where(arm, 0, np.clip(y, lo, hi) - y)
        m = ~arm & front & (np.abs(b.v[:, 0]) < half)
        v[m, 0] = np.where(b.v[m, 0] >= 0, 1, -1) * half[m]
        for S, sx in (('.L', 1), ('.R', -1)):
            m = arm & (b.at > sleeve) & (b.v[:, 0] * sx > 0)
            if m.any():
                j = ('upperarm01', 'lowerarm01') if sleeve < 1 else ('lowerarm01', 'wrist')
                A, Z = (self.J[b.bones[q + S]['head']] for q in j)
                v[m] -= np.minimum(b.at[m] - sleeve, 0.5)[:, None] * (Z - A)
        q, c = np.unique(np.sort(np.stack([g, np.roll(g, -1, 1)], 2).reshape(-1, 2), 1), axis=0, return_counts=True)
        rim = np.unique(q[c == 1])
        v = smooth(v, g, sm, rim, amount=0.5)
        n = normals(v, g)
        v = v + n * np.broadcast_to(np.asarray(off, float), (len(v),))[:, None]
        for S, sx in (('.L', 1), ('.R', -1)):  # straight trouser legs and sleeves
            for bones, r, sel in rmin or []:
                a, z = self.J[b.bones[bones[0] + S]['head']], self.J[b.bones[bones[1] + S]['tail']]
                ax = z - a
                L2 = ax @ ax
                m = np.zeros(len(v), bool)
                m[np.unique(g)] = True
                m &= sel & (b.v[:, 0] * sx > 0)
                t = np.clip((v[m] - a) @ ax / L2, 0, 1.1)
                q = v[m] - (a + t[:, None] * ax)
                l = np.linalg.norm(q, axis=1)
                want = np.interp(t, [0, 1], r)
                v[m] += (
                    q
                    / np.maximum(l, 1e-6)[:, None]
                    * np.maximum(want - l, 0)[:, None]
                    * (1 if bones[0].startswith('lower') else np.clip(t * 5, 0, 1)[:, None])
                )
        used, inv = np.unique(g, return_inverse=True)
        g = inv.reshape(g.shape)
        pv = self.skin_to(v[used], b.w[used])
        w0 = b.v[used]
        pv, g, rest = subdivide(pv, g, w0)
        n = smooth(normals(pv, g), g, 3)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
        sd = self.p['seed']
        q = noise3(rest * [1, 2.2, 1], sd, 3.1) * 0.6 + noise3(rest * [0.8, 3.5, 0.8], sd + 9, 5.5) * 0.4
        bend = (
            np.exp(-(((rest[:, 1] + 3.7) / 0.9) ** 2))
            + np.exp(-(((rest[:, 1] + 7.0) / 0.7) ** 2)) * 1.2
            + np.exp(-(((rest[:, 1] - 0.2) / 0.8) ** 2)) * 0.7
            + 0.55
        )
        fine = noise3(rest * [1.2, 4.5, 1.2] + noise3(rest, sd + 3, 2)[:, None] * 0.5, sd + 5, 8)
        if group == 'helper-skirt':
            bend = bend * np.clip((1.6 - rest[:, 1]) / 2.5, 0.05, 1)
        self.add(part, pv + n * ((q + 0.35 * fine) * folds * bend)[:, None], g, posed=True)
        return pv, g

    def clothes(self):
        """clothes as layers a little outside the body"""
        b, W = self.b, set(self.wear)
        y, at, arm = b.v[:, 1], b.at, b.arm > 0.5
        k = 1 - 0.45 * self.kid
        kinds = {
            'jacket': (-0.45, 0.24, 0.60, 0.48),
            'suit': (-0.85, 0.22, 0.60, 0.47),
            'cardigan': (-0.55, 0.20, 0.58, 0.44),
            'hoodie': (-0.15, 0.27, 0.64, 0.48),
            'shirt': (-0.35, 0.14, 0.54, 0.40),
            'tee': (-0.05, 0.13, 0.60, 0.62),
            'dress': (0.9, 0.06, 0.4, 0.4),
        }  # hem, distance to the body, radius at the elbow and at the wrist
        kind = next(a for a in kinds if a in W)
        hem, off, r0, r1 = kinds[kind]
        off *= k
        hem = 1.15 if 'skirt' in W and kind in ('tee', 'shirt') else hem
        open_ = kind in ('jacket', 'suit', 'cardigan')
        vee = {'jacket': 3.6, 'suit': 3.0, 'cardigan': 3.2, 'shirt': 5.1}.get(kind)
        if W & {'jeans', 'trousers', 'slim', 'shorts'}:
            wide = {'jeans': (0.84, 0.76), 'trousers': (0.92, 0.88), 'slim': (0.62, 0.48), 'shorts': (1.10, 1.15)}[
                next(iter(W & {'jeans', 'trousers', 'slim', 'shorts'}))
            ]
            sel = ~arm & (y < -0.3)
            self.shell(
                'bottom',
                ~arm & (y < 1.9),
                0.09 * k,
                3,
                [
                    (('upperleg02', 'upperleg02'), (0.86 * k, wide[0] * k), sel & (y > -3.7)),
                    (('lowerleg01', 'lowerleg02'), (wide[0] * k, wide[1] * k), sel & (y <= -3.7)),
                ],
                0.07 * k,
                lo=self.leg,
                hi=min(1.5, hem + 0.22),
            )
        self.shell(
            'top',
            y < 7,
            off + np.where(arm, 0, 0.05 * k * np.clip((3 - y) / 3, 0, 1)),
            6 if open_ or kind == 'hoodie' else 4,
            [
                (('upperarm02', 'upperarm02'), (0.54 * k, r0 * k), arm & (at <= 1)),
                (('lowerarm01', 'lowerarm02'), (r0 * k, r1 * k), arm & (at > 1)),
            ],
            (0.085 if kind != 'dress' else 0.04) * k,
            lo=hem,
            hi=self.neck,
            sleeve=self.sleeve,
            vee=vee,
        )
        if open_:
            self.shell('inner', ~arm & (np.abs(b.v[:, 0]) < 1.6), off * 0.4, 3, None, 0.02, lo=2.6, hi=6.0, vee=5.3)
        if vee:
            self.collar('inner' if open_ and kind != 'jacket' else 'top', off, k)
        if kind == 'hoodie':
            c = self.joint('neck01')
            V, q = ball((0, 0, 0), 1, 1, 14)
            V = V * [1.15 * k, 0.42 * k, 0.75 * k] @ euler(-0.35).T + c + [0, -0.05, -0.62 * k]
            self.add('top', V, q, posed=True)
        if W & {'skirt', 'dress'}:
            f, _ = b.F['helper-skirt']
            long = -4.5 if 'skirt' in W else -3.4
            part = 'top' if 'dress' in W else 'bottom'
            v0 = self.v.copy()
            q = np.unique(f)
            t = np.clip((1.2 - y[q]) / 5, 0, 1)[:, None]
            c = v0[q] * [0, 1, 0] + [0, 0, 0.1]
            v0[q] = c + (v0[q] - c) * (1 - 0.16 * t * [1, 0, 0.4])
            old, self.v = self.v, v0
            self.shell(
                part,
                ~arm,
                0.10 * k,
                2,
                None,
                0.14 * k,
                'helper-skirt',
                lo=long,
                hi=1.7 if 'dress' in W else min(1.35, hem + 0.3),
            )
            self.v = old
        # shoes: the helper's feet, smoothed
        f, _ = b.F['helper-tights']
        top = -7.0 if W & {'sneakers', 'shoes'} else -99
        if top > -99:
            keep = (~arm) & (y < top)
            g = f[keep[f].all(1)]
            v = smooth(self.v, g, 5)
            n = normals(v, g)
            s = 0.10 * k
            v = v + n * s
            fl = v[np.unique(g)][:, 1].min()
            v[:, 1] = np.where(keep, np.maximum(v[:, 1], fl + 0.10 * k), v[:, 1])
            sole = (v[g][..., 1] < fl + 0.30 * k).all(1) if 'sneakers' in W else (v[g][..., 1] < fl + 0.13 * k).all(1)
            self.add('shoe', v, g[~sole], w=b.w)
            self.add('sole', v + n * 0.03, g[sole], w=b.w)
        else:  # sandals: a sole and two straps
            f, _ = b.F['body']
            s = self.v[f]
            low = (b.v[f][..., 1] < -7.86).all(1)
            n = normals(self.v, f)
            self.add('sole', self.v + n * 0.06, f[low], w=b.w)
            z = b.v[:, 2]
            strap = ((np.abs(z - 1.15) < 0.22) | (np.abs(y + 7.35) < 0.14)) & (y < -7.1) & (y > -8.0)
            self.add('shoe', self.v + n * 0.05, f[strap[f].all(1)], w=b.w)

    def collar(self, part, off, k):
        """a turned-down collar around the neck, open at the front"""
        b = self.b
        f, _ = b.F['helper-tights']
        q = np.unique(f)
        q = q[(np.abs(b.v[q, 1] - 5.95) < 0.22) & (b.arm[q] < 0.1)]
        p = self.v[q]
        c = np.array([0, 0, (p[:, 2].min() + p[:, 2].max()) / 2])
        rx, rz = np.abs(p[:, 0]).max(), np.ptp(p[:, 2]) / 2
        y0 = p[:, 1].mean()
        n, V = 19, []
        for i in range(n):
            a = math.radians(-160 + 320 * i / (n - 1))
            s, z = math.sin(a), -math.cos(a)
            fr = max(0, z)
            for up, out in ((-0.05, 0.00), (0.30, 0.00), (0.32, 0.05), (0.05 - 0.18 * fr, 0.13)):
                V.append(
                    (
                        s * (rx * 0.80 + (out + off) * k),
                        y0 + up * k - 0.30 * fr * k,
                        c[2] + z * (rz * 0.86 + (out + off) * k),
                    )
                )
        V = np.array(V)
        g = np.array([(i * 4 + j, i * 4 + j + 1, i * 4 + j + 5, i * 4 + j + 4) for i in range(n - 1) for j in range(3)])
        w = np.zeros((len(V), len(b.order)), np.float32)
        w[:, b.order.index('neck01')] = 0.6
        w[:, b.order.index('spine01')] = 0.4
        self.add(part, V, g, w=w)
        self.add(part, V, g[:, ::-1], w=w)

    # ------------------------------------------------------------ things in the hands
    def things(self):
        """what the hands hold: bag, telephone, glass..."""
        W, _k = set(self.wear), 1 - 0.4 * self.kid

        def hand(S):
            return self.joint('finger3-1' + S)

        if 'handbag' in W:
            s = self.joint('shoulder01.L')
            h = self.joint('upperleg01.L') + [0.85, 0.35, 0.15]
            self.box('bag', h, (0.34, 0.85, 1.15), 0.12)
            self.strap(s + [0.0, 0.42, 0.0], h + [0, 0.8, 0.4], h + [0, 0.8, -0.4])
        if 'backpack' in W:
            c = (self.joint('spine01') + self.joint('spine02')) / 2 + [0, 0.1, -1.75]
            self.box('bag', c, (1.35, 2.1, 0.62), 0.28)
            self.box('bag', c + [0, -0.45, -0.62], (1.0, 1.0, 0.25), 0.14)
            for S, x in (('.L', 0.78), ('.R', -0.78)):
                a = self.joint('shoulder01' + S)
                a = np.array([x, a[1] + 0.48, a[2] + 0.12])
                self.ribbon(
                    [
                        c + [x, 0.9, 0.5],
                        a + [0, 0.06, -0.45],
                        a,
                        a + [0, -0.65, 0.66],
                        a + [0, -1.6, 0.72],
                        c + [x * 1.35, -0.9, 1.2],
                        c + [x, -0.9, 0.5],
                    ],
                    0.24,
                )
        if 'shopping' in W:
            for S, col in (('.L', 'bag'), ('.R', 'bag')):
                h = hand(S) + [0, -0.15, 0]
                self.box(col, h + [0, -2.1, 0], (0.42, 1.15, 0.95), 0.10)
                self.ribbon([h + [0, -1.0, 0.5], h, h + [0, -1.0, -0.5]], 0.10)
        if 'phone' in W:
            S = '.L' if self.p['pose'] == 'phone' else '.R'
            h = (hand(S) + self.joint('finger3-2' + S, 'tail')) / 2
            g = np.array(POSES[self.p['pose']][S[1].lower()][4], float)
            g /= np.linalg.norm(g)
            if S == '.L':
                self.box('gadget', h + [0, 0.22, -0.02], (0.36, 0.06, 0.75), 0.03, euler(-0.7))
            else:
                self.box('gadget', h + [0.12, 0.05, 0], (0.05, 0.75, 0.36), 0.03, euler(0, 0, -0.2))
        if 'cup' in W:
            h = hand('.R') + [0.1, 0.15, 0.25]
            V, q = ball((0, 0, 0), 1, 1, 12)
            V = V * [0.36, 0.5, 0.36]
            V[:, 1] = np.clip(V[:, 1], -0.38, 0.38)
            self.add('gadget', V + h, q, posed=True)
        if 'cane' in W:
            h = hand('.R') + [0, 0.0, 0.1]
            fl = min(p[0][:, 1].min() for p in self.parts['sole'])
            self.ribbon([[h[0], fl, h[2] + 0.25], [h[0], h[1], h[2] + 0.02]], 0.11, 'gadget', 0.11)
            self.ribbon([h + [0, 0, -0.45], h + [0, 0.06, 0.0], h + [0, 0, 0.42]], 0.13, 'gadget', 0.13)

    def box(self, part, c, h, r, R=None):
        """box with rounded edges: a ball pulled out to its corners"""
        R = np.eye(3) if R is None else R
        V, q = ball((0, 0, 0), 1, 1, 12)
        h = np.array(h)
        r = min(r, h.min())
        s = np.sign(np.round(V, 6))
        V = V * r + s * (h - r)
        self.add(part, V @ np.asarray(R).T + c, q, posed=True)

    def strap(self, top, a, b):
        self.ribbon([a, top + [0.0, 0, 0.12], top + [0, 0, -0.12], b], 0.10)

    def ribbon(self, pts, w, part='bag', t=0.05):
        """flat band along a polyline"""
        P = np.array(pts, float)
        V, q = [], []
        for i, p in enumerate(P):
            d = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]
            d /= np.linalg.norm(d)
            s = np.array([1.0, 0, 0]) - d * d[0]
            s = s / np.linalg.norm(s) if np.linalg.norm(s) > 0.2 else np.array([0, 0, 1.0])
            u = np.cross(d, s)
            V += [
                p + s * w / 2 + u * t / 2,
                p - s * w / 2 + u * t / 2,
                p - s * w / 2 - u * t / 2,
                p + s * w / 2 - u * t / 2,
            ]
        for i in range(len(P) - 1):
            q += [(i * 4 + a, i * 4 + (a + 1) % 4, i * 4 + 4 + (a + 1) % 4, i * 4 + 4 + a) for a in range(4)]
        n = len(V) - 4
        q += [(3, 2, 1, 0), (n, n + 1, n + 2, n + 3)]
        self.add(part, np.array(V), np.array(q), posed=True)


def rot_about(ax, a, R):
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return R @ (np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K)


def o_back(v, f, in_):
    return v[f][in_[f].all(1)].reshape(-1, 3)[:, 2].min()


def ball(c, r, ry, n):
    """an ellipsoid -> points and faces"""
    V, m = [], n // 2
    for j in range(m + 1):
        e = -math.pi / 2 + math.pi * j / m
        for i in range(n):
            a = math.tau * i / n
            V.append(
                (c[0] + r * math.cos(e) * math.cos(a), c[1] + ry * math.sin(e), c[2] + r * math.cos(e) * math.sin(a))
            )
    return np.array(V), np.array(
        [
            (j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n)
            for j in range(m)
            for i in range(n)
        ]
    )


def subdivide(v, f, rest):
    """one step of quads into four, then a little smoothing"""
    e = np.stack([f, np.roll(f, -1, 1)], 2).reshape(-1, 2)
    u, inv = np.unique(np.sort(e, 1), axis=0, return_inverse=True)
    inv = inv.reshape(f.shape)
    n, m = len(v), len(u)

    def mid(p):
        return np.concatenate([p, p[u].mean(1), p[f].mean(1)])

    c = n + m + np.arange(len(f))
    E = n + inv
    g = np.concatenate([np.stack([f[:, k], E[:, k], c, E[:, k - 1]], 1) for k in range(4)])
    V = mid(v)
    cnt = np.bincount(inv.ravel(), minlength=m)
    rim = np.zeros(len(V), bool)
    rim[u[cnt == 1].ravel()] = True
    rim[n + np.nonzero(cnt == 1)[0]] = True
    return smooth(V, g, 2, rim), g, mid(rest)


# ---------------------------------------------------------------- skins
EYE = (np.array([0.006, 0.955]), np.array([0.036, 0.036]))  # corner of the picture that holds the eye


def skin(base, s, size=1024):
    """the picture of the skin, with face"""
    f, t = base.F['body']
    uv = base.vt[t] * size
    P = np.full((size, size, 3), np.nan, np.float32)
    for q, w in zip(base.v[f], uv):  # place on the body of every pixel
        for tri in ((0, 1, 2), (0, 2, 3)):
            a, b, c = w[list(tri)]
            x0, y0 = np.floor(np.minimum(np.minimum(a, b), c) - 1).astype(int)
            x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c) + 1).astype(int)
            x0, y0 = max(x0, 0), max(y0, 0)
            X, Y = np.meshgrid(np.arange(x0, min(x1, size)) + 0.5, np.arange(y0, min(y1, size)) + 0.5)
            D = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(D) < 1e-9 or not X.size:
                continue
            u = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / D
            v = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / D
            m = (u > -0.25) & (v > -0.25) & (u + v < 1.25)
            p = q[tri[0]] + u[..., None] * (q[tri[1]] - q[tri[0]]) + v[..., None] * (q[tri[2]] - q[tri[0]])
            h = P[y0 : y0 + X.shape[0], x0 : x0 + X.shape[1]]
            h[m] = p[m]
    rng = np.random.default_rng(4)
    ok = ~np.isnan(P[..., 0])
    p = np.where(ok[..., None], P, 0).reshape(-1, 3)
    col = np.array(s['c'], float)
    out = np.tile(col, (len(p), 1))
    out *= 1 + 0.035 * noise3(p, 1, 6)[:, None] + 0.03 * noise3(p, 2, 25)[:, None]
    ax = np.abs(p[:, 0])
    y, z = p[:, 1], p[:, 2]
    J = base.J
    eye = J['eye.L____head']
    face = (z > 0.6) & (y > 5.9)

    def blob(c, r):
        return np.exp(-(((ax - c[0]) / r[0]) ** 2 + ((y - c[1]) / r[1]) ** 2)) * face

    def mix(w, c):
        return out.__iadd__((np.array(c, float) - out) * np.clip(w, 0, 1)[:, None])

    dark = col * [0.62, 0.50, 0.48]
    red = col * [1.0, 0.72, 0.68]
    mix(blob((0.62, 6.98), (0.30, 0.22)) * 0.22, red)
    mix(blob((0.0, 7.0), (0.16, 0.15)) * 0.35, red)
    mix(blob((eye[0], eye[1] - 0.02), (0.24, 0.13)) * (0.14 if not s.get('child') else 0.08), dark)  # sockets
    lash = np.exp(-(((np.hypot((ax - eye[0]) / 0.19, (y - eye[1]) / 0.085) - 1) / 0.30) ** 2)) * face
    mix(lash * (0.30 if s['male'] or s.get('child') else 0.55), (40, 28, 24))
    brow = (
        np.exp(
            -(
                (
                    (y - eye[1] - 0.235 - 0.06 * np.sin(np.clip((ax - 0.12) / 0.42, 0, 1) * 2.4))
                    / (0.050 if s['male'] else 0.032)
                )
                ** 2
            )
        )
        * ((ax > 0.13) & (ax < 0.56))
        * face
    )
    mix(brow * (0.62 + 0.10 * noise3(p, 5, 40)), (190, 180, 172) if s.get('old') else (58, 40, 30))
    m = [v for k, v in J.items() if k.startswith('oris') and abs(v[0]) < 0.3]
    my = float(np.mean([v[1] for v in m])) if m else 6.6
    ys = MOUTH if MOUTH else my
    lips = np.exp(-(((ax) / 0.27) ** 4 + ((y - ys - 0.3 * ax**2) / 0.095) ** 4)) * (z > 0.9) * face
    mix(lips * (0.45 if s['male'] else 0.8), (168, 84, 76) if not s['male'] else col * [0.86, 0.62, 0.58])
    mix(np.exp(-(((ax) / 0.26) ** 6 + ((y - ys - 0.5 * ax**2) / 0.014) ** 2)) * (z > 0.9) * face * 0.7, (70, 32, 30))
    if s.get('stubble'):
        jaw = (
            np.clip((6.86 - y) / 0.12, 0, 1) * np.clip((y - 6.05) / 0.15, 0, 1) * face * np.clip((z - 0.55) / 0.3, 0, 1)
        )
        mix(jaw * s['stubble'] * rng.uniform(0.25, 0.75, len(p)) * (1 - lips), col * [0.42, 0.38, 0.38])
    d = p - HEAD
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    az = np.degrees(np.arctan2(np.abs(d[:, 0]), d[:, 2]))
    el = np.degrees(np.arcsin(np.clip(d[:, 1], -1, 1)))
    ear = np.exp(
        -((((ax - 0.85) / 0.22) ** 2 + ((y - 7.2) / 0.42) ** 2 + ((z - 0.15) / 0.42) ** 2) ** 2)
    )  # the scalp has the colour of the hair, which hides the edge of the hair mesh
    mix(
        np.clip(
            (el - np.interp(az, HAIRLINE[0], [max(a, -26) for a in HAIRLINE[1]]) + 4 + 3 * noise3(p, 9, 30)) / 6, 0, 1
        )
        * (y > 6.4)
        * (1 - ear)
        * 0.92,
        (128, 122, 116) if s.get('old') else (38, 28, 22),
    )
    if s.get('old'):
        mix(np.clip(noise3(p * [0.4, 2.2, 0.4], 7, 16) - 0.55, 0, 1) * 0.5, col * [0.78, 0.66, 0.62])
        mix((noise3(p, 8, 14) > 1.15) * 0.35, col * [0.7, 0.55, 0.48])
    im = out.reshape(size, size, 3)
    low = np.array(col * 0.92)
    im[~ok] = low
    im = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)[::-1])
    im = im.filter(ImageFilter.GaussianBlur(0.7))
    n = int(EYE[1][0] * size)
    Y, X = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1
    r = np.hypot(X, Y)
    e = np.zeros((n, n, 3)) + (226, 220, 214)
    e[r < 0.56] = (74, 48, 30) if s['c'][0] < 230 and s['male'] else (88, 74, 48)
    e[r < 0.24] = (12, 10, 10)
    e[(r > 0.52) & (r < 0.60)] = (36, 24, 18)
    im.paste(Image.fromarray(e.astype(np.uint8)), (int(EYE[0][0] * size), size - int((EYE[0][1] + EYE[1][1]) * size)))
    return im


MOUTH = None


# ---------------------------------------------------------------- levels of detail
def reduce(parts, lod):
    """[(part, vertices, triangles, uv)] of one person, decimated in Blender"""
    import bpy

    V, F, M, U, b = [], [], [], [], 0
    for part, items in parts.items():
        n = TRIS[lod].get(part, 0)
        if not n:
            continue
        v = np.concatenate([i[0] for i in items])
        o = np.cumsum([0] + [len(i[0]) for i in items])
        f = np.concatenate([i[1] + k for i, k in zip(items, o)])
        uv = [i[2] for i in items]
        me = bpy.data.meshes.new('p')
        me.from_pydata(v.tolist(), [], f.tolist())
        has = uv[0] is not None
        if has:
            me.uv_layers.new().data.foreach_set('uv', np.concatenate(uv).astype(np.float32).ravel())
        ob = bpy.data.objects.new('p', me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        w = ob.modifiers.new('w', 'WELD')
        w.merge_threshold = 1e-4
        tris = len(f) * 2
        if tris > n:
            d = ob.modifiers.new('d', 'DECIMATE')
            d.ratio = n / tris
            d.use_collapse_triangulate = True
        ob.modifiers.new('t', 'TRIANGULATE')
        m2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        a = np.zeros(len(m2.vertices) * 3, np.float32)
        m2.vertices.foreach_get('co', a)
        c = np.zeros(len(m2.loops), np.int32)
        m2.loops.foreach_get('vertex_index', c)
        assert len(c) == 3 * len(m2.polygons)
        u = np.zeros(len(c) * 2, np.float32)
        if has:
            m2.uv_layers[0].data.foreach_get('uv', u)
        else:
            u[:] = np.nan
        V.append(a.reshape(-1, 3))
        F.append(c.reshape(-1, 3) + b)
        M += [PARTS.index('skin' if part == 'face' else part)] * (len(c) // 3)
        U.append(u.reshape(-1, 3, 2))
        b += len(V[-1])
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
        bpy.data.meshes.remove(m2)
    return np.concatenate(V), np.concatenate(F), np.array(M, np.uint8), np.concatenate(U)


def main(data, only=None):
    from concurrent.futures import ProcessPoolExecutor

    OUT.mkdir(parents=True, exist_ok=True)
    out = {}
    jobs = [p['id'] for p in PEOPLE if not only or p['id'] in only] + ['skins'] * (not only or 'skins' in only)
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(work, [data] * len(jobs), jobs):
            out.update(r)
    np.savez_compressed(OUT / ('people.npz' if not only else 'some.npz'), **out)


def work(data, job):
    """one job of the pool: a person, or the skins"""
    base, only, out = Base(Path(data)), [job], {}
    if 'skins' in only:
        for i, s in enumerate(SKINS):
            skin(base, s).save(OUT / f'skin_{i}.jpg', quality=92)
    for p in PEOPLE:
        if p['id'] not in only:
            continue
        o = Person(base, p)
        sit = POSES[p['pose']].get('sit')
        every = np.concatenate([i[0] for q in o.parts.values() for i in q])
        fl = every[:, 1].min()
        hip = (o.joint('upperleg01.L') + o.joint('upperleg01.R')) / 2
        c = np.array([hip[0], fl, hip[2]])
        info = dict(
            p,
            seat=round(float((hip[1] - fl) / 10 - 0.09), 3) if sit else 0,
            height=round(float(np.ptp(every[:, 1]) / 10), 3),
        )
        for lod in TRIS:
            v, f, m, uv = reduce(o.parts, lod)
            v = (v - c) / 10
            out[f'{p["id"]}_{lod}_v'] = np.stack([-v[:, 0], v[:, 2], v[:, 1]], 1).astype(
                np.float16 if lod else np.float32
            )
            out[f'{p["id"]}_{lod}_f'] = f.astype(np.uint16)
            out[f'{p["id"]}_{lod}_m'] = m
            out[f'{p["id"]}_{lod}_uv'] = uv.astype(np.float16)
        out[p['id'] + '_info'] = np.array(json.dumps(info))
        print(p['id'], [len(out[f'{p["id"]}_{l}_f']) for l in TRIS], info['height'], info['seat'], flush=True)
    return out


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
