"""Where a project is, read only from its own record: country, then state, then (in India) district.

Nothing is guessed. A state is taken from the registry's state column, else from the place column, else from the
project's title, else from its description, and always within the project's own country. A name that is also an ordinary
word ("Central", "Western") counts only with "Province", "State" and the like after it. A project that names several
states keeps them all in its record, and is drawn at country level.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"

# Country spellings of the sources that Natural Earth does not list.
COUNTRY_ALIASES = {
    "usa": "US", "us": "US", "united states": "US", "drc": "CD", "dr congo": "CD", "democratic republic of the congo": "CD",
    "congo": "CG", "congo republic": "CG", "republic of congo": "CG", "tanzania": "TZ", "viet nam": "VN",
    "lao pdr": "LA", "lao people s democratic republic": "LA", "laos": "LA", "korea republic of": "KR",
    "republic of korea": "KR", "south korea": "KR", "turkiye": "TR", "turkey": "TR", "russian federation": "RU",
    "swaziland": "SZ", "eswatini": "SZ", "cabo verde": "CV", "cape verde": "CV", "czech republic": "CZ",
    "timor leste": "TL", "east timor": "TL", "bolivia plurinational state of": "BO",
    "venezuela bolivarian republic of": "VE", "iran islamic republic of": "IR", "syrian arab republic": "SY",
    "syria": "SY", "mainland china": "CN", "hong kong": "HK", "bahamas": "BS", "gambia": "GM", "micronesia": "FM",
    "congo democratic republic of": "CD", "congo the democratic republic of the": "CD", "north macedonia republic of": "MK",
    "tanzania united republic of": "TZ", "burma": "MM", "myanmar burma": "MM", "cote d ivoire": "CI", "ivory coast": "CI", "north macedonia": "MK",
    "mayotte": "FR", "reunion": "FR", "french guiana": "FR", "martinique": "FR", "guadeloupe": "FR",
}

# State names that are ordinary words, compass points or a country's own name in many titles.
_NEEDS_SUFFIX = {
    "central", "centre", "center", "centro", "east", "eastern", "west", "western", "north", "northern", "south",
    "southern", "coast", "coastal", "capital", "federal", "est", "ouest", "nord", "sud", "norte", "sur", "sul", "sud est",
    "north eastern", "north western", "south eastern", "south western", "north east", "north west", "south east",
    "south west", "upper east", "upper west", "highlands", "lakes", "savannah", "savanes", "plateau", "plateaux", "island",
    "islands", "valley", "delta", "bay", "river", "rivers", "union", "libertad", "la libertad", "progreso", "paz", "la paz",
    "colon", "victoria", "santa cruz", "san jose", "san juan", "san martin", "vale", "marche", "midlands", "metropolitan",
    "atlantic", "pacific", "bamboo", "gold", "sofia", "van", "sava", "nan", "lot", "ain", "var", "nor", "bar", "may",
    "man", "tak", "trat", "phu tho", "lead", "zon", "sun", "maritime", "equateur", "cross river", "benue", "niger",
    "chaco", "mountain", "bissau", "rio branco", "hope", "enterprise", "salt", "para", "ordu", "batman", "mus", "kars", "agri", "usak", "bolu", "loess", "bengo",
}
_SUFFIX = (r"(?:\s+(?:province|provincia|state|estado|region|regiao|district|county|prefecture|governorate|"
           r"department|departamento|oblast|autonomous region|municipality))")
# "Mississippi River Valley" and "Magdalena basin" name a landscape, not the state.
_LANDSCAPE = r"(?:\s+(?:river|rio|alluvial|valley|basin|delta|middle basin))"
# "... by Gujarat Ambuja Exports Ltd." names the company, not the place.
_COMPANY = re.compile(r"\b(?:by|of|for|at) (?:m s )?(?:[a-z0-9]+ ){0,8}?(?:ltd|limited|pvt|private limited|inc|llp|gmbh|corporation)\b")
_PREFIX = r"(?:(?:province|state|estado|region|departamento|department|provincia)\s+(?:of|de|do|da|du|del)\s+)"

# Common spellings of Indian states that the reference lists lack.
_INDIA_SPELLINGS = {
    "Tamil Nadu": ["tamilnadu", "tamil nad"], "Maharashtra": ["maharastra", "maharasthra", "maharshtra"],
    "Odisha": ["orissa", "odisa"], "Uttar Pradesh": ["uttarpradesh", "u p"], "Madhya Pradesh": ["madhyapradesh", "madya pradesh"],
    "Andhra Pradesh": ["andhrapradesh", "andra pradesh"], "Himachal Pradesh": ["himachalpradesh"],
    "Uttarakhand": ["uttaranchal", "uttrakhand", "uttarkhand"], "Chhattisgarh": ["chattisgarh", "chhatisgarh", "chattishgarh"],
    "Jammu and Kashmir": ["jammu kashmir", "j k"], "West Bengal": ["westbengal", "sundarban", "sundarbans", "sunderban", "sunderbans"],
    "Telangana": ["telengana"], "Puducherry": ["pondicherry"], "Rajasthan": ["rajastan"], "Karnataka": ["karnatak"],
    "Gujarat": ["gujrat", "kutch", "kachchh"], "Delhi": ["new delhi"],
}


def fold(text: str | None) -> str:
    """Lower case, no accents, every run of other characters one space."""
    plain = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", plain.lower()).strip()


@dataclass(frozen=True)
class Place:
    states: tuple[str, ...] = ()
    district: str | None = None
    basis: str | None = None                     # "state column", "place column", "title" or "description"
    point: tuple[float, float] | None = None     # centre of the district or of the only state named
    districts: tuple[str, ...] = ()              # every district named (India), also when there are several


class Gazetteer:
    def __init__(self, places: dict | None = None):
        places = places or json.loads((DATA / "places.json").read_text(encoding="utf-8"))
        self.by_iso = {}
        self._names: dict[str, str] = {}
        for c in places["countries"]:
            if c["iso2"]:
                self.by_iso.setdefault(c["iso2"], c)
                for name in c["names"]:
                    self._names.setdefault(fold(name), c["iso2"])
        self._names.update({k: v for k, v in COUNTRY_ALIASES.items() if v in self.by_iso})
        self._states: dict[str, dict[str, dict]] = {}
        self._codes: dict[tuple[str, str], dict] = {}
        for s in places["states"]:
            table = self._states.setdefault(s["iso2"], {})
            for name in {s["name"], *s["names"]}:
                key = fold(name)
                if len(key) >= 3 and key not in self._country_words(s["iso2"]):
                    table.setdefault(key, s)
            for code in (s.get("code"), s.get("postal")):
                if code:
                    self._codes.setdefault((s["iso2"], code.upper()), s)
        india = {fold(s["name"]): s for s in self._states.get("IN", {}).values()}
        for name, spellings in _INDIA_SPELLINGS.items():
            for spelling in spellings:
                if fold(name) in india:
                    self._states["IN"].setdefault(spelling, india[fold(name)])
        self._districts = self._india_districts(places["india_districts"], india)
        self._patterns = {iso: self._pattern(table) for iso, table in self._states.items() if table}
        self._district_pattern = self._pattern(self._districts) if self._districts else None

    def _country_words(self, iso2: str) -> set[str]:
        return {fold(n) for n in self.by_iso.get(iso2, {}).get("names", [])}

    @staticmethod
    def _india_districts(rows: list[dict], india: dict[str, dict]) -> dict[str, dict]:
        """name -> district, only where the name belongs to one district and is not itself a state's name."""
        table: dict[str, dict | None] = {}
        for row in rows:
            state = india.get(re.sub(r"^(national capital territory|union territory|state) of ", "", fold(row["state"])))
            if not state:
                continue
            for name in row["names"]:
                key = re.sub(r" (district|zila|zilla)$", "", fold(name))
                if len(key) < 4 or key in india or key in _NEEDS_SUFFIX:
                    continue
                held = table.get(key, {"name": row["name"], "state": state})
                same = held is not None and held["name"] == row["name"] and held["state"] is state
                table[key] = {"name": fold(row["name"]).title(), "state": state, "lon": row["lon"], "lat": row["lat"],
                              "_raw": row["name"]} if key not in table else (table[key] if same or (
                                  table[key] and table[key]["_raw"] == row["name"] and table[key]["state"] is state) else None)
        return {k: v for k, v in table.items() if v}

    @staticmethod
    def _pattern(table: dict) -> re.Pattern:
        names = sorted(table, key=len, reverse=True)          # the longest name wins: "West Virginia" before "Virginia"
        return re.compile(r"\b(" + "|".join(map(re.escape, names)) + r")\b")

    def country(self, name: str | None) -> dict | None:
        iso2 = self._names.get(fold(name)) if name else None
        return self.by_iso.get(iso2) if iso2 else None

    def _find_states(self, iso2: str, text: str) -> list[dict]:
        pattern, folded, found = self._patterns.get(iso2), fold(text), []
        if not pattern or not folded:
            return []
        for match in pattern.finditer(folded):
            name = match.group(1)
            if name in _NEEDS_SUFFIX and not (re.match(_SUFFIX, folded[match.end():])
                                              or re.search(_PREFIX + "$", folded[:match.start()])):
                continue
            if re.match(_LANDSCAPE, folded[match.end():]):
                continue
            state = self._states[iso2][name]
            if state not in found:
                found.append(state)
        return found

    def _find_districts(self, text: str) -> list[dict]:
        folded, found = fold(text), []
        for match in self._district_pattern.finditer(folded) if self._district_pattern and folded else ():
            district = self._districts[match.group(1)]
            if district not in found:
                found.append(district)
        return found

    def _state_column(self, iso2: str, text: str) -> list[dict]:
        found = []
        for part in re.split(r"[,;/&]|\band\b", text):
            state = self._codes.get((iso2, part.strip().upper()))
            for hit in [state] if state else self._find_states(iso2, part):
                if hit not in found:
                    found.append(hit)
        return found

    def _read(self, iso2: str, text: str, column: bool) -> tuple[list[dict], list[dict]]:
        states = self._state_column(iso2, text) if column else self._find_states(iso2, text)
        districts = self._find_districts(text) if iso2 == "IN" else []
        if states:
            districts = [d for d in districts if d["state"] in states]
        else:
            for d in districts:
                if d["state"] not in states:
                    states.append(d["state"])
        return states, districts

    def place(self, iso2: str | None, state: str | None = None, site: str | None = None, title: str | None = None,
              description: str | None = None) -> Place:
        if not iso2 or iso2 not in self._patterns:
            return Place()
        for basis, text in (("state column", state), ("place column", site), ("title", title), ("description", description)):
            if not text:
                continue
            if basis == "title":
                text = _COMPANY.sub(" ", fold(text))
            states, districts = self._read(iso2, text, column=basis == "state column")
            # A description can name other places (a developer's office, a neighbouring state): only a single one counts.
            if not states or (basis == "description" and len(states) > 1):
                continue
            if basis != "description" and iso2 == "IN" and len(states) == 1 and not districts:
                more = [d for d in self._find_districts(" ".join(filter(None, (site, title)))) if d["state"] in states]
                districts = more if len(more) == 1 else []
            district = districts[0] if len(districts) == 1 and len(states) == 1 else None
            spot = district or (states[0] if len(states) == 1 else None)
            return Place(tuple(s["name"] for s in states), district["name"] if district else None, basis,
                         (spot["lon"], spot["lat"]) if spot else None, tuple(d["name"] for d in districts))
        return Place()
