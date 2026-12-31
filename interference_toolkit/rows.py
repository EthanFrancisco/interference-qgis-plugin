"""Rows of a big file in little memory.

A dictionary for each of 600,000 rows takes hundreds of megabytes. Here a row is a tuple that knows the names of its columns, so
`row.get("Town")` works as with a dictionary. The columns that no tool looks at are kept as one text for each row."""
import functools
import operator

BETWEEN = "\x1f"
FIRST = 3000                                  # rows to read before it is decided which columns are looked at


def row_type(names, often=None):
    """The class of rows with these column names. `often` = the columns that are asked for in each row."""
    often = [n for n in names if often is None or n in often]
    rest = [n for n in names if n not in set(often)]
    place, behind = {n: i for i, n in enumerate(often)}.get, {n: i for i, n in enumerate(rest)}.get
    last = len(often)
    split = functools.lru_cache(8)(lambda packed: packed.split(BETWEEN))
    order, others = [names.index(n) for n in often], [names.index(n) for n in rest]
    pick = operator.itemgetter(*others, 0)    # one more, so that it is always a tuple

    class Row(tuple):
        __slots__ = ()

        def get(self, name, default=None):
            i = place(name)
            if i is not None:
                value = self[i]
                return default if value is None else value
            i = behind(name)
            if i is None:
                return default
            return split(self[last])[i] or default

        @classmethod
        def of(cls, values):
            """The row with these values, in the order of the names."""
            if not others:
                return cls(values)
            packed = [v or "" for v in pick(values)[:-1]]
            text = BETWEEN.join(packed)
            if text.count(BETWEEN) >= len(packed):
                text = BETWEEN.join([v.replace(BETWEEN, " ") for v in packed])
            return cls([values[i] for i in order] + [text])

        def all(self):
            """Its values, in the order of the names."""
            return [self.get(n) for n in names] if others else self
    return Row


class Rows:
    """Collects rows in `out`. After the first ones, choose() says which columns are looked at in each row."""

    def __init__(self, names, out, choose=None):
        self.names, self.out, self.choose = list(names), out, choose
        self.same = {}                        # one copy of each text, most values are there many times
        self.make = row_type(self.names).of

    def add(self, values):
        same = self.same
        self.out.append(self.make([same.setdefault(v, v) for v in values]))
        if len(same) > 300000:
            same.clear()
        if self.choose is not None and len(self.out) >= FIRST:
            often, self.choose = self.choose(), None
            if any(n not in often for n in self.names):
                self.make = row_type(self.names, often).of
                self.out[:] = [self.make(r) for r in self.out]
