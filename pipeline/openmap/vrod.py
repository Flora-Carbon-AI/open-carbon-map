"""Reader of the Voluntary Registry Offsets Database (Berkeley Carbon Trading Project, CC BY 4.0).

The database lists every project of Verra, Gold Standard, Climate Action Reserve, ACR, ART TREES and Isometric. A new
release appears about every two months as an Excel workbook linked from one page. Its licence allows republishing with
a citation, which the registries' own exports do not, so it is the map's project list.
"""
from __future__ import annotations

import datetime as dt
import re
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlsplit

PAGE = "https://gspp.berkeley.edu/berkeley-carbon-trading-project/offsets-database"
HOST = "gspp.berkeley.edu"
USER_AGENT = "open-carbon-map data refresh (+https://github.com/Flora-Carbon-AI/open-carbon-map)"
MAX_BYTES = 80_000_000
SHEET = "PROJECTS"
HEADER_ROW = 4
LAST_COLUMN = 220          # the sheet is formatted out to column 16,000; everything we read sits before this

CITATION = (
    "Quartson, P., Haya, B. K., Bernard, T., Abayo, A., Rong, X., So, I. S., Elias, M. ({year}). Voluntary Registry "
    "Offsets Database {release}. Berkeley Carbon Trading Project, University of California, Berkeley."
)

REGISTRIES = {
    "VCS": "Verra", "GOLD": "Gold Standard", "CAR": "Climate Action Reserve", "ACR": "ACR", "ART": "ART TREES",
    "ISO": "Isometric",
}

# Our field -> the workbook's column title (white space collapsed, lower case). Read by title, never by position.
COLUMNS = {
    "id": "project id", "name": "project name", "registry": "voluntary registry", "status": "voluntary status",
    "scope": "scope", "source_type": "type", "methodology": "methodology / protocol", "country": "country",
    "state": "state", "site": "project site location", "developer": "project developer",
    "issued": "total credits issued", "retired": "total credits retired", "listed": "project listed",
    "registered": "project registered", "yearly": "estimated annual emission reductions", "url": "registry documents", "description": "project description",
}
REQUIRED = ("id", "name", "registry", "status", "source_type", "country", "developer", "issued", "retired", "url")
BLANK = {"", "none", "not provided", "n/a", "na", "-", "unknown"}


class SourceError(Exception):
    """The source cannot be used as it is. The records we already hold stay."""


@dataclass(frozen=True)
class Release:
    name: str                # "v2026-10"
    url: str

    @property
    def order(self) -> tuple[int, int]:
        year, month = re.match(r"v(\d{4})-(\d{2})", self.name).groups()
        return int(year), int(month)


@dataclass(frozen=True)
class Workbook:
    release: str
    data_through: str        # ISO date the workbook itself states
    records: list[dict]


def _open(url: str):
    if urlsplit(url).scheme != "https" or urlsplit(url).hostname != HOST:
        raise SourceError(f"refusing to download from {urlsplit(url).hostname}: only {HOST} over https is used")
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=180)


def latest_release(html: str | None = None) -> Release:
    """The newest release linked from Berkeley's page."""
    if html is None:
        with _open(PAGE) as response:
            html = response.read(5_000_000).decode("utf-8", "replace")
    links = re.findall(r'href="([^"]*Voluntary-Registry-Offsets-Database--(v\d{4}-\d{2})[^"/]*\.xlsx)"', html)
    if not links:
        raise SourceError("Berkeley's page no longer links a workbook the way it did; the reader needs a look")
    releases = [Release(name, urljoin(PAGE, href)) for href, name in links]
    return max(releases, key=lambda r: r.order)


def download(release: Release, target: Path) -> Path:
    with _open(release.url) as response:
        data = response.read(MAX_BYTES + 1)
        expected = response.headers.get("Content-Length")
    if len(data) > MAX_BYTES:
        raise SourceError("the workbook is far larger than usual; not reading it")
    if expected and int(expected) != len(data):
        raise SourceError(f"the download was cut short ({len(data):,} of {int(expected):,} bytes)")
    if not data.startswith(b"PK"):
        raise SourceError("the download is not an Excel workbook")
    target.write_bytes(data)
    return target


def _text(value) -> str | None:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    return None if text.lower() in BLANK else text


def _number(value) -> int:
    try:
        return max(int(round(float(value or 0))), 0)
    except (TypeError, ValueError):
        return 0


def _date(value) -> str | None:
    if isinstance(value, (dt.datetime, dt.date)):
        return value.strftime("%Y-%m-%d")
    match = re.match(r"\d{4}-\d{2}-\d{2}", str(value or ""))
    return match.group(0) if match else None


def _web(value) -> str | None:
    text = _text(value)
    return text if text and re.match(r"https://[^\s<>\"']+$", text) else None


def data_through(rows) -> str:
    """"... through October 31, 2026." on the READ FIRST sheet, as an ISO date."""
    for row in rows:
        for cell in row:
            match = re.search(r"\bthrough ([A-Z][a-z]+ \d{1,2}, \d{4})", str(cell or ""))
            if match:
                return dt.datetime.strptime(match.group(1), "%B %d, %Y").date().isoformat()
    raise SourceError("the workbook does not say which date its data runs to")


def read_rows(rows) -> list[dict]:
    """The PROJECTS sheet (an iterable of tuples, title rows included) as records keyed by our field names."""
    rows = iter(rows)
    header: tuple = ()
    for _ in range(HEADER_ROW):
        header = next(rows, ())
    titles = {re.sub(r"\s+", " ", str(cell)).strip().lower(): i for i, cell in reversed(list(enumerate(header))) if cell}
    missing = [COLUMNS[f] for f in REQUIRED if COLUMNS[f] not in titles]
    if missing:
        raise SourceError("the workbook has lost or renamed columns: " + ", ".join(missing))
    at = {field: titles.get(title) for field, title in COLUMNS.items()}

    def cell(row, field):
        i = at[field]
        return row[i] if i is not None and i < len(row) else None

    records, seen, unknown = [], set(), set()
    for row in rows:
        pid = _text(cell(row, "id"))
        code = _text(cell(row, "registry"))
        if not pid or not code:
            continue
        if code not in REGISTRIES:
            unknown.add(code)
            continue
        if pid in seen:
            raise SourceError(f"project {pid} is listed twice")
        seen.add(pid)
        record = {f: _text(cell(row, f)) for f in ("name", "status", "scope", "source_type", "methodology", "country",
                                                  "state", "site", "developer", "description")}
        record.update(
            id=pid, registry=REGISTRIES[code], issued=_number(cell(row, "issued")),
            retired=_number(cell(row, "retired")), listed=_date(cell(row, "listed")),
            registered=_date(cell(row, "registered")),
            yearly=_number(cell(row, "yearly")) or None, url=_web(cell(row, "url")),
        )
        records.append(record)
    if unknown:
        raise SourceError("the workbook has a registry the map does not know: " + ", ".join(sorted(unknown)))
    return records


def read_workbook(path: Path, release: str) -> Workbook:
    import zipfile

    import openpyxl

    try:
        book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except (zipfile.BadZipFile, KeyError, ValueError) as error:
        raise SourceError(f"the workbook cannot be opened ({type(error).__name__})") from None
    if SHEET not in book.sheetnames or "READ FIRST" not in book.sheetnames:
        raise SourceError(f"the workbook has no {SHEET} or READ FIRST sheet")
    through = data_through(book["READ FIRST"].iter_rows(max_col=3, values_only=True))
    return Workbook(release, through, read_rows(book[SHEET].iter_rows(max_col=LAST_COLUMN, values_only=True)))
