"""One-based NMRPipe indices and physical scales refer to the same samples."""

import numpy as np
import pytest

import nmrglue as ng


UNITS = ["ppm", "hz", "sec", "ms", "us"]


def _axis(size, width, observation, carrier, unit, ascending=False):
    sample = np.arange(size, dtype=float)
    direction = 1 if ascending else -1
    hz = carrier - direction * width / 2 + direction * width * sample / size
    if unit == "hz":
        return hz
    if unit == "ppm":
        return hz / observation
    return sample / width * {"sec": 1., "ms": 1e3, "us": 1e6}[unit]


@pytest.mark.parametrize("unit", UNITS)
@pytest.mark.parametrize("size", [1, 7, 8])
@pytest.mark.parametrize("complex_axis", [False, True])
@pytest.mark.parametrize("ascending", [False, True])
def test_one_based_converter_scales_match_analytical_sample_coordinates(
        unit, size, complex_axis, ascending):
    converter = ng.pipe_proc.unit_conversion(size, complex_axis, 8000., 400., 1600.,
                                             ascending=ascending)
    expected = _axis(size, 8000., 400., 1600., unit, ascending)
    np.testing.assert_allclose(getattr(converter, unit + "_limits")(), expected[[0, -1]],
                               rtol=2e-14, atol=2e-12)
    np.testing.assert_allclose(getattr(converter, unit + "_scale")(), expected,
                               rtol=2e-14, atol=2e-12)
    points = np.arange(1, size + 1)
    np.testing.assert_allclose(converter.unit(points, unit), expected, rtol=2e-14, atol=2e-12)
    for point, value in zip(points, expected):
        assert converter.f(value, unit) == pytest.approx(point, rel=0, abs=2e-14)
        assert converter.i(value, unit) == point
        assert converter(f"{value}{unit}") == point
    zero_based = ng.fileiobase.unit_conversion(size, complex_axis, 8000., 400., 1600.,
                                              ascending=ascending)
    np.testing.assert_allclose(getattr(zero_based, unit + "_scale")(), expected,
                               rtol=2e-14, atol=2e-12)
    np.testing.assert_array_equal(converter.percent_scale(), np.linspace(0., 100., size))
    assert converter.percent_limits() == (0., 100.)


@pytest.mark.parametrize("shape,axis", [
    ((8,), 0), ((6, 8), 0), ((6, 8), 1),
    ((4, 6, 8), 0), ((4, 6, 8), 1), ((4, 6, 8), 2),
])
@pytest.mark.parametrize("complex_data", [False, True])
@pytest.mark.parametrize("unit", UNITS)
def test_pipe_header_converter_axes_include_quadrature_and_dimension_mapping(shape, axis, complex_data, unit):
    udic = ng.fileiobase.create_blank_udic(len(shape))
    for dimension, size in enumerate(shape):
        observation = 100. * (dimension + 1)
        udic[dimension].update(size=size, complex=complex_data,
                               sw=1000. * (dimension + 1), obs=observation,
                               car=(3. + dimension) * observation)
    data = np.zeros(shape, dtype=complex if complex_data else float)
    header = ng.pipe.create_dic(udic)
    original_header = header.copy()
    converter = ng.pipe_proc.make_uc(header, data, dim=axis)
    size = shape[axis] // 2 if complex_data and axis != len(shape) - 1 else shape[axis]
    expected = _axis(size, 1000. * (axis + 1), 100. * (axis + 1),
                     (3. + axis) * 100. * (axis + 1), unit)
    np.testing.assert_allclose(getattr(converter, unit + "_scale")(), expected,
                               rtol=2e-14, atol=2e-12)
    np.testing.assert_allclose(getattr(converter, unit + "_limits")(), expected[[0, -1]],
                               rtol=2e-14, atol=2e-12)
    if axis == len(shape) - 1:
        np.testing.assert_array_equal(getattr(ng.pipe_proc.make_uc(header, data), unit + "_scale")(),
                                      getattr(converter, unit + "_scale")())
    assert header == original_header
