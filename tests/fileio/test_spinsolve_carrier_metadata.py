"""Carrier diagnostics must agree with the metadata actually returned.

Existing unit-conversion contracts use obs in MHz, sw/car in Hz. These
synthetic dictionaries do not qualify a new vendor calibration convention.
"""

from copy import deepcopy
import warnings

import numpy as np
import pytest

from nmrglue.fileio import spinsolve


CASES = [
    ("43.5", "100", "1800", "43.4990234375", 4350.0, 375.0, 976.5625),
    ("500", "2", "100", "499.998046875", 1000.0, 400.0, 1953.125),
    ("125", "80", "2500", "124.99951171875", 10000.0, 2500.0, 488.28125),
]


def _parameters(obs, sw, reference):
    return {
        "$BF1": [obs], "$SW": [sw], "$REFERENCEPOINT": [reference],
        ".OBSERVENUCLEUS": ["^1H"],
    }


@pytest.mark.parametrize("obs,sw,reference,sf,width,carrier,sf_carrier", CASES)
@pytest.mark.parametrize("api", ["metadata", "guess_udic", "make_uc"])
def test_reference_carrier_is_usable_without_false_warning(
        obs, sw, reference, sf, width, carrier, sf_carrier, api):
    params = _parameters(obs, sw, reference)
    snapshot = deepcopy(params)
    data = np.array([1 + 2j, -3 + .5j, 4 - 1j, 2.5 + 1.25j])
    original_data = data.copy()
    dic = {"acqu": {}, "dx": params, "spectrum": {"filename": "nmr_fid.dx"}}
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        if api == "metadata":
            actual = spinsolve.get_udic_from_jcamp_dict(params)
        elif api == "guess_udic":
            actual = spinsolve.guess_udic(dic, data)[0]
        else:
            actual = spinsolve.make_uc(dic, data)

    if api == "make_uc":
        hz = [carrier + width / 2 - i * width / 4 for i in range(4)]
        np.testing.assert_allclose(actual.hz_scale(), hz, rtol=1e-13, atol=1e-12)
        np.testing.assert_allclose(actual.ppm_scale(), np.array(hz) / float(obs),
                                   rtol=1e-13, atol=1e-12)
    else:
        assert {key: actual[key] for key in ("obs", "sw", "car", "label")} == {
            "obs": float(obs), "sw": width, "car": carrier, "label": "1H",
        }
    assert params == snapshot
    np.testing.assert_array_equal(data, original_data)


@pytest.mark.parametrize("obs,sw,reference,sf,width,carrier,sf_carrier", CASES)
@pytest.mark.parametrize("with_reference", [False, True])
def test_sf_carrier_keeps_priority_and_needs_no_reference(
        obs, sw, reference, sf, width, carrier, sf_carrier, with_reference):
    params = _parameters(obs, sw, reference)
    params["$SF"] = [sf]
    if not with_reference:
        del params["$REFERENCEPOINT"]
    snapshot = deepcopy(params)
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        actual = spinsolve.get_udic_from_jcamp_dict(params)

    assert actual == {
        "obs": float(obs), "sw": width, "car": sf_carrier, "label": "1H",
    }
    assert params == snapshot


@pytest.mark.parametrize("missing,expected,messages", [
    ("$BF1", {"label": "1H"}, [
        "Cannot set observation frequency", "Cannot set spectral width", "Cannot set carrier"]),
    ("$SW", {"obs": 43.5, "label": "1H"}, [
        "Cannot set spectral width", "Cannot set carrier"]),
    ("$REFERENCEPOINT", {"obs": 43.5, "sw": 4350.0, "label": "1H"}, [
        "Cannot set carrier"]),
    (".OBSERVENUCLEUS", {"obs": 43.5, "sw": 4350.0, "car": 375.0}, [
        "Cannot set observed nucleus label"]),
])
def test_only_unavailable_metadata_fields_are_reported(missing, expected, messages):
    params = _parameters("43.5", "100", "1800")
    del params[missing]
    snapshot = deepcopy(params)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        actual = spinsolve.get_udic_from_jcamp_dict(params)

    assert actual == expected
    assert [str(item.message).split(" - ")[0] for item in caught] == messages
    assert params == snapshot
