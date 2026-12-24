"""The refresh on small made-up workbooks: reading, matching, holding back a bad list, and never losing good records."""
import datetime as dt
import json
import sys
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import refresh  # noqa: E402
from openmap import vrod  # noqa: E402
from openmap.compare import compare_registry, record_key  # noqa: E402
from openmap.places import Gazetteer  # noqa: E402
from openmap.types import PROJECT_TYPES, TYPE_MAP, project_type  # noqa: E402

TITLES = ["Project ID", "Project Name", "Voluntary Registry", "ARB / WA \nProject", "Voluntary Status", "Scope", "Type",
          "Methodology / Protocol", "Country", "State", "Project Site Location", "Project Developer",
          "Total Credits \nIssued", "Total Credits \nRetired", "Project Listed", "Project Registered ",
          "Registry Documents", "Project Description"]


@pytest.fixture(scope="module")
def places():
    return Gazetteer()


def row(pid, code="VCS", name="Wind farm", status="Registered", kind="Wind", country="India", state=None, site=None,
        developer="A Ltd", issued=10, retired=1, url="https://registry.verra.org/x", description=None):
    return [pid, name, code, "No", status, "Renewable Energy", kind, "ACM0002", country, state, site, developer, issued,
            retired, dt.datetime(2024, 1, 24), None, url, description]


def workbook(path, rows, titles=TITLES, through="October 31, 2026"):
    book = openpyxl.Workbook()
    first = book.active
    first.title = "READ FIRST"
    first.append([f"This version of the database contains all projects, issuances, and retirements through {through}."])
    sheet = book.create_sheet("PROJECTS")
    for _ in range(3):
        sheet.append(["Voluntary Registry Offsets Database"])
    sheet.append(titles)
    for r in rows:
        sheet.append(r)
    book.save(path)
    return path


def many(n, start=1, **kw):
    return [row(f"VCS{i}", status="Registered" if i % 2 else "Listed", **kw) for i in range(start, start + n)]


def go(tmp_path, *extra, book=None, release="v2026-10", today="2026-12-24"):
    args = ["--map-file", str(tmp_path / "map.geojson"), "--status-file", str(tmp_path / "status.json"),
            "--log-dir", str(tmp_path / "log"), "--today", today, *extra]
    if book:
        args += ["--workbook", str(book), "--release", release]
    return refresh.main(args)


def start(tmp_path, features=(), metadata=None):
    data = {"type": "FeatureCollection", "metadata": metadata or {"offsetsdb_date": "2026-06-01"}, "features": list(features)}
    (tmp_path / "map.geojson").write_text(json.dumps(data))


def load(tmp_path):
    return json.loads((tmp_path / "map.geojson").read_text())


def full(n=40, **kw):
    """A workbook's rows with every registry the source covers."""
    return many(n, **kw) + [row("GS7", "GOLD"), row("CAR9", "CAR", country="United States", state="OREGON"),
                            row("ACR0425", "ACR", country="United States", state="US-NC"), row("ART0101", "ART", country="Guyana"),
                            row("ISOprj_1A", "ISO", kind="Biochar")]


# --- finding and reading the source ---------------------------------------------------------------------------

def test_newest_release_is_picked_whatever_the_order_on_the_page():
    html = "".join(f'<a href="/assets/uploads/page/Voluntary-Registry-Offsets-Database--{v}.xlsx">x</a>'
                   for v in ("v2026-08", "v2026-10", "v2025-12-year-end"))
    found = vrod.latest_release(html)
    assert (found.name, found.url.split("/")[2]) == ("v2026-10", "gspp.berkeley.edu")


def test_a_page_without_the_link_is_an_error_not_an_empty_list():
    with pytest.raises(vrod.SourceError):
        vrod.latest_release("<html>moved</html>")


def test_only_berkeley_is_downloaded_from(tmp_path):
    with pytest.raises(vrod.SourceError, match="refusing"):
        vrod.download(vrod.Release("v2026-10", "https://example.com/a.xlsx"), tmp_path / "x")


def test_columns_are_found_by_title_wherever_they_are(tmp_path):
    order = list(reversed(range(len(TITLES))))
    rows = [[r[i] for i in order] for r in full()]
    book = vrod.read_workbook(workbook(tmp_path / "a.xlsx", rows, [TITLES[i] for i in order]), "v2026-10")
    first = book.records[0]
    assert (first["id"], first["registry"], first["issued"], first["listed"]) == ("VCS1", "Verra", 10, "2024-01-24")
    assert book.data_through == "2026-10-31"


def test_a_lost_column_a_repeat_and_an_unknown_registry_stop_the_read(tmp_path):
    with pytest.raises(vrod.SourceError, match="project developer"):
        vrod.read_workbook(workbook(tmp_path / "a.xlsx", full(), [t if "Developer" not in t else "Owner" for t in TITLES]), "v")
    with pytest.raises(vrod.SourceError, match="listed twice"):
        vrod.read_workbook(workbook(tmp_path / "b.xlsx", [row("VCS1"), row("VCS1")]), "v")
    with pytest.raises(vrod.SourceError, match="does not know"):
        vrod.read_workbook(workbook(tmp_path / "c.xlsx", [row("X1", "NEW")]), "v")


# --- ids, types, places ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("registry, old, new", [
    ("Gold Standard", "GLD13193", "GS13193"), ("ACR", "ACR425", "ACR0425"), ("ART TREES", "ART115", "ART0115"),
    ("Verra", "VCS3668", "VCS3668"),
])
def test_old_and_new_ids_are_the_same_project(registry, old, new):
    assert record_key({"registry": registry, "id": old}) == record_key({"registry": registry, "id": new})


def test_isometric_matches_on_its_project_link():
    old = {"registry": "Isometric", "id": "ISOF5X7", "url": "https://to.isometric.com/prj_1H502CZZH1S0VMYW"}
    assert record_key(old) == record_key({"registry": "Isometric", "id": "prj_1H502CZZH1S0VMYW"})


def test_verra_compliance_ids_do_not_collide():
    assert record_key({"registry": "Verra", "id": "VCSOPR10"}) != record_key({"registry": "Verra", "id": "VCS10"})


def test_every_type_maps_onto_the_shared_list():
    assert set(TYPE_MAP.values()) <= set(PROJECT_TYPES)
    assert project_type("Biomass Carbon Removal & Storage") == ("direct_air_capture_storage", True)
    assert project_type("New Mangrove Thing") == ("wetland_blue_carbon", False)


@pytest.mark.parametrize("iso2, kw, states, district", [
    ("US", {"state": "US-NC"}, ("North Carolina",), None),
    ("US", {"state": "ARKANSAS, LOUISIANA"}, ("Arkansas", "Louisiana"), None),
    ("US", {"title": "Reforestation in the Mississippi River Valley"}, (), None),
    ("IN", {"title": "Wind power project at Tamilnadu"}, ("Tamil Nadu",), None),
    ("IN", {"title": "Bundled wind project in Jaisalmer"}, ("Rajasthan",), "Jaisalmer"),
    ("IN", {"title": "Biomass project by Gujarat Ambuja Exports Ltd."}, (), None),
    ("IN", {"title": "ARR in Assam and Meghalaya"}, ("Assam", "Meghalaya"), None),
    ("IN", {"description": "The company is based in Gujarat and works in Kerala."}, (), None),
    ("KE", {"title": "Central water project"}, (), None),
    ("KE", {"title": "Cookstoves in Western Province"}, ("Western",), None),
    (None, {"title": "Shipping"}, (), None),
])
def test_places_come_only_from_the_record(places, iso2, kw, states, district):
    found = places.place(iso2, **kw)
    assert (found.states, found.district) == (states, district)
    assert (found.point is not None) == (len(states) == 1)


def test_australia_is_australia(places):
    assert places.country("Australia")["name"] == "Australia"
    assert places.country("DRC")["iso2"] == "CD" and places.country("International") is None


# --- comparing and holding back ----------------------------------------------------------------------------------

def props(i, **kw):
    return {"id": f"VCS{i}", "registry": "Verra", "name": f"P{i}", "country": "India", "developer": "D",
            "status": "Listed", **kw}


def test_new_changed_and_gone_are_told_apart():
    old = [props(i) for i in range(1, 101)]
    new = [props(i, status="Registered" if i == 5 else "Listed") for i in range(2, 103)]
    change = compare_registry("Verra", old, new, "s", "2026-10-31")
    assert ([r["id"] for r in change.new], [r["id"] for r in change.gone]) == (["VCS101", "VCS102"], ["VCS1"])
    assert change.changed == [{"id": "VCS5", "name": "P5", "fields": {"status": ["Listed", "Registered"]}}]
    assert change.decision == "updated"


@pytest.mark.parametrize("new, why", [
    ([], "no projects"),
    ([props(i) for i in range(1, 60)], "cut-off"),
    ([props(i, country=None) for i in range(1, 101)], "lost their country"),
    ([props(i, developer=None) for i in range(1, 101)], "lost their developer"),
])
def test_a_damaged_list_is_held(new, why):
    change = compare_registry("Verra", [props(i) for i in range(1, 101)], new, "s", "2026-10-31")
    assert change.decision == "held" and why in " ".join(change.reasons)


# --- the whole run -------------------------------------------------------------------------------------------------

def test_a_good_release_replaces_the_records_and_keeps_what_it_does_not_cover(tmp_path):
    cercarbono = {"type": "Feature", "geometry": None, "properties": {
        "id": "CCB22", "name": "Arlequín", "registry": "Cercarbono", "type": "other", "precision": "none"}}
    start(tmp_path, [cercarbono])
    assert go(tmp_path, book=workbook(tmp_path / "a.xlsx", full())) == 0
    data = load(tmp_path)
    by_id = {f["properties"]["id"]: f["properties"] for f in data["features"]}
    assert by_id["CCB22"]["as_of"] == "2026-06-01" and by_id["VCS1"]["as_of"] == "2026-10-31"
    assert by_id["CAR9"]["state"] == "Oregon" and "prj_1A" in by_id
    assert data["metadata"]["registries"]["Verra"] == 40 and data["metadata"]["as_of"]["Cercarbono"] == "2026-06-01"
    assert json.loads((tmp_path / "status.json").read_text())["projects"] == 46


def test_the_same_release_again_changes_nothing_but_the_check_date(tmp_path):
    start(tmp_path)
    book = workbook(tmp_path / "a.xlsx", full())
    go(tmp_path, book=book)
    before = (tmp_path / "map.geojson").read_bytes()
    assert go(tmp_path, book=book, today="2027-01-07") == 0
    assert (tmp_path / "map.geojson").read_bytes() == before
    assert json.loads((tmp_path / "status.json").read_text())["checked_on"] == "2027-01-07"


def test_a_half_empty_release_never_replaces_good_records(tmp_path):
    start(tmp_path)
    go(tmp_path, book=workbook(tmp_path / "a.xlsx", full(100)))
    code = go(tmp_path, book=workbook(tmp_path / "b.xlsx", full(50), through="December 31, 2026"), release="v2026-12")
    data = load(tmp_path)
    assert code == 3
    assert data["metadata"]["registries"]["Verra"] == 100
    assert data["metadata"]["as_of"] == {"Verra": "2026-10-31", "ACR": "2026-12-31", "ART TREES": "2026-12-31",
                                         "Climate Action Reserve": "2026-12-31", "Gold Standard": "2026-12-31",
                                         "Isometric": "2026-12-31"}
    assert "Held back" in (tmp_path / "log" / "2026-12-24-2.md").read_text()


def test_a_second_run_on_one_day_keeps_the_first_report(tmp_path):
    start(tmp_path)
    book = workbook(tmp_path / "a.xlsx", full())
    go(tmp_path, book=book)
    first = (tmp_path / "log" / "2026-12-24.md").read_text()
    go(tmp_path, "--force", book=book)
    assert (tmp_path / "log" / "2026-12-24.md").read_text() == first and "New projects" in first
    assert sorted(p.name for p in (tmp_path / "log").iterdir()) == [
        "2026-12-24-2.json", "2026-12-24-2.md", "2026-12-24.json", "2026-12-24.md"]


@pytest.mark.parametrize("damage", ["not a workbook", "older"])
def test_an_unusable_file_leaves_everything_as_it_was(tmp_path, damage):
    start(tmp_path)
    go(tmp_path, book=workbook(tmp_path / "a.xlsx", full()))
    before = (tmp_path / "map.geojson").read_bytes()
    bad = tmp_path / "b.xlsx"
    if damage == "older":
        workbook(bad, full(), through="June 30, 2026")
    else:
        bad.write_bytes(b"<html>maintenance</html>")
    assert go(tmp_path, book=bad, release="v2026-12") == 1
    assert (tmp_path / "map.geojson").read_bytes() == before


def test_a_dry_run_writes_no_records(tmp_path):
    start(tmp_path)
    before = (tmp_path / "map.geojson").read_bytes()
    assert go(tmp_path, "--dry-run", book=workbook(tmp_path / "a.xlsx", full())) == 0
    assert (tmp_path / "map.geojson").read_bytes() == before and not (tmp_path / "log").exists()
