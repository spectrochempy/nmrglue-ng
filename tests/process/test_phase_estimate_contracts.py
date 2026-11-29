"""Analytic DISPA phases and public estimator input contracts."""

from dataclasses import FrozenInstanceError

import numpy as np
import pytest

from nmrglue.process.proc_autophase import estimate_phase, phase_slope_from_delay


def _line(size=129):
    return 1 / (1 + 1j * (np.arange(size) - size // 2) / 4.)


@pytest.mark.parametrize("angle", [-170., -45., 0., 70., 170.])
@pytest.mark.parametrize("dtype,tolerance", [("complex64", 3e-5), ("complex128", 1e-10)])
@pytest.mark.parametrize("polarity", [1, -1])
def test_dispa_single_circle_recovers_analytic_zero_order_phase(angle, dtype, tolerance, polarity):
    source = polarity * _line() * np.exp(1j * np.deg2rad(angle))
    storage = np.zeros(258, dtype=dtype)
    storage[::2] = source
    data = storage[::2]
    original = data.copy()
    result = estimate_phase(data, method="dispa", references=[(52, 77, polarity)])
    assert result.success
    assert result.p0 == pytest.approx(-angle, rel=0, abs=tolerance)
    assert result.p1 == 0.
    assert result.score_before == pytest.approx(abs(angle), rel=0, abs=tolerance)
    assert result.score_after == 0.
    assert result.nfev == 0
    corrected = data * np.exp(1j * np.deg2rad(result.p0))
    np.testing.assert_allclose(corrected, polarity * _line(), rtol=2e-7, atol=2e-7)
    np.testing.assert_array_equal(data, original)
    with pytest.raises(FrozenInstanceError):
        result.p0 = 0.


@pytest.mark.parametrize("options,message", [
    ({"order": -1}, "order must"), ({"order": .5}, "order must"),
    ({"maxiter": 0}, "maxiter must"), ({"maxiter": 2.5}, "maxiter must"),
    ({"initial": [0.]}, "initial must"), ({"initial": [np.nan, 0]}, "initial must"),
    ({"order": 1, "fixed_p1": 0}, "requires order=0"),
    ({"fixed_p1": np.inf}, "fixed_p1 must be finite"),
    ({"method": "unknown"}, "method must"),
    ({"references": [(52, 77, 1)]}, "only supported for DISPA"),
    ({"mask": [False]}, "boolean arrays matching"),
    ({"mask": np.zeros(129, dtype=int)}, "boolean arrays matching"),
    ({"baseline_mask": [False]}, "boolean arrays matching"),
    ({"baseline_mask": np.zeros(129, dtype=bool)}, "two valid anchor"),
    ({"mask": np.arange(129) > 1}, "three valid finite"),
])
def test_phase_estimator_rejects_unidentifiable_or_malformed_requests(options, message):
    with pytest.raises(ValueError, match=message):
        estimate_phase(_line(), **options)


@pytest.mark.parametrize("data", [np.ones(129), np.ones((2, 129), dtype=complex),
                                  np.ones(2, dtype=complex)])
def test_phase_estimator_requires_a_complex_spectrum(data):
    with pytest.raises(ValueError, match="complex 1D spectrum"):
        estimate_phase(data)


def test_phase_estimator_requires_finite_unmasked_samples():
    data = _line()
    data[0] = np.nan
    with pytest.raises(ValueError, match="three valid finite"):
        estimate_phase(data)
    mask = np.arange(data.size) == 0
    result = estimate_phase(data, method="dispa", mask=mask, references=[(52, 77, 1)])
    assert result.p0 == pytest.approx(0., rel=0, abs=1e-10)


def test_provisional_background_must_leave_identifiable_signal():
    data = 2 + 3j + (.5 - 2j) * np.arange(129) / 129
    with pytest.raises(ValueError, match="no signal remains"):
        estimate_phase(data, baseline_mask=np.ones(129, dtype=bool))


@pytest.mark.parametrize("data,mask", [
    (np.ones(129, dtype=complex), None),
    (_line(), np.arange(129) % 2 == 0),
])
def test_acme_requires_variation_on_adjacent_valid_samples(data, mask):
    with pytest.raises(ValueError, match="variation between valid adjacent"):
        estimate_phase(data, mask=mask)


@pytest.mark.parametrize("reference,message", [
    ((-1, 8, 1), "invalid DISPA reference"),
    ((0, 130, 1), "invalid DISPA reference"),
    ((3., 9, 1), "invalid DISPA reference"),
    ((52, 77, 0), "invalid DISPA reference"),
    ((63, 67, 1), "five valid samples"),
    ((0, 9, 1), "valid samples on both flanks"),
])
def test_dispa_requires_valid_windows_with_observable_flanks(reference, message):
    with pytest.raises(ValueError, match=message):
        estimate_phase(_line(), method="dispa", references=[reference])


def test_dispa_rejects_collinear_samples_without_a_circle():
    data = np.array([0, 1, 2, 3, 2, 1, 0], dtype=complex)
    with pytest.raises(ValueError, match="usable circle"):
        estimate_phase(data, method="dispa", references=[(0, 7, 1)])


def test_dispa_first_order_requires_well_separated_reference_peaks():
    data = np.zeros(256, dtype=complex)
    for center in (50, 55):
        data[center - 2:center + 3] = 1 / (1 + 1j * np.arange(-2, 3))
    with pytest.raises(ValueError, match="well-separated peaks"):
        estimate_phase(data, method="dispa", order=1,
                       references=[(48, 53, 1), (53, 58, 1)])


@pytest.mark.parametrize("width,delay,pulse,expected", [
    (1000., 0., 0., 0.), (1000., .001, 0., -360.),
    (1000., .001, np.pi / 2000, -720.),
])
def test_delay_slope_uses_seconds_hertz_and_degrees(width, delay, pulse, expected):
    assert phase_slope_from_delay(width, delay, hard_90_pulse_s=pulse) == pytest.approx(
        expected, rel=0, abs=2e-12)


@pytest.mark.parametrize("width,delay,pulse", [
    (0., 0., 0.), (-1., 0., 0.), (np.inf, 0., 0.),
    (1000., -.1, 0.), (1000., np.nan, 0.), (1000., 0., -.1),
    (1000., 0., np.inf), (1e308, 1e308, 0.),
])
def test_delay_slope_rejects_invalid_or_unrepresentable_values(width, delay, pulse):
    with np.errstate(over="ignore", invalid="ignore"):
        with pytest.raises(ValueError, match="finite"):
            phase_slope_from_delay(width, delay, hard_90_pulse_s=pulse)
