"""Peak-table parameters remain reusable inputs to the fitting API."""

import numpy as np
import pytest

from nmrglue.analysis import linesh


@pytest.mark.parametrize("counts", [(2,), (2, 3), (3, 2, 2)])
@pytest.mark.parametrize("npeaks", [0, 1, 3])
@pytest.mark.parametrize("dtype", ["float32", "float64"])
@pytest.mark.parametrize("strided", [False, True])
@pytest.mark.parametrize("with_status", [False, True])
def test_peak_table_roundtrip_returns_reusable_parameter_list(
        counts, npeaks, dtype, strided, with_status):
    step = 2 if strided else 1
    storage = np.zeros(npeaks * step, dtype=[("label", "U8"), ("amp", dtype), ("ier", "i4")])
    rec = storage[::step].view(np.recarray)
    rec.label = [f"peak{i}" for i in range(npeaks)]
    rec.ier = -99
    columns = [[f"d{axis}_p{j}" for j in range(count)] for axis, count in enumerate(counts)]
    names = [name for dimension in columns for name in dimension]
    rec = linesh.add_to_table(rec, [np.zeros(npeaks, dtype=dtype) for _ in names], names)
    if strided:
        backing = np.zeros(npeaks * 2, dtype=rec.dtype)
        backing[::2] = rec
        rec = backing[::2].view(np.recarray)
    expected = [tuple(tuple(10. * (peak + 1) + axis + .25 * j for j in range(count))
                      for axis, count in enumerate(counts)) for peak in range(npeaks)]
    amplitudes = np.arange(1., npeaks + 1) * 3
    status = np.arange(npeaks) % 4 + 1
    linesh.pack_table(expected, amplitudes, status, rec, columns, "amp",
                      "ier" if with_status else None)
    before = rec.copy()

    parameters, recovered_amplitudes = linesh.unpack_table(rec, columns, "amp")

    assert isinstance(parameters, list)
    assert len(parameters) == npeaks
    assert parameters == expected
    if npeaks:
        assert parameters[-1] == expected[-1]
    np.testing.assert_array_equal(recovered_amplitudes, amplitudes)
    np.testing.assert_array_equal(rec.label, [f"peak{i}" for i in range(npeaks)])
    np.testing.assert_array_equal(rec.ier, status if with_status else np.full(npeaks, -99))
    np.testing.assert_array_equal(rec, before)


@pytest.mark.parametrize("shape", [(33,), (15, 21), (9, 11, 13)])
@pytest.mark.parametrize("sign", [1., -1.])
def test_unpacked_table_can_initialize_and_repeat_gaussian_fit(shape, sign):
    ndim = len(shape)
    centers = [(length * .3, length * .7) for length in shape]
    widths = [2.5 + .5 * axis for axis in range(ndim)]
    truth = [[(centers[axis][peak], widths[axis]) for axis in range(ndim)] for peak in range(2)]
    amplitudes = sign * np.array([3., 2.])
    grids = np.indices(shape, dtype=float)
    data = np.zeros(shape)
    for peak, amplitude in zip(truth, amplitudes):
        squared_distance = sum(((grid - center) / width)**2
                               for grid, (center, width) in zip(grids, peak))
        data += amplitude * np.exp(-4 * np.log(2) * squared_distance)
    columns = [[f"x{axis}", f"w{axis}"] for axis in range(ndim)]
    schema = [(name, "f8") for dimension in columns for name in dimension] + [("amp", "f8")]
    rec = np.zeros(2, dtype=schema).view(np.recarray)
    guesses = [[(center + .15, width * 1.1) for center, width in peak] for peak in truth]
    linesh.pack_table(guesses, amplitudes * .9, [0, 0], rec, columns, "amp")
    parameters, initial_amplitudes = linesh.unpack_table(rec, columns, "amp")
    for _ in range(2):
        fitted, fitted_amplitudes, status = linesh.fit_NDregion(
            data, ["g"] * ndim, parameters, initial_amplitudes)
        assert status in (1, 2, 3, 4)
        np.testing.assert_allclose(fitted, truth, rtol=0, atol=2e-7)
        np.testing.assert_allclose(fitted_amplitudes, amplitudes, rtol=0, atol=2e-7)
    np.testing.assert_allclose(parameters, guesses, rtol=0, atol=0)
