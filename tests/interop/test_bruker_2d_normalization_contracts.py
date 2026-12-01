"""Reject contradictory processed-plane descriptions without changing source data."""

from dataclasses import replace

import numpy as np
import pytest

from nmrglue import interop
from test_interop_bruker_pdata_2d import write_planes


def _result(path, *, scaled=True):
    write_planes(path)
    return interop.read_bruker_pdata_2d(path, scale_data=scaled)


def _reject_unchanged(path, source, altered, message, **options):
    files = {p.name: p.read_bytes() for p in path.iterdir()}
    before = [c.data.copy() for c in source.components]
    altered_before = [c.data.copy() for c in altered.components]
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        with pytest.raises(ValueError, match=message):
            interop.normalize_bruker_pdata_2d(altered, **options)
    for component, expected in zip(source.components, before, strict=True):
        np.testing.assert_array_equal(component.data, expected)
    for component, expected in zip(altered.components, altered_before, strict=True):
        np.testing.assert_array_equal(component.data, expected)
    assert {p.name: p.read_bytes() for p in path.iterdir()} == files


@pytest.mark.parametrize("field,value", [
    ("axis_order", ("F2", "F1")), ("shape", (6, 4)),
    ("submatrix_shape", (1, 3)), ("extra", True),
])
def test_normalization_rejects_contradictory_dimensions(tmp_path, field, value):
    source = _result(tmp_path)
    altered = replace(source, dimensions={**source.dimensions, field: value})
    _reject_unchanged(tmp_path, source, altered, "geometry disagrees")


@pytest.mark.parametrize("field,value", [
    ("domains", ("time", "frequency")), ("encoding", ("complex", "stored")),
])
def test_normalization_rejects_contradictory_representation(tmp_path, field, value):
    source = _result(tmp_path)
    altered = replace(source, **{field: value})
    _reject_unchanged(tmp_path, source, altered, "geometry disagrees")


@pytest.mark.parametrize("axis_index", [0, 1])
@pytest.mark.parametrize("field", ["values", "unit", "domain", "direction", "label", "reference"])
def test_normalization_checks_every_axis_descriptor(tmp_path, axis_index, field):
    source = _result(tmp_path)
    axis = source.axes[axis_index]
    values = {"values": axis.values[::-1], "unit": "ppm", "domain": "time",
              "direction": "increasing", "label": "other",
              "reference": replace(axis.reference, observation_frequency=123.)}
    axes = list(source.axes)
    axes[axis_index] = replace(axis, **{field: values[field]})
    _reject_unchanged(tmp_path, source, replace(source, axes=tuple(axes)), "axes disagree")


@pytest.mark.parametrize("corrections", [
    {}, {"scale_data": 1, "NC_proc": -3}, {"scale_data": True},
    {"scale_data": True, "NC_proc": -2},
    {"scale_data": True, "NC_proc": -3, "RG": 4},
])
def test_normalization_requires_exact_scaling_provenance(tmp_path, corrections):
    source = _result(tmp_path)
    _reject_unchanged(tmp_path, source, replace(source, applied_corrections=corrections),
                      "scale_data|scaling disagrees")


@pytest.mark.parametrize("scaled", [False, True])
@pytest.mark.parametrize("change", ["shape", "dtype", "complex", "primary"])
def test_normalization_rejects_inconsistent_component_data(tmp_path, scaled, change):
    source = _result(tmp_path, scaled=scaled)
    components = list(source.components)
    if change == "primary":
        altered = replace(source, data=source.data + 1)
    else:
        plane = components[1].data
        data = {"shape": plane[:, :-1], "dtype": plane.astype("float32"),
                "complex": plane.astype("complex128")}[change]
        components[1] = replace(components[1], data=data)
        altered = replace(source, components=tuple(components))
    _reject_unchanged(tmp_path, source, altered, "component data disagrees")


@pytest.mark.parametrize("reference", ["processing", "acquisition"])
@pytest.mark.parametrize("section,key,value,message", [
    ("acqus", "RG", 0., "positive finite gain"),
    ("acqus", "RG", 1e-320, "positive finite gain"),
    ("acqus", "RG", 1e-307, "non-finite values"),
    ("acqus", "SFO1", 0., "positive SFO1"),
    ("acqu2s", "SFO1", 0., "positive SFO1"),
])
def test_public_normalization_checks_gain_and_both_observations(tmp_path, reference, section, key, value, message):
    source = _result(tmp_path)
    metadata = {**source.metadata,
                "acqus": {"RG": 4., "SFO1": 500., "SW": 4.8},
                "acqu2s": {"SFO1": 100., "SW": 8.}}
    metadata[section][key] = value
    altered = replace(source, metadata=metadata)
    _reject_unchanged(tmp_path, source, altered, message, axis_reference=reference)


def test_public_channels_require_recorded_storage_scaling(tmp_path):
    source = _result(tmp_path, scaled=False)
    _reject_unchanged(tmp_path, source, source, "requires NC_proc storage scaling",
                      axis_reference="processing")


@pytest.mark.parametrize("exponent", [-1023, 1023, 1022])
def test_reader_rejects_unrepresentable_storage_scaling(tmp_path, exponent):
    write_planes(tmp_path, direct={"NC_proc": exponent})
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    with np.errstate(over="ignore"):
        with pytest.raises(ValueError, match="scaling range|non-finite"):
            interop.read_bruker_pdata_2d(tmp_path)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before
