"""Unit conversion service tests."""

from decimal import Decimal

import pytest

from app.services.units import convert, dimension_of, UnitConversionError


def test_same_unit_returns_value():
    assert convert(10, 'mm', 'mm') == Decimal('10')
    assert convert(5, 'kg', 'kg') == Decimal('5')
    assert convert(100, 'm2', 'm2') == Decimal('100')


def test_length_conversions():
    assert convert(1000, 'mm', 'm') == Decimal('1')
    assert convert(1, 'm', 'mm') == Decimal('1000')
    assert convert(100, 'cm', 'mm') == Decimal('1000')
    assert convert(1, 'm', 'cm') == Decimal('100')
    assert convert(2500, 'mm', 'm') == Decimal('2.5')


def test_weight_conversions():
    assert convert(1000, 'g', 'kg') == Decimal('1')
    assert convert(1, 'kg', 'g') == Decimal('1000')
    assert convert(1000, 'kg', 't') == Decimal('1')
    assert convert(1, 't', 'kg') == Decimal('1000')


def test_area_conversions():
    assert convert(1000000, 'mm2', 'm2') == Decimal('1')
    assert convert(1, 'm2', 'mm2') == Decimal('1000000')


def test_dimension_of():
    assert dimension_of('mm') == 'length'
    assert dimension_of('m') == 'length'
    assert dimension_of('kg') == 'weight'
    assert dimension_of('g') == 'weight'
    assert dimension_of('m2') == 'area'
    assert dimension_of('mm2') == 'area'


def test_unknown_unit_raises():
    with pytest.raises(UnitConversionError):
        convert(10, 'unknown', 'mm')
    with pytest.raises(UnitConversionError):
        convert(10, 'mm', 'unknown')
    with pytest.raises(UnitConversionError):
        dimension_of('furlong')


def test_incompatible_dimensions_raise():
    with pytest.raises(UnitConversionError):
        convert(10, 'mm', 'kg')
    with pytest.raises(UnitConversionError):
        convert(10, 'kg', 'm2')
    with pytest.raises(UnitConversionError):
        convert(10, 'm2', 'mm')


def test_invalid_numeric_raises():
    with pytest.raises(UnitConversionError):
        convert('not-a-number', 'mm', 'm')
