import re, sys, tempfile, itertools
from pathlib import Path
from collections import Counter
sys.path.insert(0, "pipeline")
from openmap import vrod
with vrod._open(vrod.PAGE) as r: html = r.read(5_000_000).decode("utf-8", "replace")
links = dict((n, u) for u, n in re.findall(r'href="([^"]*Offsets-Database[^"]*?(v[\d.\-]+\d)[^"/]*\.xlsx)"', html))
print("linked releases:", sorted(links)); 
for a in re.findall(r'<a [^>]*href="([^"]+)"[^>]*>([^<]{0,90})', html):
    if re.search(r"version|previous|archive|xlsx|zenodo|older", " ".join(a), re.I): print("  link:", a)
books = {}
for name, url in sorted(links.items()):
    try:
        rel = vrod.Release(name, vrod.urljoin(vrod.PAGE, url)); p = Path(tempfile.mkdtemp()) / "a.xlsx"; vrod.download(rel, p)
        books[name] = vrod.read_workbook(p, name); print(name, books[name].data_through, len(books[name].records))
    except Exception as e: print(name, type(e).__name__, str(e)[:200])
for (na, a), (nb, b) in itertools.pairwise(sorted(books.items(), key=lambda kv: kv[1].data_through)):
    A = {(r["registry"], r["id"]): r for r in a.records}; B = {(r["registry"], r["id"]): r for r in b.records}
    print("==", na, a.data_through, "->", nb, b.data_through)
    for reg in sorted({k[0] for k in A}):
        ka = {k for k in A if k[0] == reg}; kb = {k for k in B if k[0] == reg}; c = Counter(); facts = 0
        for k in ka & kb:
            x, y = A[k], B[k]; f = [n for n in ("name", "status", "source_type", "methodology", "country", "state", "developer") if x.get(n) and y.get(n) != x.get(n)]
            facts += bool(f); c.update(f)
            for n in ("issued", "retired"):
                p, q = x.get(n) or 0, y.get(n) or 0
                if q != p: c["moved " + n] += 1
                if q < p: c["fell " + n] += 1
                if p > 1000 and q > 3 * p: c["tripled " + n] += 1
        print(f"{reg}: held {len(ka)}, new {len(kb - ka)}, gone {len(ka - kb)}, facts changed on {facts} projects; {dict(c)}")
