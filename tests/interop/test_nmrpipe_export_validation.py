"""Invalid export contracts must not damage a destination or caller data."""

from dataclasses import replace

import numpy as np
import pytest

from nmrglue import interop, pipe


PROFILES = ["real-1d", "complex-1d", "qf-2d", "states-tppi"]


def _result(profile):
    two_d = profile in ("qf-2d", "states-tppi")
    states = profile == "states-tppi"
    real = np.array([1., -2., 3., -4.])
    data = real if profile == "real-1d" else real + 1j * np.array([5., -6., 7., -8.])
    if two_d:
        data = np.arange(16, dtype=float).reshape(4, 4) * (1 - 3j)
    shape = (2, 4) if states else data.shape
    axes = tuple(interop.Axis(
        values=np.arange(size, dtype=float) / 1000,
        unit="s", label="X", domain="time", direction="increasing",
    ) for size in shape)
    if states:
        components = tuple(interop.Component(name, values) for name, values in zip(
            ("RR", "RI", "IR", "II"),
            (data[::2].real, data[::2].imag, data[1::2].real, data[1::2].imag)))
    else:
        components = (interop.Component("real" if profile == "real-1d" else "complex", data),)
    dimensions = {} if not two_d else {
        "returned_shape": (4, 4), "storage_shape": (4, 4),
        "physical_shape": shape, "TD": (4, 8), "TDeff": (None, None),
        "axis_order": ("F1", "F2"), "trace_order": "F1-major, F2-contiguous",
    }
    if states:
        dimensions.update(canonical_shape=shape, tppi_alternation="declared_not_applied")
    acquisition = {"spectral_width_hz": 1000., "observation_frequency_mhz": 400.,
                   "carrier_hz": 1200.}
    if two_d:
        acquisition = {"axes": (
            {"SW_hz": 1000., "observation_frequency_mhz": 100., "carrier_hz": 500.},
            {"SW_hz": 1000., "observation_frequency_mhz": 400., "carrier_hz": 1200.},
        )}
    encoding = (("STATES-TPPI", "DQD") if states else ("QF", "DQD")) if two_d else (
        "QF" if profile == "real-1d" else "QSIM",)
    return interop.ReadResult(
        data=data, axes=axes, metadata={}, components=components,
        applied_corrections={"normalization": "none"}, diagnostics=(),
        format="synthetic", source="synthetic-export", domains=("time",) * data.ndim,
        encoding=encoding, dimensions=dimensions, acquisition=acquisition,
    )


def _invalid(profile, case):
    result = _result(profile)
    two_d = result.data.ndim == 2
    if case == "axes-count":
        return replace(result, axes=result.axes[:-1])
    if case == "domains":
        return replace(result, domains=("frequency",) * result.data.ndim)
    if case == "encoding":
        return replace(result, encoding=("unknown",) * result.data.ndim)
    if case == "provenance":
        return replace(result, source="x" * 200)
    if case == "provenance-utf8":
        return replace(result, source="α" * 90)
    if case in ("axis-none", "axis-unit", "axis-domain", "axis-length", "axis-shift"):
        axis = result.axes[-1]
        changes = {
            "axis-none": {"values": None}, "axis-unit": {"unit": "Hz"},
            "axis-domain": {"domain": "frequency"},
            "axis-length": {"values": axis.values[:-1]},
            "axis-shift": {"values": axis.values + .001},
        }[case]
        return replace(result, axes=(*result.axes[:-1], replace(axis, **changes)))
    if case.startswith("acq-"):
        acquisition = dict(result.acquisition)
        metadata = dict(acquisition["axes"][-1]) if two_d else acquisition
        field, value = {
            "acq-sw-zero": ("SW_hz" if two_d else "spectral_width_hz", 0),
            "acq-sw-nan": ("SW_hz" if two_d else "spectral_width_hz", np.nan),
            "acq-sw-type": ("SW_hz" if two_d else "spectral_width_hz", "1000"),
            "acq-obs-negative": ("observation_frequency_mhz", -400),
            "acq-obs-type": ("observation_frequency_mhz", True),
            "acq-obs-inf": ("observation_frequency_mhz", np.inf),
            "acq-carrier-type": ("carrier_hz", "1200"),
            "acq-carrier-nan": ("carrier_hz", np.nan),
            "acq-missing": ("carrier_hz", None),
        }[case]
        metadata[field] = value
        if two_d:
            acquisition["axes"] = (acquisition["axes"][0], metadata)
        return replace(result, acquisition=acquisition)
    if case == "non-numeric":
        return replace(result, data=np.array(["a", "b", "c", "d"]))
    if case == "extra-encoding":
        return replace(result, encoding=(*result.encoding, "extra"))
    if case == "three-d":
        return replace(result, data=result.data.reshape(1, 1, 4))
    if case == "real-data":
        return replace(result, data=result.data.real)
    if case == "odd-rows":
        return replace(result, data=result.data[:-1])
    if case == "empty-data":
        return replace(result, data=np.empty((0, 4), dtype=complex))
    if case == "components-empty":
        return replace(result, components=())
    if case == "component-name":
        return replace(result, components=(replace(result.components[0], name="wrong"),
                                           *result.components[1:]))
    if case == "component-shape":
        return replace(result, components=(replace(result.components[0], data=np.ones((1, 4))),
                                           *result.components[1:]))
    if case == "component-values":
        return replace(result, components=(replace(result.components[0],
                                                   data=result.components[0].data + 1),
                                           *result.components[1:]))
    if case.startswith("metadata-"):
        value = {"metadata-type": "invalid", "metadata-count": ({},),
                 "metadata-member": (result.acquisition["axes"][0], "invalid")}[case]
        return replace(result, acquisition={"axes": value})
    dimensions = dict(result.dimensions)
    field, value = {
        "returned-shape": ("returned_shape", (99, 4)),
        "storage-shape": ("storage_shape", (99, 4)),
        "physical-shape": ("physical_shape", (99, 4)),
        "dimension-missing": ("TD", ()), "dimension-zero": ("TD", (0, 8)),
        "dimension-odd": ("TD", (4, 7)), "dimension-large": ("TD", (99, 8)),
        "axis-order": ("axis_order", ("F2", "F1")),
        "trace-order": ("trace_order", "unknown"),
        "canonical-shape": ("canonical_shape", (99, 4)),
        "alternation": ("tppi_alternation", "applied"),
        "tdeff-count": ("TDeff", (None,)), "tdeff-active": ("TDeff", (1, None)),
    }[case]
    dimensions[field] = value
    return replace(result, dimensions=dimensions)


COMMON = ["axes-count", "domains", "encoding", "provenance", "provenance-utf8", "axis-none", "axis-unit",
          "axis-domain", "axis-length", "axis-shift", "acq-sw-zero", "acq-sw-nan",
          "acq-sw-type", "acq-obs-negative", "acq-obs-type", "acq-obs-inf",
          "acq-carrier-type", "acq-carrier-nan", "acq-missing"]
TWO_D = ["real-data", "components-empty", "component-name", "component-shape",
         "returned-shape", "storage-shape", "physical-shape", "dimension-missing",
         "dimension-zero", "dimension-odd", "axis-order", "trace-order",
         "metadata-type", "metadata-count", "metadata-member"]
CASES = [(profile, case) for profile in PROFILES for case in (
    COMMON + (TWO_D if profile in ("qf-2d", "states-tppi") else
              ["non-numeric", "extra-encoding", "three-d"])
    + (["odd-rows", "empty-data", "component-values", "dimension-large", "canonical-shape",
        "alternation", "tdeff-count", "tdeff-active"] if profile == "states-tppi" else [])
)]


def _assert_refused(tmp_path, result, existing):
    path = tmp_path / "new" / "export.fid"
    sentinel = b"original data must remain intact"
    if existing:
        path.parent.mkdir()
        path.write_bytes(sentinel)
    data = result.data.copy()
    axes = [None if axis.values is None else axis.values.copy() for axis in result.axes]
    components = [component.data.copy() for component in result.components]
    metadata = repr((dict(result.dimensions), dict(result.acquisition)))
    with pytest.raises(ValueError):
        interop.write_readresult_nmrpipe(result, path, overwrite=True)
    if existing:
        assert path.read_bytes() == sentinel
    else:
        assert not path.parent.exists()
    np.testing.assert_array_equal(result.data, data)
    for axis, expected in zip(result.axes, axes):
        np.testing.assert_array_equal(axis.values, expected)
    for component, expected in zip(result.components, components):
        np.testing.assert_array_equal(component.data, expected)
    assert repr((dict(result.dimensions), dict(result.acquisition))) == metadata


@pytest.mark.parametrize("profile,case", CASES)
@pytest.mark.parametrize("existing", [False, True])
def test_inconsistent_exports_fail_before_opening(tmp_path, profile, case, existing):
    _assert_refused(tmp_path, _invalid(profile, case), existing)


@pytest.mark.parametrize("profile,part", [
    (profile, part) for profile in PROFILES for part in
    (["real"] if profile == "real-1d" else ["real", "imag"])
])
@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf, 1e40])
@pytest.mark.parametrize("existing", [False, True])
def test_unrepresentable_samples_preserve_destination(tmp_path, profile, part, value, existing):
    result = _result(profile)
    data = result.data.copy()
    getattr(data, part).flat[0] = value
    if profile == "states-tppi":
        components = tuple(interop.Component(name, values) for name, values in zip(
            ("RR", "RI", "IR", "II"),
            (data[::2].real, data[::2].imag, data[1::2].real, data[1::2].imag)))
    else:
        components = (replace(result.components[0], data=data),)
    result = replace(result, data=data, components=components)
    _assert_refused(tmp_path, result, existing)


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("long_source", [False, True])
def test_valid_export_still_roundtrips(tmp_path, profile, long_source):
    result = _result(profile)
    if long_source:
        result = replace(result, source="x" * 300 + "/small.fid")
    original = result.data.copy()
    path = tmp_path / "valid.fid"
    interop.write_readresult_nmrpipe(result, path)
    header, data = pipe.read(str(path))
    expected = np.asarray(original, dtype="float32" if profile == "real-1d" else "complex64")
    np.testing.assert_array_equal(data, expected)
    np.testing.assert_array_equal(result.data, original)
    assert header["FDF2SW"] == 1000
    assert header["FDF2OBS"] == 400
    assert header["FDF2CAR"] == 3
    if long_source:
        assert header["FDCOMMENT"].startswith("source=small.fid;")


@pytest.mark.parametrize("existing", [False, True])
def test_wrong_result_type_does_not_touch_destination(tmp_path, existing):
    path = tmp_path / "result.fid"
    if existing:
        path.write_bytes(b"original")
    with pytest.raises(TypeError, match="ReadResult"):
        interop.write_readresult_nmrpipe(None, path, overwrite=True)
    if existing:
        assert path.read_bytes() == b"original"
    else:
        assert not path.exists()
