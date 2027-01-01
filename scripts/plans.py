"""The data that goes from one step to the next, with names and types, and the check that a file follows them.

A misspelled key in a JSON file does nothing by itself: the balcony is simply missing. So every step checks what it reads and what it
writes, and a wrong name stops it with the place where it stands:

    styles/my_town.json: street.balconys: there is no such key (did you mean balconies?)

  Style         styles/<name>.json, written by people (docs/make-a-style.md)
  TownPlan      scripts/prep.py -> prep_site.py, damage.py, blender/build.py
  SitePlan      scripts/prep_site.py -> blender/build.py
  Request       what another program asks scripts/district.py for

A piece is a text, "kit|{parameters}": the function with that name in blender/*_kits.py and its arguments. The check reads them from
the code, without Blender.
"""

import ast, difflib, functools, glob, json, os, re, sys, types
from typing import Annotated, Any, Literal, NotRequired, TypedDict, Union, get_args, get_origin, is_typeddict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

type Point = list[float]
type Ring = list[Point]
type Flag = Literal[0, 1]

# names that are listed somewhere in the code (NAMES below)
type Family = Annotated[str, 'family']
type Trade = Annotated[str, 'trade']
type Species = Annotated[str, 'species']
type Surface = Annotated[str, 'surface']
type Kit = Annotated[str, 'kit']
type Piece = Annotated[str, 'piece']  # "kit|{parameters}"
type Cutter = Annotated[str, 'cutter']  # the parameters of an opening


# ---------------------------------------------------------------- the look of buildings
class Look(TypedDict, total=False):
    """what may be decided about one building: by a rule of a style, by a layout, by a request, by the family"""

    family: Family
    use: str
    year: int
    seed: int
    number: int
    lang: str
    street: str
    sign: str
    front: float | Literal['x', 'y'] | None  # direction in radians; in a layout: the street that it looks at
    door: Point
    trades: dict[Trade, float] | None
    flags: list[Literal['spain', 'andalusia', 'eu']]
    shops: Flag
    # colours and materials, numbers of blender/materials.py
    wall_mat: int
    roof_mat: int
    accent: int
    tint: int
    fr: int
    skin: str
    plate: int
    # measures
    ground_h: float
    upper_h: float
    bay_w: float
    base: float
    found: float
    pitch: float
    cap: float
    over: float
    pitched: Flag
    top: int
    # decoration
    arched: Flag
    awning: int
    bal: str
    blind: int
    corner: str
    cornice: str
    dado: int
    docks: int
    rustic: Flag
    sur: str
    centre: Any
    gable_bells: Any
    spires: Any
    tops: Any
    slate: int
    graffiti: float
    bills: float


class Building(Look):
    """a building of the plan"""

    bid: int
    ref: str
    zone: NotRequired[str | None]


# ---------------------------------------------------------------- styles
class Rule(TypedDict, total=False):
    """from the size of a real building to its family"""

    area: Point
    floors: Point
    simple: bool
    families: dict[Family, float]
    height: list[int]
    all: Look
    any: dict[Annotated[str, 'look'], list[Any]]


class BuildingsStyle(TypedDict, total=False):
    families: dict[Family, float]
    walls: dict[Family, list[int]]
    all: Look
    real: list[Rule]
    years: list[int]
    lang: str
    streets: list[str]
    trades: dict[Trade, float]
    flags: list[Literal['spain', 'andalusia', 'eu']]
    tiled: dict[Family, float]
    landmarks: dict[str, Any]


class Clutter(TypedDict, total=False):
    bikes: float
    mopeds: float
    scooters: float
    deliveries: float
    works: float
    scaffold: float
    cables: float
    poles: float
    columns: float
    graffiti: float
    bills: float


class YardFence(TypedDict):
    kit: Kit
    L: float


class Yard(TypedDict, total=False):
    cls: Surface
    fence: YardFence
    species: list[Species]
    trees: float


class Street(TypedDict, total=False):
    sidewalk: float
    wear: float
    people: float
    cars: float
    car_kinds: list[str]
    lights: bool
    life: list[str]
    skip: list[int]
    trees: list[Species]
    square_trees: list[Species]
    clutter: Clutter | float
    yard: Yard


class LayoutStreet(TypedDict, total=False):
    w: float
    type: str
    name: str
    tags: dict[str, Any]
    half: Literal['n']


class LayoutBuilding(Look):
    parts: list[list[Any]]  # [u0, v0, u1, v1, floors, {role, axis, pitch, cap, over, eaves}]


class House(Look, total=False):
    at: Point
    side: int
    k: int
    w: float
    d: float
    setback: float
    lot: Point
    garage: Point | None
    garden: list[Kit]
    hedge: str
    cars: int


class Cottage(Look, total=False):
    at: Point
    side: int
    k: int
    w: float
    d: float
    setback: float
    back: float
    floors: int


class LayoutSurface(TypedDict, total=False):
    cls: Surface
    box: Point
    line: Ring
    disc: Point
    w: float


class Trees(TypedDict, total=False):
    box: Point
    species: list[Species]
    step: float
    keep: float
    s: Point
    under: int


class Lot(TypedDict, total=False):
    """what stands on a corner, or anywhere in the layout"""

    square: Point
    buildings: list[LayoutBuilding]
    house: House | list[House]
    cottage: Cottage | list[Cottage]
    surfaces: list[LayoutSurface]
    things: list[Annotated[dict, 'thing']]
    fences: list[Annotated[dict, 'fence']]
    trees: list[Trees]


class LayoutStyle(Lot, total=False):
    size: Point
    streets: dict[Literal['x', 'y'], LayoutStreet]
    corners: dict[Literal['ne', 'nw', 'sw', 'se'], Lot]
    bend: float
    crossings: list[Point]
    ground: Surface
    relief: float | Literal['beach']
    shore: float
    species: list[Species]


class StyleParts(TypedDict, total=False):
    title: str
    about: str
    seed: int
    buildings: BuildingsStyle
    street: Street
    look: dict[Surface, str]
    layout: LayoutStyle
    shots: dict[str, list[Any]]
    sun: Any


class Style(StyleParts):
    """styles/<name>.json"""

    name: str


class PlanStyle(StyleParts, total=False):
    """the style inside a plan; empty for a place without one"""

    name: str


# ---------------------------------------------------------------- the plan of the buildings
class Part(TypedDict):
    """a volume: one outline, one height"""

    bid: int
    poly: Ring
    floors: int
    height: float
    role: str
    roof: int
    pitch: float
    cap: float
    over: float
    eave: list[int]
    bare: list[float]
    planned: NotRequired[int]
    top: NotRequired[int]  # its own flat roof, instead of the one of the building
    roof_poly: NotRequired[Ring]
    roof_eave: NotRequired[list[int]]


class RoofFace(TypedDict):
    kind: str
    poly: list[Point]


class Roof(TypedDict):
    bid: int
    parts: list[int]
    base: float
    top: float
    mat: int
    pitch: float
    over: float
    faces: list[RoofFace]
    eaves: list[list[Any]]
    ends: list[list[Any]]


class Segment(TypedDict):
    """a stretch of wall"""

    bid: int
    part: int
    part_i: int
    edge: int
    start: Point
    end: Point
    z0: float
    z1: float
    floors: int
    first_floor: int
    street: int
    windows: int


class Opening(TypedDict):
    bid: int
    c: Cutter
    p: Point
    yaw: float
    halo: NotRequired[int]  # of a neighbouring block (blocks.py): it cuts, but is not drawn


class Trim(TypedDict):
    """a moulding"""

    bid: int
    m: str
    op: int
    c: Point
    s: Point
    yaw: float
    halo: NotRequired[int]  # of a neighbouring block (blocks.py): it cuts, but is not drawn


class Decor(TypedDict):
    """a piece on a building"""

    bid: int
    k: Piece
    p: Point
    s: Point
    yaw: float
    halo: NotRequired[int]  # of a neighbouring block (blocks.py): it cuts, but is not drawn


class Shop(TypedDict):
    """for what stands in front of it"""

    bid: int
    trade: Trade
    name: str
    font: str
    front: str
    lang: str
    sign: str
    c: str
    seed: int
    open: bool
    x: float
    y: float
    w: float
    yaw: float
    door: Point | None


class Cell(TypedDict):
    """a block of a large place"""

    id: str
    box: Point
    closest: int


class TownPlan(TypedDict):
    center_utm: Point
    crs: str
    site_box: Point
    site_cells: list[Cell] | None
    style: PlanStyle
    buildings: list[Building]
    parts: list[Part]
    roofs: list[Roof]
    roof_paint: NotRequired[list[list[str]]]  # [cover, #rrggbb]: materials 100 and up of "mat" and "top"
    segments: list[Segment]
    openings: list[Opening]
    trims: list[Trim]
    decor: list[Decor]
    shops: list[Shop]
    closest: NotRequired[int]


# ---------------------------------------------------------------- the plan of the streets
class Area(TypedDict):
    dz: float
    polys: list[list[Ring]]


class Terrain(TypedDict):
    x0: float
    y0: float
    step: float
    nx: int
    ny: int
    h: list[list[float]]
    road: list[list[float]]


class Crossing(TypedDict):
    a: Point
    b: Point
    w: float


class Kerb(TypedDict):
    a: Point
    b: Point
    c: int
    p: Point


class Wear(TypedDict):
    m: str
    on: str
    q: Ring
    z: int


class Prop(TypedDict):
    """street furniture of a fixed kind (scripts/furniture.py)"""

    k: int
    v: int
    x: float
    y: float
    z: float
    s: float
    yaw: float
    halo: NotRequired[int]  # of a neighbouring block (blocks.py): it cuts, but is not drawn


class StreetPiece(TypedDict):
    k: Piece
    p: Point
    s: Point
    yaw: float
    given: NotRequired[int]
    halo: NotRequired[int]  # of a neighbouring block (blocks.py): it cuts, but is not drawn


class SitePlan(TypedDict):
    center_utm: Point
    z0: float
    box: Point
    terrain: Terrain
    areas: dict[Annotated[str, 'surface@'], Area]
    look: dict[Surface, str]
    bases: dict[str, float]
    refs: list[str]
    context: list[dict]
    curb_lines: list[Ring]
    kerbs: list[Kerb]
    crossings: list[Crossing]
    stops: NotRequired[list[Any]]  # (this and points: not in the plan of one block)
    axes: list[Ring]
    points: NotRequired[list[dict]]
    walls: list[Ring]
    wall_ids: NotRequired[list[Any]]
    works: list[dict]
    wear: list[Wear]
    lanes: list[dict]
    props: list[Prop]
    street: list[StreetPiece]
    angle: float


# ---------------------------------------------------------------- what other programs ask for
class RequestPolygon(TypedDict):
    exterior: Ring
    holes: NotRequired[list[Ring]]


class RequestPart(TypedDict):
    floors_above: int
    polys: list[RequestPolygon]
    height: NotRequired[float | None]
    roof_height: NotRequired[float | None]
    roof_shape: NotRequired[str | None]
    roof_colour: NotRequired[str | None]
    roof_material: NotRequired[str | None]
    colour: NotRequired[str | None]
    material: NotRequired[str | None]
    roof_cover: NotRequired[
        str | None
    ]  # seen from above: clay_tile, slate, metal_sheet, concrete, gravel, red_terrace, white, green
    roof_rgb: NotRequired[str | None]  # and its colour, #rrggbb


class RequestBuilding(TypedDict):
    ref: str
    parts: list[RequestPart]
    use: NotRequired[str | None]
    osm_ids: NotRequired[list[str]]  # for the program that asks; not used here
    year: NotRequired[float | str | None]
    dwellings: NotRequired[float | str | None]
    units: NotRequired[float | str | None]
    kind: NotRequired[str | None]
    name: NotRequired[str | None]
    style: NotRequired[Look]


class Way(TypedDict):
    id: NotRequired[int | str]
    pts: Ring
    width: NotRequired[float | None]
    nodes: list[int | str]
    tags: dict[str, Any]


class Node(TypedDict):
    id: int | str
    xy: Point
    tags: dict[str, Any]


class Roads(TypedDict):
    streets: list[dict]
    junctions: list[dict]
    marks: list[dict]
    islands: list[dict]


class Request(TypedDict):
    """request.json of scripts/district.py, described there"""

    contract: int
    name: str
    crs: str
    center: Point
    radius: float
    dem: str
    buildings: list[RequestBuilding]
    ways: list[Way]
    nodes: list[Node]
    area: NotRequired[list[RequestPolygon]]
    landmarks: NotRequired[list[RequestPolygon]]
    ring: NotRequired[float]
    middle: NotRequired[float]
    block: NotRequired[float]
    style: NotRequired[str | None]
    zones: NotRequired[str | None]
    years: NotRequired[list[Point] | None]
    trees: NotRequired[Literal['surveyed'] | None]
    roads: NotRequired[Roads | None]
    credits: NotRequired[list[str]]
    states: NotRequired[bool]


class AirportArea(TypedDict):
    tag: str
    name: str | None
    polys: list[RequestPolygon]


class AirportLine(TypedDict):
    id: int | str
    kind: str
    ref: str | None
    width: float | None
    pts: Ring


class AirportPoint(TypedDict):
    id: int | str
    kind: str
    ref: str | None
    xy: Point


class AirportBuilding(TypedDict):
    ref: str
    osm_ids: list[str]
    building: str | None
    name: str | None
    height: float | None
    levels: float | None
    polys: list[RequestPolygon]


class Apron(RequestPolygon):
    id: str
    ref: str | None
    surface: str | None


class AirportRequest(TypedDict):
    """request.json of scripts/airport.py, described there"""

    contract: int
    name: str
    crs: str
    dem: str
    field: list[RequestPolygon]
    aprons: list[Apron]
    lines: list[AirportLine]
    points: list[AirportPoint]
    buildings: list[AirportBuilding]
    ways: list[Way]
    nodes: list[Node]
    areas: list[AirportArea]
    part: NotRequired[RequestPolygon | None]
    code: NotRequired[str | None]
    lettering: NotRequired[str | None]
    aircraft: NotRequired[float]
    look: NotRequired[dict[str, Any]]
    tower: NotRequired[Any]
    block: NotRequired[float]
    credits: NotRequired[list[str]]


# ---------------------------------------------------------------- names
@functools.cache
def kits() -> dict[str, tuple[frozenset[str], frozenset[str], bool]]:
    """name of a kit -> (its parameters, those without a default, does it take any others?), from the code of blender/"""
    out = {}

    def add(name, f, skip):
        args = [*f.args.posonlyargs, *f.args.args]
        without = len(args) - len(f.args.defaults)
        names = [a.arg for a in args]
        needed = set(names[skip:without]) | {
            a.arg for a, d in zip(f.args.kwonlyargs, f.args.kw_defaults, strict=True) if d is None
        }
        every = set(names[skip:]) | {a.arg for a in f.args.kwonlyargs}
        out[name] = (frozenset(every), frozenset(needed), f.args.kwarg is not None)

    for path in sorted(glob.glob(os.path.join(ROOT, 'blender', '*_kits.py'))) + [
        os.path.join(ROOT, 'blender', f) for f in ('kit_library.py', 'shop_rooms.py', 'airport_halls.py')
    ]:
        with open(path, encoding='utf-8') as fh:
            tree = ast.parse(fh.read())
        functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        for name, f in functions.items():
            if any(isinstance(d, ast.Name) and d.id == 'kit' for d in f.decorator_list):
                add(name, f, 2)  # (mk, M, ...)
        for n in tree.body:  # KITS['person'] = _figure
            if (
                isinstance(n, ast.Assign)
                and isinstance(t := n.targets[0], ast.Subscript)
                and isinstance(t.value, ast.Name)
                and t.value.id == 'KITS'
                and isinstance(t.slice, ast.Constant)
                and isinstance(n.value, ast.Name)
            ):
                add(t.slice.value, functions[n.value.id], 2)
        if path.endswith('shop_rooms.py'):
            add('shop_room', functions['shop_room'], 2)
        for name, spec in (('_model', 'model'), ('tree', 'tree'), ('tree', 'street_tree'), ('cutter', 'cutter')):
            if name in functions and spec not in out:
                add(spec, functions[name], 2)  # (M, lod, ...) or (mk, M, ...)
    return out


def _written(module: str, name: str) -> frozenset[str]:
    """the keys of a table at the top of a file of scripts/, or the first words of the rows of a list"""
    with open(os.path.join(ROOT, 'scripts', f'{module}.py'), encoding='utf-8') as f:
        tree = ast.parse(f.read())
    for n in tree.body:
        if (
            isinstance(n, ast.AnnAssign)
            and getattr(n.target, 'id', '') == name
            or isinstance(n, ast.Assign)
            and getattr(n.targets[0], 'id', '') == name
        ):
            v = n.value
        else:
            continue
        if isinstance(v, ast.Call):  # dict(bar=..., cafe=...)
            return frozenset(k.arg for k in v.keywords if k.arg)
        rows = v.keys if isinstance(v, ast.Dict) else [r.elts[0] if isinstance(r, ast.Tuple) else r for r in v.elts]  # type: ignore[union-attr]
        return frozenset(str(r.value) for r in rows if isinstance(r, ast.Constant))
    raise LookupError(f'no {name} in {module}.py')


@functools.cache
def names(kind: str) -> frozenset[str]:
    """the words that a key or a value of this kind may be"""
    # read from the text of the planners, not imported: Blender's own Python has no shapely
    if kind == 'family':
        return _written('families', 'DEFAULTS') | _written('facade', 'WALLS') | _written('landmarks', 'FAMILIES')
    if kind == 'trade':
        return _written('shops', 'TRADES')
    if kind == 'species':
        import tree_table

        return frozenset(tree_table.SPECIES)
    if kind == 'surface':
        return _written(os.path.join('..', 'blender', 'site_tree'), 'CLASSES')
    if kind == 'kit':
        return frozenset(kits())
    if kind == 'look':
        return frozenset(_keys(Look)[0])
    raise KeyError(kind)


# ---------------------------------------------------------------- the check
def _like(word: Any, known: Any) -> str:
    near = difflib.get_close_matches(str(word), [str(k) for k in known], 1)
    return f' (did you mean {near[0]}?)' if near else ''


def _parameters(kit: str, given: dict, more: frozenset[str] = frozenset()) -> str:
    """what is wrong with the parameters of a kit; more: keys that are not for the kit"""
    if kit not in kits():
        return f'there is no kit {kit!r}{_like(kit, kits())}'
    every, needed, others = kits()[kit]
    wrong = [] if others else [f'{k}{_like(k, every)}' for k in given if k not in every | more]
    if wrong:
        return f'the kit {kit} has no parameter {", ".join(wrong)}'
    missing = needed - set(given)
    return f'the kit {kit} needs {", ".join(sorted(missing))}' if missing else ''


@functools.lru_cache(100_000)
def _piece(text: str, cutter: bool = False) -> str:
    kit, _, js = ('cutter', '', text) if cutter else text.partition('|')
    try:
        given = json.loads(js) if js else {}
    except ValueError as e:
        return f'{text[:60]!r}: {e}'
    return _parameters(kit, given)


def _named(kind: str, v: Any) -> str:
    """what is wrong with a value of a kind that has names"""
    if kind in ('thing', 'fence'):
        if not isinstance(v, dict) or 'kit' not in v:
            return 'the key kit is missing'
        kept = {'kit', 'at', 'yaw', 'up', 's'} if kind == 'thing' else {'kit', 'pts'}
        return _parameters(v['kit'], {k: x for k, x in v.items() if k not in kept - {'kit'}} | {}, frozenset(kept))
    if not isinstance(v, str):
        return f'{v!r} is no text'
    if kind in ('piece', 'cutter'):
        return _piece(v, kind == 'cutter')
    known = names(kind.rstrip('@'))
    word = v.partition('@')[0] if kind.endswith('@') else v
    return '' if word in known else f'there is no {kind.rstrip("@")} {v!r}{_like(v, known)}'


@functools.cache
def _keys(t: Any) -> tuple[dict[str, Any], frozenset[str]]:
    """the keys of a TypedDict with their types, and those that have to be there"""
    fields: dict[str, Any] = {}
    needed: set[str] = set()
    module = vars(sys.modules[__name__])
    for base in reversed(t.__orig_bases__) if hasattr(t, '__orig_bases__') else ():
        if is_typeddict(base):
            more, must = _keys(base)
            fields |= more
            needed |= must
    for k, a in t.__annotations__.items():
        a = eval(a, module) if isinstance(a, str) else a  # (our own annotations)
        fields[k] = get_args(a)[0] if get_origin(a) is NotRequired else a
    return fields, frozenset(needed | (set(t.__required_keys__) & set(fields)))


def _what(v: Any) -> str:
    text = repr(v)
    return text if len(text) < 60 else text[:57] + '...'


def problems(v: Any, t: Any, at: str = '') -> list[str]:
    """where v does not follow the type t: "place: what is wrong" """
    if isinstance(t, type(Point)):  # a name for another type
        return problems(v, t.__value__, at)
    if t is Any:
        return []
    if t is float:
        return [] if type(v) in (float, int) else [f'{at}: {_what(v)} is no number']
    if t in (int, bool, str, dict) or t is type(None):
        return [] if type(v) is t or (t is int and type(v) is bool) else [f'{at}: {_what(v)} is no {t.__name__}']
    origin, args = get_origin(t), get_args(t)
    if origin is Annotated:
        wrong = _named(args[1], v)
        return [f'{at}: {wrong}'] if wrong else []
    if origin is Literal:
        return [] if v in args else [f'{at}: {_what(v)} is none of {", ".join(map(str, args))}{_like(v, args)}']
    if origin in (Union, types.UnionType):
        found = [problems(v, a, at) for a in args]
        if any(not f for f in found):
            return []
        # the alternative that fits best says what is wrong
        shape = [f for a, f in zip(args, found, strict=True) if isinstance(v, dict) == is_typeddict(a)]
        return min(shape or found, key=len)
    if origin is list:
        if not isinstance(v, list | tuple):
            return [f'{at}: {_what(v)} is no list']
        inner = args[0]
        if inner is float and all(type(x) in (float, int) for x in v):  # (millions of them: heights, outlines)
            return []
        return [p for i, x in enumerate(v) for p in problems(x, inner, f'{at}[{i}]')]
    if origin is dict:
        if not isinstance(v, dict):
            return [f'{at}: {_what(v)} is no object']
        out = []
        for k, x in v.items():
            out += [] if args[0] is str else problems(k, args[0], f'{at}.{k}')
            out += problems(x, args[1], f'{at}.{k}')
        return out
    if is_typeddict(t):
        if not isinstance(v, dict):
            return [f'{at}: {_what(v)} is no object']
        fields, needed = _keys(t)
        out = [f'{at}.{k}{UNKNOWN}{_like(k, fields)}' for k in v if k not in fields]
        out += [f'{at}.{k}: is missing' for k in sorted(needed) if k not in v]
        for k, x in v.items():
            if k in fields:
                out += problems(x, fields[k], f'{at}.{k}')
        return out
    raise TypeError(f'no check for {t}')


UNKNOWN = ': there is no such key'


def check[T](v: T, t: Any, what: str, lenient: bool = False) -> T:
    """v itself, or the end of the program with the first things that are wrong. what: the file, for the message.
    lenient: keys that nobody knows are only a warning, for files of other programs, which may be newer"""
    found = [p.removeprefix('.') for p in problems(v, t)]
    if lenient:
        for p in sorted({re.sub(r'\[\d+\]', '[]', p) for p in found if UNKNOWN in p}):
            print(f'WARNING {what}: {p}; it is left aside', flush=True)
        found = [p for p in found if UNKNOWN not in p]
    if found:
        more = f'\n  ... and {len(found) - 12} more' if len(found) > 12 else ''
        sys.exit(f'{what} is not right:\n  ' + '\n  '.join(found[:12]) + more)
    return v
