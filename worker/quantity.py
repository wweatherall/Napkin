"""One quantity type for every measured value (units probe, docs/probes/2026-12-17-units-probe.md).

A Quantity is a number with its dimension: how many times length and angle are multiplied into it. A plain number is
(0, 0), a length (1, 0), an area (2, 0), a volume (3, 0), an angle (0, 1). Arithmetic keeps the dimension honest:
length x length is an area, length / length is a plain number, and adding a length to an area is refused. A place that
needs one kind of value calls `require(kind)` and gets a clear refusal for any other.

It mirrors FreeCAD's own Base.Unit (whose signature holds the same length and angle exponents, plus mass, time and the
rest, which Napkin never uses), and `viewport/quantity.gd` is the same type for the window. Values are in Napkin's
model units: millimetres and degrees.

Op contracts name each numeric field's kind with `"unit"` (`op_contracts.py`); a field may arrive as a bare number
(every saved journal, every op today), read as its declared kind, or tagged as `{"q": value, "unit": kind}`, which is
refused when the kind differs and unwrapped to the bare number before the handler and the journal see it.
Entry points: Quantity, of, from_freecad, parse_tag, UnitMismatch, KINDS, and trig (sin, cos, tan, asin, acos,
atan, atan2, radians, from_radians: an angle in, a plain number out, or back)."""
import math

KINDS = {"number": (0, 0), "length": (1, 0), "area": (2, 0), "volume": (3, 0), "angle": (0, 1)}
_NAMES = {dim: name for name, dim in KINDS.items()}
_WORDS = {"number": "a plain number", "length": "a length (mm)", "area": "an area (mm²)",
          "volume": "a volume (mm³)", "angle": "an angle (°)"}
_SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
# FreeCAD's Base.Unit.Signature: length, mass, time, current, temperature, amount, luminous intensity, angle.
_FREECAD_NAMES = ("length", "mass", "time", "current", "temperature", "amount", "light", "angle")


class UnitMismatch(ValueError):
    """A value of one kind reached a place that needs another (a length where an area came, a share given in mm)."""


class DivideByZero(ValueError, ZeroDivisionError):
    """Dividing by 0: a ValueError like every other refusal here, and still a ZeroDivisionError."""


def _dim(kind_or_dim):
    if isinstance(kind_or_dim, str):
        if kind_or_dim not in KINDS:
            raise ValueError(f"unknown kind of value {kind_or_dim!r}")
        return KINDS[kind_or_dim]
    if (isinstance(kind_or_dim, tuple) and len(kind_or_dim) == 2
            and all(isinstance(x, int) and not isinstance(x, bool) for x in kind_or_dim)):
        return kind_or_dim
    raise ValueError(f"a dimension is a kind name or (length, angle) powers, not {kind_or_dim!r}")


def _plain(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def describe(dim):
    """How a dimension reads to William: 'a length (mm)', 'an area (mm²)', or the units for anything stranger."""
    dim = _dim(dim)
    if dim in _NAMES:
        return _WORDS[_NAMES[dim]]
    parts = []
    if dim[0]:
        parts.append("mm" + (str(dim[0]).translate(_SUPERSCRIPT) if dim[0] != 1 else ""))
    if dim[1]:
        parts.append("°" + (str(dim[1]).translate(_SUPERSCRIPT) if dim[1] != 1 else ""))
    return "a value in " + "·".join(parts)


class Quantity:
    """An immutable number with its dimension. Plain ints and floats mix in as plain numbers."""
    __slots__ = ("value", "dim")

    def __init__(self, value, dim=(0, 0)):
        try:
            value = float(value) if _plain(value) else None
        except OverflowError:
            value = None      # an int too big for a float (json reads 1e400 digits as one)
        if value is None or not math.isfinite(value):
            raise ValueError("a quantity needs a finite number")
        object.__setattr__(self, "value", value)
        object.__setattr__(self, "dim", _dim(dim))

    def __setattr__(self, name, value):
        raise AttributeError("a Quantity can't be changed")

    def __copy__(self):
        return self

    def __deepcopy__(self, memo):
        return self

    def __reduce__(self):
        return (Quantity, (self.value, self.dim))

    @property
    def kind(self):
        """'number', 'length', 'area', 'volume', 'angle', or None for any other dimension (mm⁴, mm·°)."""
        return _NAMES.get(self.dim)

    def describe(self):
        return describe(self.dim)

    def require(self, kind, what="this"):
        """The value in model units if this is `kind`, else UnitMismatch saying what came and what was needed."""
        need = _dim(kind)
        if self.dim != need:
            raise UnitMismatch(f"That's {self.describe()}, and {what} needs {describe(need)}")
        return self.value

    # ---------- arithmetic: + and - need the same kind; * and / combine the powers ----------
    @staticmethod
    def _lift(other):
        if isinstance(other, Quantity):
            return other
        if _plain(other):
            return Quantity(other)
        return None

    def _same(self, other, verb):
        other = self._lift(other)
        if other is None:
            return None
        if other.dim != self.dim:
            raise UnitMismatch(f"Can't {verb} {describe(other.dim)} and {self.describe()}")
        return other

    def __add__(self, other):
        if _plain(other) and other == 0:     # adding nothing is fine for any kind, either side (sum() starts at 0)
            return self
        other = self._same(other, "add")
        return NotImplemented if other is None else Quantity(self.value + other.value, self.dim)

    __radd__ = __add__

    def __sub__(self, other):
        if _plain(other) and other == 0:
            return self
        other = self._same(other, "subtract")
        return NotImplemented if other is None else Quantity(self.value - other.value, self.dim)

    def __rsub__(self, other):
        if _plain(other) and other == 0:
            return -self
        other = self._same(other, "subtract")
        return NotImplemented if other is None else Quantity(other.value - self.value, self.dim)

    def __mul__(self, other):
        other = self._lift(other)
        if other is None:
            return NotImplemented
        return Quantity(self.value * other.value, (self.dim[0] + other.dim[0], self.dim[1] + other.dim[1]))

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = self._lift(other)
        if other is None:
            return NotImplemented
        if other.value == 0:
            raise DivideByZero("Can't divide by 0")
        return Quantity(self.value / other.value, (self.dim[0] - other.dim[0], self.dim[1] - other.dim[1]))

    def __rtruediv__(self, other):
        other = self._lift(other)
        return NotImplemented if other is None else other / self

    def __pow__(self, power):
        if not (isinstance(power, int) and not isinstance(power, bool)):
            raise UnitMismatch("A measured value can only be raised to a whole power")
        if power < 0 and self.value == 0:
            raise DivideByZero("Can't divide by 0")
        try:
            value = self.value ** power
        except OverflowError:
            raise ValueError("a quantity needs a finite number")
        return Quantity(value, (self.dim[0] * power, self.dim[1] * power))

    def __neg__(self):
        return Quantity(-self.value, self.dim)

    def __pos__(self):
        return self

    def __abs__(self):
        return Quantity(abs(self.value), self.dim)

    # ---------- comparison: only between values of the same kind ----------
    def __eq__(self, other):
        if isinstance(other, int) and not isinstance(other, bool):
            try:
                if float(other) != other:
                    return False    # an int a float can't hold exactly (2**53 + 1) equals no quantity: hashes agree
            except OverflowError:
                return False
        try:
            other = self._lift(other)
        except ValueError:
            return False        # nan, inf, a huge int: never equal, never an error (as 5.0 == nan is False)
        return NotImplemented if other is None else (self.dim == other.dim and self.value == other.value)

    def __hash__(self):
        # A plain number equals the bare float, so it hashes like one.
        return hash(self.value) if self.dim == (0, 0) else hash((self.value, self.dim))

    def _compare(self, other):
        return self._same(other, "compare")

    def __lt__(self, other):
        o = self._compare(other)
        return NotImplemented if o is None else self.value < o.value

    def __le__(self, other):
        o = self._compare(other)
        return NotImplemented if o is None else self.value <= o.value

    def __gt__(self, other):
        o = self._compare(other)
        return NotImplemented if o is None else self.value > o.value

    def __ge__(self, other):
        o = self._compare(other)
        return NotImplemented if o is None else self.value >= o.value

    def __float__(self):
        # Only a plain number turns into a bare float on its own; a length must say it is one (require).
        return self.require("number", "a bare number")

    def __bool__(self):
        return self.value != 0

    def __repr__(self):
        return f"Quantity({self.value!r}, {self.kind or self.dim!r})"


def of(value, kind):
    """A Quantity of `kind` ('length', ...) from a bare number in model units."""
    return Quantity(value, kind)


def from_freecad(q):
    """A FreeCAD Base.Quantity (or a bare number, which FreeCAD returns for plain arithmetic) as a Quantity, in mm and
    degrees. Refuses mass, time and the other dimensions Napkin never models. Anything that isn't a number (text, a
    vector, a list, True) is a ValueError: it isn't a measured value at all."""
    if _plain(q):
        return Quantity(q)
    if not hasattr(q, "Unit") or not hasattr(q, "Value"):
        raise ValueError(f"That isn't a number ({type(q).__name__})")
    signature = tuple(q.Unit.Signature)
    others = [name for name, power in zip(_FREECAD_NAMES, signature) if power and name not in ("length", "angle")]
    if others:
        raise UnitMismatch(f"That has units Napkin doesn't use ({', '.join(others)})")
    return Quantity(float(q.Value), (signature[0], signature[7] if len(signature) > 7 else 0))


def parse_tag(value):
    """A tagged wire value {"q": number, "unit": kind} as a Quantity; None for anything else (bare numbers included)."""
    if not (isinstance(value, dict) and set(value) == {"q", "unit"}):
        return None
    if not _plain(value["q"]) or not isinstance(value["unit"], str) or value["unit"] not in KINDS:
        raise ValueError("must be tagged as {q: number, unit: number|length|area|volume|angle}")
    return Quantity(value["q"], value["unit"])


# ---------- trig: angles in, plain numbers out, and back (William, 2026-12-17: angle is its own kind) ----------
# Angles are kept in degrees. sin, cos and tan take an angle and give a plain number, so a length times sin(angle)
# stays a length; asin, acos, atan and atan2 give an angle back. Radians are the one conversion factor.
def _angle(q, what):
    if not isinstance(q, Quantity):
        raise UnitMismatch(f"{what} needs an angle (°); give it a unit, like 30 deg")
    return q.require("angle", what)


def sin(q):
    return Quantity(math.sin(math.radians(math.fmod(_angle(q, "sin"), 360))))   # fmod is exact: big angles agree


def cos(q):
    return Quantity(math.cos(math.radians(math.fmod(_angle(q, "cos"), 360))))


def tan(q):
    degrees = _angle(q, "tan")
    turn = math.fmod(degrees, 180)                   # exact, so 270° and 1e300° land where they should
    if abs(abs(turn) - 90) < 1e-9:
        raise ValueError("tan of 90° has no value")
    return Quantity(math.tan(math.radians(turn)))


def _ratio(x, what):
    if isinstance(x, Quantity):
        return x.require("number", what)
    if _plain(x):
        try:
            return float(x)
        except OverflowError:
            raise ValueError("a quantity needs a finite number") from None
    raise ValueError(f"{what} needs a plain number")


def asin(x):
    value = _ratio(x, "asin")
    if not -1 <= value <= 1:
        raise ValueError("asin needs a number from -1 to 1")
    return Quantity(math.degrees(math.asin(value)), "angle")


def acos(x):
    value = _ratio(x, "acos")
    if not -1 <= value <= 1:
        raise ValueError("acos needs a number from -1 to 1")
    return Quantity(math.degrees(math.acos(value)), "angle")


def atan(x):
    return Quantity(math.degrees(math.atan(_ratio(x, "atan"))), "angle")


def atan2(y, x):
    """The angle of (x, y): both the same kind (two lengths, say), as FreeCAD's atan2 takes them."""
    y, x = Quantity._lift(y), Quantity._lift(x)
    if y is None or x is None:
        raise ValueError("atan2 needs two values of the same kind")
    if y.dim != x.dim:
        raise UnitMismatch(f"atan2 needs two values of the same kind, not {y.describe()} and {x.describe()}")
    return Quantity(math.degrees(math.atan2(y.value, x.value)), "angle")


def radians(q):
    """An angle as a bare number of radians, for maths that wants them."""
    return math.radians(_angle(q, "radians"))


def from_radians(r):
    """An angle from a bare number of radians."""
    return Quantity(math.degrees(_ratio(r, "from_radians")), "angle")
