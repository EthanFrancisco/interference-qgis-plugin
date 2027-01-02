"""What is chosen above the pages: a territory, T1 to T5, and a province and town in it. Every tool follows it.

T1 to T5 come from the Territory column of the weekly file, the rest from TERR.PROV.TOWN. Each wedge run saves the area
of every site in the history, and the layers of a run have it in a field, so the map is filtered too.
"""
import collections
import functools
import re

CHOICES = ("T1", "T2", "T3", "T4", "T5")
RADIUS_M = {"T1": 1500, "T2": 1500, "T3": 500, "T4": 500, "T5": 1500}      # of a new site circle
OTHER_RADIUS_M = 1500                         # for a site of which the territory is not known
FIELD = "territory_code"                      # in the layers: " T1 " or, for a source with sites in two, " T1 T2 "
PLACES = "area_code"                          # in the layers: "<T1/PROVINCE//TOWN>", once for each area of its sites
CODES = "interference_toolkit_territories"    # layer property: every code that its rows have
HAS_PLACES = "interference_toolkit_places"    # layer property: "1" when any row has a province

TEAM_RE = re.compile(r"(?<![A-Z])(?:HUA|MGS)(?=$|[^A-Z]|T(?:ERR(?:ITORY)?)?[^A-Z]*\d)")      # TERR.PROV.TOWN can begin with it
CODE_RE = re.compile(r"(?<![A-Z])T(?:ERR(?:ITORY)?)?[\s._-]*0*([1-5])(?!\d)")
NUMBER_RE = re.compile(r"[\s._/-]*0*([1-5])(?!\d)")      # "1.PROVINCE.TOWN"


@functools.lru_cache(maxsize=16384)           # many cells share one text
def parse(area, place=""):
    """'T1' to 'T5', or '' when the texts do not say.
    area = the Territory column, place = TERR.PROV.TOWN, which counts when area does not say T1 to T5."""
    text = TEAM_RE.sub(" ", str(area or "").upper())
    m = CODE_RE.search(text) or NUMBER_RE.match(text)
    return "T" + m.group(1) if m else parse(place) if place else ""


Area = collections.namedtuple("Area", "code province town vendor")
NOWHERE = Area("", "", "", "")
VENDOR_RE = re.compile(r"(?<![A-Z])(HUA|MGS)(?![A-Z])")
SHORT_RE = re.compile(r"[A-Z0-9]{1,3}")
EMPTY = {"NA", "N A", "NONE", "NULL", "BLANK", "UNKNOWN", "TBD"}


def clean(text):
    """A place name in capitals with single spaces, or '' when it says nothing. The signs of PLACES are taken out."""
    text = re.sub(r"[\s_/<>%#|\\]+", " ", re.sub(r"\.(?=\w)", ". ", str(text or ""))).upper().strip(" .,;-")
    return "" if text in EMPTY or not any(c.isalpha() for c in text) else text


@functools.lru_cache(maxsize=16384)
def split_place(place, town=""):
    """(province, town, vendor) from TERR.PROV.TOWN, '' for what it does not say.

    It is written as T1.CODE.VENDOR.PROVINCE.TOWN, and a name can have a dot too. So what comes after the vendor counts,
    and without one what comes after the territory and the short codes. town = the Town column, which settles where a
    province with a dot ends, and which counts when the text has no town."""
    text, town = str(place or "").upper(), clean(town)
    found = VENDOR_RE.search(text.replace("_", " "))
    vendor = found.group(1) if found else ""
    sep = next((s for s in "._/|,;-" if text.count(s) >= 2), next((s for s in "._/|,;-" if s in text), None))
    if sep is None:
        return "", town, vendor
    parts = text.split(sep)
    codes = [n for n, p in enumerate(parts) if VENDOR_RE.fullmatch(p.strip())]
    areas = [n for n, p in enumerate(parts) if CODE_RE.fullmatch(p.strip()) or VENDOR_RE.search(p)]
    if codes and codes[0] < len(parts) - 1:
        rest = parts[codes[0] + 1:]
        if len(rest) > 2 and len(rest[0].strip()) < 3:
            rest = [sep.join(rest[:2])] + rest[2:]        # "N. PROVINCE"
    else:
        rest = parts[:codes[0]] if codes else parts
        if areas and areas[0] == 0 and len(rest) > 1 or not areas and len(rest) > 2:
            rest = rest[1:]                   # the territory, or a region
        while rest and (codes or len(rest) != 2) and SHORT_RE.fullmatch(rest[0].strip()):
            rest = rest[1:]
    if not rest:
        return "", town, vendor
    whole = sep.join(rest)
    ends = re.search(r"%s\s*%s\W*$" % (re.escape(sep), r"\s*".join(map(re.escape, town.split()))), whole) if town else None
    if ends and clean(whole[:ends.start()]):
        return clean(whole[:ends.start()]), town, vendor
    return clean(rest[0]), clean(sep.join(rest[1:])) or town, vendor


def fits(area, chosen, codes=True, provinces=True):
    """Is this area in the chosen (territory, province, town)? codes and provinces: does any area have one?
    Without them there is nothing to choose from, so nothing is hidden."""
    code, province, town = chosen
    return ((not code or not codes or area[0] == code)
            and (not province or not provinces or area[1] == province and (not town or area[2] == town)))


def picker(chosen, areas):
    """A function that says which of these areas are shown."""
    areas = set(areas)
    codes, provinces = any(a[0] for a in areas), any(a[1] for a in areas)
    return lambda area: fits(area, chosen, codes, provinces)


def field_value(codes):
    return " %s " % " ".join(sorted(codes)) if codes else ""


def area_values(areas):
    """What FIELD and PLACES hold for something with sites in these areas."""
    return [field_value({a[0] for a in areas} - {""}), "".join(sorted({"<%s/%s//%s>" % tuple(a[:3]) for a in areas if a[1]}))]


def subset(chosen, known, places=False):
    """The filter for a layer with area_values(). places: does it have PLACES with a province in it?"""
    code, province, town = chosen
    code = code if any(known) else ""
    if province and places:                   # the three must be of one and the same site
        look = "%s/%s//%s" % ("<" + code if code else "", province, town + ">" if town else "")
        return "\"%s\" LIKE '%%%s%%'" % (PLACES, look.replace("'", "''"))
    return "\"%s\" LIKE '%% %s %%'" % (FIELD, code) if code else ""


def mark(layer, areas):
    """Note on a new layer which codes its rows have, and if they have provinces."""
    areas = list(areas)
    layer.setCustomProperty(CODES, " ".join(sorted({a[0] for a in areas} - {""})))
    layer.setCustomProperty(HAS_PLACES, "1" if any(a[1] for a in areas) else "")


class Territory:
    """What is chosen on this computer, and what belongs to it."""

    CHOICE_KEY = "InterferenceToolkit/territory"
    PROVINCE_KEY = "InterferenceToolkit/territory_province"
    TOWN_KEY = "InterferenceToolkit/territory_town"
    UNKNOWN_KEY = "InterferenceToolkit/territory_unknown"
    NO_PROVINCE_KEY = "InterferenceToolkit/territory_no_province"

    def __init__(self, history):
        from qgis.core import QgsSettings
        self.settings = QgsSettings
        self.history = history

        def saved(name):
            return str(QgsSettings().value(name, "") or "")
        choice = saved(self.CHOICE_KEY)
        self.choice = choice if choice in CHOICES else ""
        self.province = saved(self.PROVINCE_KEY)
        self.town = saved(self.TOWN_KEY) if self.province else ""
        # "number of cells|an example of the text", for the cells of the last run without T1 to T5, and without a province
        self.unknown, self.no_province = saved(self.UNKNOWN_KEY), saved(self.NO_PROVINCE_KEY)
        self._known = (None, frozenset(), {})

    # ---------- the choice ----------
    @property
    def chosen(self):
        return self.choice, self.province, self.town

    def choose(self, choice):
        self.choice = choice
        self.tidy()
        self._save()

    def choose_province(self, province):
        self.province, self.town = province, ""
        self._save()

    def choose_town(self, town):
        self.town = town if self.province else ""
        self._save()

    def _save(self):
        for name, value in ((self.CHOICE_KEY, self.choice), (self.PROVINCE_KEY, self.province), (self.TOWN_KEY, self.town)):
            self.settings().setValue(name, value)

    def tidy(self):
        """A province that the territory does not have, or a town that the province does not have, goes back to All."""
        if self.province and self.sites():
            old = self.chosen
            if self.province not in self.provinces():
                self.province = self.town = ""
            elif self.town and self.town not in self.towns():
                self.town = ""
            if self.chosen != old:
                self._save()

    def remember_unknown(self):
        self.settings().setValue(self.UNKNOWN_KEY, self.unknown)
        self.settings().setValue(self.NO_PROVINCE_KEY, self.no_province)

    def label(self, places=True):
        """The choice in words, or ''. places=False: only the territory, for a layer without provinces."""
        return ", ".join(x for x in ((self.town, self.province, self.choice) if places else (self.choice,)) if x)

    # ---------- the sites ----------
    def sites(self):
        """{site key: Area} from the saved runs."""
        return self.history.areas()

    def _look(self):
        """(sites, the codes there are, {(code, province): its towns}). Counted once for each answer of the history."""
        sites = self.sites()
        if self._known[0] is not sites:
            places = {}
            for a in set(sites.values()):
                if a.province:
                    places.setdefault((a.code, a.province), set()).add(a.town)
            self._known = (sites, frozenset(a.code for a in sites.values()) - {""}, places)
        return self._known

    def known(self):
        return self._look()[1]

    def provinces(self):
        """The provinces of the chosen territory."""
        _, codes, places = self._look()
        code = self.choice if codes else ""
        return sorted({p for c, p in places if not code or c == code})

    def towns(self):
        """The towns of the chosen province."""
        _, codes, places = self._look()
        code = self.choice if codes else ""
        return sorted(set().union(*(t for (c, p), t in places.items() if p == self.province and (not code or c == code))) - {""})

    def area(self, bcf):
        from .history import key
        if not self.history.ready("areas"):   # just after a run: a click does not wait for all the sites
            return self.history.area(bcf) or NOWHERE
        return self.sites().get(key(bcf), NOWHERE)

    def radius(self, *sites):
        """The radius of a new circle, from the first of these sites whose territory is known."""
        code = next((a.code for a in map(self.area, sites) if a.code), "")
        return RADIUS_M.get(code, OTHER_RADIUS_M)

    def radii(self, keys):
        """The same for many site keys, each its own."""
        sites = self.sites()
        return [RADIUS_M.get(sites.get(k, NOWHERE).code, OTHER_RADIUS_M) for k in keys]

    def picker(self, areas):
        return picker(self.chosen, areas)

    def filtering(self):
        _, codes, places = self._look()
        return bool(self.choice and codes or self.province and places)

    def rows(self, rows):
        """(the rows of the history to show, how many were left out because their area is not known)"""
        if not self.filtering():
            return rows, 0
        sites, codes, places = self._look()
        codes, places = bool(codes), bool(places)
        keep, unknown = [], 0
        for r in rows:
            area = sites.get(r["site"], NOWHERE)
            if fits(area, self.chosen, codes, places):
                keep.append(r)
            else:                             # would it fit if what is missing were known?
                unknown += fits((area[0] or self.choice, area[1] or self.province,
                                 area[2] or self.town), self.chosen, codes, places)
        return keep, unknown

    # ---------- what people read ----------
    def note(self):
        """(one short line for under the buttons, the whole story for its tooltip). Both '' when nothing is chosen
        or nothing is left out."""
        if not (self.choice or self.province):
            return "", ""
        from .ui.widgets import counted
        story = " ".join(t for t in (self._about_territory(), self._about_places()) if t)
        if self.choice and not self.known():
            return ("The last run had no T1 to T5. Everything is shown." if self.unknown
                    else "Run the wedges once first. Everything is shown."), story
        left = []
        for on, text, name in ((self.choice, self.unknown, "territory"), (self.province, self.no_province, "province")):
            number = text.partition("|")[0]
            if on and number.isdigit():
                left.append("%s without a %s" % (number if left else counted(int(number), "cell"), name))
        return " and ".join(left) + (": only under All." if left else ""), story

    def why_no_provinces(self):
        """For the province list when it is empty."""
        return self._about_places() if not self.provinces() else ""

    def _about_territory(self):
        if not self.choice:
            return ""
        number, _, example = self.unknown.partition("|")
        example = 'for example "%s"' % example[:60] if example else "because it is empty or missing"
        if self.known():
            return ("%s cells of the last run have no T1 to T5 in the Territory column, %s. They show only under All."
                    % (format(int(number), ","), example) if number.isdigit() else "")
        if number:
            return "The last run had no T1 to T5 in the Territory column, %s. Everything is shown." % example
        return "Run the wedges once, so the plugin learns the territory of each site. Until then everything is shown."

    def _about_places(self):
        number, _, example = self.no_province.partition("|")
        if not number.isdigit():
            return ""
        if not self._look()[2]:               # without an example the file has no such column
            return 'No province was found in TERR.PROV.TOWN, for example "%s".' % example[:60] if example else ""
        example = 'for example "%s"' % example[:60] if example else "because it is empty or missing"
        if self.province:
            return ("%s cells of the last run have no province in TERR.PROV.TOWN, %s. They show only under All provinces."
                    % (format(int(number), ","), example))
        return ""

    def apply(self, *args):
        """Filter the layers that the toolkit made. A filter that someone set by hand stays."""
        from qgis.core import QgsProject, QgsVectorLayer
        for layer in QgsProject.instance().mapLayers().values():
            known = str(layer.customProperty(CODES, "") or "").split()
            places = has_places(layer)
            if not (known or places) or not isinstance(layer, QgsVectorLayer) or layer.isEditable():
                continue
            if layer.providerType() == "memory":      # only when a run could not save its file. QGIS can crash on a filter there
                continue
            old, new = layer.subsetString(), subset(self.chosen, known, places)
            if old != new and (not old or old.startswith(('"%s" ' % FIELD, '"%s" ' % PLACES))):
                layer.setSubsetString(new)
                layer.triggerRepaint()


def has_places(layer):
    """Does this layer of a run say the province of its rows? Layers from before 1.8.0 do not."""
    return str(layer.customProperty(HAS_PLACES, "") or "") == "1"
