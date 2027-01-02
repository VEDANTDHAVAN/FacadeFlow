"""Unit conversion service.

Converts quantities between compatible units of the same dimension.
All stored values use the canonical unit (mm for length, kg for weight,
m2 for coating area). Conversion is performed only in the service layer.

Supported dimensions:
- length: mm (canonical), m, cm
- weight: kg (canonical), g, t
- area:  m2 (canonical), mm2

Unsupported conversions (incompatible dimensions or unknown units) raise
``UnitConversionError``.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

# Canonical unit per dimension -> (to_canonical_factor, from_canonical_factor)
# to_canonical: multiply stored value by this to get canonical
# from_canonical: multiply canonical value by this to get stored unit
_UNITS = {
    'length': {
        'mm': (Decimal('1'), Decimal('1')),
        'cm': (Decimal('10'), Decimal('0.1')),
        'm': (Decimal('1000'), Decimal('0.001')),
    },
    'weight': {
        'kg': (Decimal('1'), Decimal('1')),
        'g': (Decimal('0.001'), Decimal('1000')),
        't': (Decimal('1000'), Decimal('0.001')),
    },
    'area': {
        'm2': (Decimal('1'), Decimal('1')),
        'mm2': (Decimal('0.000001'), Decimal('1000000')),
    },
}

# Map each unit to its dimension
_UNIT_DIMENSION = {}
for _dim, _units in _UNITS.items():
    for _u in _units:
        _UNIT_DIMENSION[_u] = _dim


class UnitConversionError(ValueError):
    """Raised when a unit conversion is not supported."""


def _to_decimal(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise UnitConversionError(f'Invalid numeric value: {value!r}') from exc


def dimension_of(unit: str) -> str:
    """Return the dimension ('length', 'weight', 'area') for a unit, or raise."""
    unit = (unit or '').strip().lower()
    if unit not in _UNIT_DIMENSION:
        raise UnitConversionError(f'Unsupported unit: {unit!r}')
    return _UNIT_DIMENSION[unit]


def convert(value, from_unit: str, to_unit: str) -> Decimal:
    """Convert ``value`` from ``from_unit`` to ``to_unit``.

    Raises ``UnitConversionError`` if either unit is unknown or the units
    belong to different dimensions.
    """
    from_unit = (from_unit or '').strip().lower()
    to_unit = (to_unit or '').strip().lower()

    from_dim = dimension_of(from_unit)
    to_dim = dimension_of(to_unit)
    if from_dim != to_dim:
        raise UnitConversionError(
            f'Cannot convert between {from_dim} ({from_unit!r}) and {to_dim} ({to_unit!r})'
        )

    value = _to_decimal(value)
    to_canonical, from_canonical = _UNITS[from_dim][from_unit]
    _, to_from_canonical = _UNITS[from_dim][to_unit]

    canonical = value * to_canonical
    result = canonical * to_from_canonical
    return result
