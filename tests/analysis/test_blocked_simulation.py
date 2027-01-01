import numpy as np
import pytest

from nmrglue.analysis import linesh, lineshapes1d


def _peaks(shape, labels, count):
    rng = np.random.default_rng(311)
    profiles = [lineshapes1d.ls_str2class(label) for label in labels]
    params = []
    for _ in range(count):
        peak = []
        for length, profile in zip(shape, profiles):
            values = [rng.uniform(0, length - 1), rng.uniform(1, 4)]
            if profile.nparam(length) == 3:
                values.append(0.35 if profile.name == "pvoigt" else 1.5)
            peak.append(tuple(values))
        params.append(peak)
    return params, rng.uniform(-1, 1, count)


def _legacy(shape, profiles, params, amps):
    flat = list(amps)
    for peak in params:
        for axis in peak:
            flat.extend(axis)
    return linesh.s_NDregion(flat, shape, profiles, len(params))


@pytest.mark.parametrize(
    ("shape", "labels"),
    [
        ((24, 21), ("g", "l")),
        ((7, 9, 15), ("gauss", "voigt", "lorentz")),
        ((2, 5, 6, 8), ("pvoigt", "g", "l", "pv")),
    ],
)
def test_blocked_simulation_matches_legacy(shape, labels, monkeypatch):
    params, amps = _peaks(shape, labels, 9)
    profiles = [lineshapes1d.ls_str2class(label) for label in labels]
    expected = _legacy(shape, profiles, params, amps)

    def unexpected_fallback(*args):
        pytest.fail("named finite lineshapes fell back to the legacy path")

    monkeypatch.setattr(linesh, "s_NDregion", unexpected_fallback)
    result = linesh.sim_NDregion(shape, labels, params, amps)

    assert result.dtype == expected.dtype
    np.testing.assert_allclose(result, expected, rtol=2e-13, atol=2e-15)


def test_blocked_simulation_bounds_allocations_and_tiles_output(monkeypatch):
    shape = (3, 11, 13)
    labels = ("g", "l", "g")
    params, amps = _peaks(shape, labels, 5)
    profiles = [lineshapes1d.ls_str2class(label) for label in labels]
    expected = _legacy(shape, profiles, params, amps)
    allocations = []
    products = []
    empty = np.empty
    matmul = np.matmul
    budget = 640

    def track_empty(*args, **kwargs):
        array = empty(*args, **kwargs)
        allocations.append(array.nbytes)
        return array

    def track_matmul(left, right, *, out):
        products.append((left.shape, out.shape))
        return matmul(left, right, out=out)

    with monkeypatch.context() as patch:
        patch.setattr(linesh, "_SIMULATION_WORKSPACE_BYTES", budget)
        patch.setattr(linesh.np, "empty", track_empty)
        patch.setattr(linesh.np, "matmul", track_matmul)
        result = linesh.sim_NDregion(shape, labels, params, amps)

    assert products
    assert sum(allocations) <= budget
    assert all(left[-1] < len(params) for left, _ in products)
    assert all(tile[0] < shape[-2] for _, tile in products)
    np.testing.assert_allclose(result, expected, rtol=2e-13, atol=2e-15)


def test_simulation_falls_back_when_one_peak_cannot_fit_workspace(monkeypatch):
    shape = (9, 23)
    labels = ("g", "l")
    params, amps = _peaks(shape, labels, 3)
    profiles = [lineshapes1d.ls_str2class(label) for label in labels]
    expected = _legacy(shape, profiles, params, amps)

    monkeypatch.setattr(linesh, "_SIMULATION_WORKSPACE_BYTES", 8)
    np.testing.assert_array_equal(linesh.sim_NDregion(shape, labels, params, amps), expected)


class _ComplexProfile:
    def nparam(self, length):
        return 0

    def sim(self, length, params):
        return np.array([1, 1j, 2], dtype=np.complex64)


@pytest.mark.parametrize("registered", [False, True])
def test_custom_complex_profile_preserves_imaginary_samples(monkeypatch, registered):
    def unexpected_contraction(*args):
        pytest.fail("custom profiles must use the legacy path")

    monkeypatch.setattr(linesh, "_sim_NDregion_blocked", unexpected_contraction)
    if registered:
        monkeypatch.setitem(lineshapes1d.ls_table, "custom-complex", _ComplexProfile)
        labels = ["custom-complex", "custom-complex"]
    else:
        labels = [_ComplexProfile(), _ComplexProfile()]
    result = linesh.sim_NDregion((3, 3), labels, [[(), ()], [(), ()]], [2, -1])

    assert result.dtype == np.complex128
    np.testing.assert_array_equal(
        result, [[1, 1j, 2], [1j, -1, 2j], [2, 2j, 4]]
    )


def test_named_profiles_preserve_extended_precision():
    if np.finfo(np.longdouble).eps == np.finfo(float).eps:
        pytest.skip("platform longdouble has no extended precision")
    labels = ("g", "l")
    shape = (5, 6)
    center = np.array([2.001], dtype=np.longdouble)
    params = [[(center, 2), (3, 2)]] * 2
    amps = [1, 2]
    profiles = [lineshapes1d.ls_str2class(label) for label in labels]
    expected = _legacy(shape, profiles, params, amps)

    result = linesh.sim_NDregion(shape, labels, params, amps)

    assert result.dtype == np.longdouble
    np.testing.assert_array_equal(result, expected)


def test_empty_peak_list_is_a_zero_region():
    result = linesh.sim_NDregion((3, 5), ("g", "g"), [], [])
    np.testing.assert_array_equal(result, np.zeros((3, 5)))


def test_scalar_region_keeps_legacy_behavior():
    result = linesh.sim_NDregion((), [], [[], []], [1, 2])
    np.testing.assert_array_equal(result, np.array(3.0))


class _SinglePass:
    def __init__(self, values):
        self.size = len(values)
        self.iterator = iter(values)

    def __len__(self):
        return self.size

    def __iter__(self):
        return self.iterator


@pytest.mark.parametrize("kind", ["views", "peaks", "dimensions"])
def test_iterable_inputs_preserve_legacy_simulation(kind):
    shape = (2, 2)
    labels = ["g", "l"]
    params = [[(0., 2), (1., 2)], [(1., 2), (0., 2)]]
    amps = [2, 1]
    expected = _legacy(
        shape, [lineshapes1d.ls_str2class(label) for label in labels], params, amps
    )
    if kind == "views":
        params, amps = dict(enumerate(params)).values(), dict(enumerate(amps)).values()
    elif kind == "peaks":
        params = _SinglePass(params)
    else:
        params = [[_SinglePass(dim) for dim in peak] for peak in params]

    np.testing.assert_array_equal(linesh.sim_NDregion(shape, labels, params, amps), expected)


def test_masked_named_profile_preserves_the_mask():
    shape = (2, 2)
    labels = ["g", "l"]
    centers = np.ma.array([1., 2.], mask=[False, True])
    params = [[(centers, 2), (1., 2)]] * 2
    amps = [2, 1]
    expected = _legacy(
        shape, [lineshapes1d.ls_str2class(label) for label in labels], params, amps
    )

    result = linesh.sim_NDregion(shape, labels, params, amps)

    np.testing.assert_array_equal(np.ma.getmaskarray(result), expected.mask)
    np.testing.assert_array_equal(result.compressed(), expected.compressed())


def test_timedelta_amplitudes_keep_legacy_numeric_conversion():
    shape = (3, 4)
    labels = ["g", "l"]
    params = [[(1, 2), (2, 2)]] * 2
    amps = np.array([5, 1], dtype="timedelta64[s]")
    expected = _legacy(
        shape, [lineshapes1d.ls_str2class(label) for label in labels], params, amps
    )

    actual = linesh.sim_NDregion(shape, labels, params, amps)

    np.testing.assert_array_equal(actual, expected)
    assert actual[1, 2] == 6


@pytest.mark.parametrize("center", [2**32, 2**63])
def test_unsigned_dimension_preserves_lineshape_grid_dtype(center):
    shape = (np.uint64(3), 3)
    labels = ["l", "l"]
    params = [[(center, 2), (1, 2)]] * 2
    amps = [2, 1]
    profiles = [lineshapes1d.ls_str2class(label) for label in labels]
    try:
        expected = _legacy(shape, profiles, params, amps)
    except OverflowError:
        with pytest.raises(OverflowError):
            linesh.sim_NDregion(shape, labels, params, amps)
    else:
        actual = linesh.sim_NDregion(shape, labels, params, amps)
        np.testing.assert_allclose(actual, expected, rtol=2e-15, atol=0)
