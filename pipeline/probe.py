"""Temporary: second look at Berkeley's workbook (place, date and link columns)."""
import collections, re, urllib.request
from urllib.parse import urljoin
import openpyxl
PAGE = "https://gspp.berkeley.edu/berkeley-carbon-trading-project/offsets-database"
UA = {"User-Agent": "open-carbon-map data refresh (github.com/Flora-Carbon-AI/open-carbon-map)"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r: return r.read()
link = re.findall(r'href="([^"]*Voluntary-Registry-Offsets-Database--v(\d{4}-\d{2})[^"]*\.xlsx)"', get(PAGE).decode("utf8", "replace"))[0][0]
open("vrod.xlsx", "wb").write(get(urljoin(PAGE, link)))
wb = openpyxl.load_workbook("vrod.xlsx", read_only=True)
rows = list(wb["PROJECTS"].iter_rows(max_col=170, values_only=True))
head = [re.sub(r"\s+", " ", str(h or "")).strip() for h in rows[3]]
body = [r for r in rows[4:] if r[0]]
E = (None, "", "None", "Not provided", "-")
cols = [i for i in list(range(17)) + [22] + list(range(116, 133)) + list(range(164, 168))]
by = collections.defaultdict(list)
for r in body: by[r[2]].append(r)
for reg, rs in by.items():
    print("##", reg, len(rs), {head[i][:22]: sum(1 for r in rs if r[i] not in E) for i in cols if any(r[i] not in E for r in rs)})
    r = next((x for x in rs if x[4] and "egister" in str(x[4])), rs[0])
    print("   ", {head[i][:22]: str(r[i])[:140] for i in cols if r[i] not in E})
print("types", collections.Counter((r[5], r[6]) for r in body).most_common(150))
print("countries", collections.Counter(r[11] for r in body).most_common(200))
for reg in ("VCS", "GOLD", "ISO"):
    print("statuses", reg, collections.Counter(r[4] for r in by[reg]).most_common(40))
    print("states", reg, collections.Counter(r[12] for r in by[reg]).most_common(30))
print("india states", collections.Counter((r[2], r[12]) for r in body if r[11] == "India").most_common(80))
print("id shapes", collections.Counter(re.sub(r"\d", "9", str(r[0])) for r in body).most_common(30))
print("added", collections.Counter(str(r[167])[:10] for r in body).most_common(12))
print("dupe ids", [k for k, n in collections.Counter(r[0] for r in body).items() if n > 1][:20])
ws = wb["READ FIRST"]
for r in ws.iter_rows(max_col=2, values_only=True):
    if any(r): print("RF", [str(x)[:700] for x in r if x])
ws = wb["Column Descriptions"]
for r in ws.iter_rows(max_col=6, values_only=True):
    if any(r): print("CD", [str(x)[:300] for x in r if x])
