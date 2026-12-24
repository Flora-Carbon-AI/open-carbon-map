"""Temporary: print the shape of Berkeley's workbook so the reader can be written against it."""
import collections, re, urllib.request, json
import openpyxl
PAGE = "https://gspp.berkeley.edu/berkeley-carbon-trading-project/offsets-database"
UA = {"User-Agent": "open-carbon-map data refresh (github.com/Flora-Carbon-AI/open-carbon-map)"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r:
        return r.read(), dict(r.headers)
html, _ = get(PAGE)
links = re.findall(r'href="([^"]*Voluntary-Registry-Offsets-Database--v(\d{4}-\d{2})[^"]*\.xlsx)"', html.decode("utf8", "replace"))
print(links[:4])
from urllib.parse import urljoin
data, h = get(urljoin(PAGE, links[0][0]))
print(len(data), h.get("Last-Modified"), h.get("Content-Type"))
open("vrod.xlsx", "wb").write(data)
wb = openpyxl.load_workbook("vrod.xlsx", read_only=True)
for ws in wb: print(ws.title, ws.max_row, ws.max_column)
ws = wb["PROJECTS"]
rows = list(ws.iter_rows(values_only=True))
for i in range(6): print(i, [str(x)[:60] for x in rows[i][:22]])
head = rows[3]
print("all headers:", [(i, str(x)) for i, x in enumerate(head) if x is not None and not re.fullmatch(r"\d{4}(\.0)?", str(x))])
body = [r for r in rows[4:] if r[0]]
print(len(body))
by = collections.defaultdict(list)
for r in body: by[r[2]].append(r)
for reg, rs in by.items():
    print("##", reg, len(rs), {str(head[i])[:28]: sum(1 for r in rs if r[i] not in (None, "", "None", "Not provided")) for i in range(17)})
    for r in rs[:2] + rs[-2:]: print("   ", [str(x)[:70] for x in r[:17]])
    print("   statuses", collections.Counter(r[4] for r in rs).most_common(12))
    for i in range(len(head)-25, len(head)):
        if i > 17 and i < len(rs[0]) and not re.fullmatch(r"\d{4}(\.0)?", str(head[i])): print("   tail", i, head[i], str(rs[0][i])[:90])
