"""An exact cache on disk, for builds many processes repeat.

    import diskcache as dc
    g = dc.cached("shapely", [dc.file_bytes(svg), dc.source(__file__), args],
                  lambda: expensive_read(svg))
    m = dc.cached("trimesh", [dc.file_stat(*shells), dc.source(__file__)],
                  lambda: expensive_mesh())

WHY. One iteration of a fixture set is many processes - every generator, a
freeze check, several previews - and each re-does the same expensive work
on inputs that did not change. Memoising inside one process does not help
the next.

THE KEY is everything the result depends on, and nothing else:

  file_bytes(p)   the input's CONTENT - a file rewritten unchanged is a hit
  file_stat(p)    name, size and mtime - for large inputs (big meshes) where
                  hashing the bytes every run would cost more than it saves
  source(p)       the code that interprets the input; change how a thing is
                  read and every entry made by the old code is stale
  anything else   arguments, repr()'d

EXACT. shapely geometry is stored as WKB, meshes as float64/int64 arrays -
a hit is the same geometry bit for bit, so a cached run's output matches an
uncached one's. Prove it once: run with and without, and compare outputs
(NO_CACHE=1 bypasses every cache). Writes are atomic (temp file + rename),
so processes running in parallel never read half an entry.

Stored under <repo>/tmp/.cache/<kind>/ - the repo being the first parent
holding a .git, so it is gitignored with tmp/.
"""
import hashlib
import os
import pathlib
import pickle


def _root():
    here = pathlib.Path.cwd().resolve()
    for p in (here, *here.parents):
        if (p / ".git").exists():
            return p / "tmp" / ".cache"
    return here / ".cache"


def file_bytes(p):
    return b"B" + hashlib.sha1(pathlib.Path(p).read_bytes()).digest()


def file_stat(*ps):
    out = []
    for p in ps:
        st = pathlib.Path(p).stat()
        out.append(f"{pathlib.Path(p).name}:{st.st_size}:{st.st_mtime_ns}")
    return ("S" + ";".join(out)).encode()


def source(p):
    return file_bytes(p)


def _key(parts):
    h = hashlib.sha1()
    for x in parts:
        h.update(x if isinstance(x, bytes) else repr(x).encode())
        h.update(b"\0")
    return h.hexdigest()


def _dump(kind, value):
    if kind == "shapely":
        from shapely import wkb
        return wkb.dumps(value)
    if kind == "trimesh":
        import io
        import numpy as np
        buf = io.BytesIO()
        np.savez(buf, v=np.asarray(value.vertices, dtype="float64"),
                 f=np.asarray(value.faces, dtype="int64"))
        return buf.getvalue()
    return pickle.dumps(value)


def _load(kind, data):
    if kind == "shapely":
        from shapely import wkb
        return wkb.loads(data)
    if kind == "trimesh":
        import io
        import numpy as np
        import trimesh
        z = np.load(io.BytesIO(data))
        return trimesh.Trimesh(z["v"], z["f"], process=False)
    return pickle.loads(data)


def cached(kind, key_parts, build):
    """build() once per key, ever; kind is 'shapely', 'trimesh' or 'pickle'.
    None is never cached - a build that could not run should run again."""
    if os.environ.get("NO_CACHE"):
        return build()
    f = _root() / kind / (_key(key_parts) + ".bin")
    if f.is_file():
        return _load(kind, f.read_bytes())
    value = build()
    if value is not None:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_bytes(_dump(kind, value))
        os.replace(tmp, f)
    return value
