import re, copy

TOK = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')


def parse(s):
    stack = [[]]
    for m in TOK.finditer(s):
        t = m.group(0)
        if t == '(':
            stack.append([])
        elif t == ')':
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(t)
    return stack[0][0]


def dump(x, ind=0):
    if not isinstance(x, list):
        return x
    if all(not isinstance(e, list) for e in x):
        return '\t' * ind + '(' + ' '.join(x) + ')'
    head = []
    i = 0
    while i < len(x) and not isinstance(x[i], list):
        head.append(x[i])
        i += 1
    s = '\t' * ind + '(' + ' '.join(head)
    for e in x[i:]:
        if isinstance(e, list):
            s += '\n' + dump(e, ind + 1)
        else:
            s += ' ' + e
    return s + '\n' + '\t' * ind + ')'


def q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'


def uq(s):
    return s[1:-1] if s.startswith('"') else s


LIBDIR = "C:/Program Files/KiCad/10.0/share/kicad/symbols/"
_cache = {}


RPXDIR = "C:/Rupidex/KiCad/kicad-libs/symbols/"
LOCALDIR = __import__('os').path.join(__import__('os').path.dirname(__file__), '..', 'libs') + '/'


def lib(name):
    """Symbol library lookup: RPX_* -> Rupidex kicad-libs, lcd-adapter-1 -> project libs/, else KiCad."""
    if name not in _cache:
        d = RPXDIR if name.startswith('RPX_') else LOCALDIR if name == 'lcd-adapter-1' else LIBDIR
        _cache[name] = parse(open(d + name + '.kicad_sym', encoding='utf8').read())
    return _cache[name]


def find(libname, sym):
    for e in lib(libname):
        if isinstance(e, list) and e[0] == 'symbol' and uq(e[1]) == sym:
            return e
    raise KeyError(sym)


def flat(libname, sym):
    """Return a flattened (no 'extends') copy of a library symbol."""
    s = copy.deepcopy(find(libname, sym))
    ext = [e for e in s if isinstance(e, list) and e[0] == 'extends']
    if not ext:
        return s
    parent = flat(libname, uq(ext[0][1]))
    pname = uq(parent[1])
    props = {uq(e[1]): e for e in s if isinstance(e, list) and e[0] == 'property'}
    new = ['symbol', q(sym)]
    for e in parent[2:]:
        if isinstance(e, list) and e[0] == 'property' and uq(e[1]) in props:
            new.append(props.pop(uq(e[1])))
        elif isinstance(e, list) and e[0] == 'symbol':
            e = copy.deepcopy(e)
            e[1] = q(sym + uq(e[1])[len(pname):])
            new.append(e)
        else:
            new.append(e)
    idx = max(i for i, e in enumerate(new) if isinstance(e, list) and e[0] == 'property')
    for p in props.values():
        idx += 1
        new.insert(idx, p)
    return new


def pins(s):
    res = []

    def walk(x, unit):
        for e in x:
            if isinstance(e, list):
                if e[0] == 'symbol':
                    u = uq(e[1]).rsplit('_', 2)[-2]
                    walk(e, int(u))
                elif e[0] == 'pin':
                    at = [a for a in e if isinstance(a, list) and a[0] == 'at'][0]
                    nm = [a for a in e if isinstance(a, list) and a[0] == 'name'][0][1]
                    nu = [a for a in e if isinstance(a, list) and a[0] == 'number'][0][1]
                    res.append(dict(unit=unit, type=e[1], name=uq(nm), num=uq(nu),
                                    x=float(at[1]), y=float(at[2]), a=float(at[3]) if len(at) > 3 else 0.0))
    walk(s, 0)
    return res


def prop(s, name):
    for e in s:
        if isinstance(e, list) and e[0] == 'property' and uq(e[1]) == name:
            return uq(e[2])
    return None
