"""The territory choice above the pages: All, or one of T1 to T5. Every tool follows it.

T1 to T5 come from the Territory column of the weekly file. Each wedge run saves the territory of every site in the
history, and the layers of a run have it in a field, so the map is filtered too.
"""
import functools
import re

CHOICES = ("T1", "T2", "T3", "T4", "T5")
RADIUS_M = {"T1": 1500, "T2": 1500, "T3": 500, "T4": 500, "T5": 1500}      # of a new site circle
OTHER_RADIUS_M = 1500                         # for a site of which the territory is not known
FIELD = "territory_code"                      # in the layers: " T1 " or, for a source with sites in two, " T1 T2 "
CODES = "interference_toolkit_territories"    # layer property: every code that its rows have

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


def shown(code, choice, known):
    """Is something with this code shown? known: every code there is. Without any there is nothing to choose from."""
    return not choice or code == choice or not any(known)


def field_value(codes):
    return " %s " % " ".join(sorted(codes)) if codes else ""


def subset(choice, known):
    """The filter for a layer whose FIELD holds field_value()."""
    return "\"%s\" LIKE '%% %s %%'" % (FIELD, choice) if choice and any(known) else ""


def mark(layer, codes):
    """Note on a new layer which codes its rows have."""
    layer.setCustomProperty(CODES, " ".join(sorted(set(codes) - {""})))


class Territory:
    """What is chosen on this computer, and what belongs to it."""

    CHOICE_KEY = "InterferenceToolkit/territory"
    UNKNOWN_KEY = "InterferenceToolkit/territory_unknown"

    def __init__(self, history):
        from qgis.core import QgsSettings
        self.settings = QgsSettings
        self.history = history
        choice = str(QgsSettings().value(self.CHOICE_KEY, "") or "")
        self.choice = choice if choice in CHOICES else ""
        # "number of cells|an example of the text", for the cells of the last run that don't say T1 to T5
        self.unknown = str(QgsSettings().value(self.UNKNOWN_KEY, "") or "")
        self._codes = (None, frozenset())

    def choose(self, choice):
        self.choice = choice
        self.settings().setValue(self.CHOICE_KEY, choice)

    def remember_unknown(self):
        self.settings().setValue(self.UNKNOWN_KEY, self.unknown)

    def sites(self):
        """{site key: code} from the saved runs."""
        return self.history.territories()

    def radius(self, *sites):
        """The radius of a new circle, from the first of these sites whose territory is known."""
        from .history import key
        codes = self.sites()
        code = next((codes[key(s)] for s in sites if key(s) in codes), "")
        return RADIUS_M.get(code, OTHER_RADIUS_M)

    def known(self):
        sites = self.sites()
        if self._codes[0] is not sites:
            self._codes = (sites, frozenset(sites.values()))
        return self._codes[1]

    def filtering(self):
        return bool(self.choice and self.known())

    def rows(self, rows):
        """(the rows of the history to show, how many were left out because their territory is not known)"""
        if not self.filtering():
            return rows, 0
        sites = self.sites()
        return ([r for r in rows if sites.get(r["site"]) == self.choice],
                sum(1 for r in rows if r["site"] not in sites))

    def message(self):
        """What to say under the buttons, or ''."""
        if not self.choice:
            return ""
        number, _, example = self.unknown.partition("|")
        example = 'for example "%s"' % example[:60] if example else "because it is empty or missing"
        if self.filtering():
            return ("%s cells of the last run have no T1 to T5 in the Territory column, %s. They show only under All."
                    % (format(int(number), ","), example) if number.isdigit() else "")
        if number:
            return "The last run had no T1 to T5 in the Territory column, %s. Everything is shown." % example
        return "Run the wedges once, so the plugin learns the territory of each site. Until then everything is shown."

    def apply(self, *args):
        """Filter the layers that the toolkit made. A filter that someone set by hand stays."""
        from qgis.core import QgsProject, QgsVectorLayer
        for layer in QgsProject.instance().mapLayers().values():
            known = str(layer.customProperty(CODES, "") or "").split()
            if not known or not isinstance(layer, QgsVectorLayer) or layer.isEditable():
                continue
            old, new = layer.subsetString(), subset(self.choice, known)
            if old != new and (not old or old.startswith('"%s" ' % FIELD)):
                layer.setSubsetString(new)
                layer.triggerRepaint()
