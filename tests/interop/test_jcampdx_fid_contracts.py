"""NTUPLES declarations and normalized 1D FID descriptions must agree."""

from dataclasses import replace

import numpy as np
import pytest

from nmrglue import interop
from test_interop_jcampdx import FID


@pytest.mark.parametrize("old,new,message", [
    ("DATA CLASS=NTUPLES", "DATA CLASS=XYDATA", "NTUPLES form"),
    ("##NTUPLES=NMR FID", "##NUMDIM=2\n##NTUPLES=NMR FID", "1D NMR FID"),
    ("SYMBOL=X,R,I", "SYMBOL=X,I,R", "page symbols"),
    ("UNITS=SECONDS,ARBITRARY UNITS,ARBITRARY UNITS", "UNITS=SECONDS,VOLTS,AMPS", "matching R/I units"),
    ("VAR_DIM=3,3,3", "VAR_DIM=3,3", "numeric VARDIM columns"),
    ("VAR_DIM=3,3,3", "VAR_DIM=3,bad,3", "numeric VARDIM columns"),
    ("VAR_DIM=3,3,3", "VAR_DIM=3,inf,3", "finite VARDIM columns"),
    ("VAR_DIM=3,3,3", "VAR_DIM=2.5,2.5,2.5", "equally sized components"),
    ("VAR_DIM=3,3,3", "VAR_DIM=1,1,1", "equally sized components"),
    ("##FIRST=", "##NPOINTS=4\n##FIRST=", "NPOINTS disagrees"),
    ("FIRST=0.001,2,10", "FIRST=-0.001,2,10", "increasing times"),
    ("LAST=0.003,6,14", "LAST=0.001,6,14", "increasing times"),
    ("FACTOR=0.001,2,0.5", "FACTOR=0,2,0.5", "valid X/R/I factors"),
    ("FACTOR=0.001,2,0.5", "FACTOR=-1,2,0.5", "valid X/R/I factors"),
    ("FACTOR=0.001,2,0.5", "FACTOR=0.001,0,0.5", "valid X/R/I factors"),
    ("FIRST=0.001,2,10", "FIRST=nan,2,10", "finite FIRST columns"),
    ("LAST=0.003,6,14", "LAST=0.003,6,bad", "numeric LAST columns"),
    ("##NTUPLES=", "##.OBSERVE FREQUENCY=0\n##NTUPLES=", "positive.*FREQUENCY"),
])
def test_fid_reader_rejects_contradictory_declarations(tmp_path, old, new, message):
    path = tmp_path / "fid.dx"
    text = FID.replace(old, new)
    assert text != FID
    path.write_text(text)
    before = path.read_bytes()
    with pytest.raises(ValueError, match=message):
        interop.read_jcampdx_fid(path)
    assert path.read_bytes() == before


@pytest.mark.parametrize("last", [np.nextafter(0., 1.), 1e-323, 1e-320])
def test_fid_rejects_zero_or_unrepresentable_reciprocal_time_step(tmp_path, last):
    text = FID.replace("FIRST=0.001,", "FIRST=0,")
    text = text.replace("LAST=0.003,", f"LAST={last},")
    path = tmp_path / "collapsed.dx"
    path.write_text(text)
    with pytest.raises(ValueError, match="finite positive sampling rate"):
        interop.read_jcampdx_fid(path)
    assert path.read_text() == text


@pytest.mark.parametrize("factor,width", [(1e-308, 1e308), (1e307, 1e-307)])
def test_fid_preserves_representable_extreme_time_grids(tmp_path, factor, width):
    text = FID.replace("FIRST=0.001,", f"FIRST={factor},")
    text = text.replace("LAST=0.003,", f"LAST={3 * factor},")
    text = text.replace("FACTOR=0.001,", f"FACTOR={factor},")
    path = tmp_path / "finite.dx"
    path.write_text(text)
    result = interop.normalize_jcampdx_fid(interop.read_jcampdx_fid(path), conjugation="none")
    np.testing.assert_allclose(result.axes[0].values, np.array([1., 2., 3.]) * factor,
                               rtol=1e-14, atol=0)
    assert result.acquisition["spectral_width_hz"] == pytest.approx(width, rel=1e-14, abs=0)
    np.testing.assert_array_equal(result.data, [2 + 10j, 4 + 12j, 6 + 14j])
    assert path.read_text() == text


@pytest.mark.parametrize("unit", ["SECOND", "SECONDS", "S"])
@pytest.mark.parametrize("page_symbol", [False, True])
def test_fid_optional_page_columns_preserve_scaled_complex_samples(tmp_path, unit, page_symbol):
    text = FID.replace("UNITS=SECONDS,", f"UNITS={unit},")
    text = text.replace("##FIRST=", "##NPOINTS=3\n##FIRST=")
    if page_symbol:
        for key in ("SYMBOL", "UNITS", "VAR_DIM", "FIRST", "LAST", "FACTOR"):
            line = next(line for line in text.splitlines() if line.startswith(f"##{key}="))
            suffix = {"SYMBOL": "N", "UNITS": "", "VAR_DIM": "2",
                      "FIRST": "1", "LAST": "2", "FACTOR": "1"}[key]
            text = text.replace(line, line + "," + suffix)
        text = text.replace("##UNITS=", "##VAR_TYPE=INDEPENDENT,DEPENDENT,DEPENDENT,PAGE\n##UNITS=")
    else:
        text = text.replace("##UNITS=", "##VAR_TYPE=INDEPENDENT,DEPENDENT,DEPENDENT\n##UNITS=")
    path = tmp_path / "valid.dx"
    path.write_text(text)
    before = path.read_bytes()
    result = interop.read_jcampdx_fid(path)
    normalized = interop.normalize_jcampdx_fid(result, conjugation="none")
    np.testing.assert_array_equal(normalized.data, [2 + 10j, 4 + 12j, 6 + 14j])
    np.testing.assert_array_equal(normalized.axes[0].values, [.001, .002, .003])
    assert normalized.acquisition["dwell_time_s"] == pytest.approx(.001, rel=1e-14, abs=0)
    assert normalized.acquisition["spectral_width_hz"] == pytest.approx(1000., rel=1e-14, abs=0)
    assert path.read_bytes() == before


@pytest.mark.parametrize("change", ["dimensions", "encoding", "domains", "corrections", "components",
                                    "real", "imaginary", "axis_unit", "axis_values", "axis_reference"])
def test_normalization_rejects_forged_fid_descriptions(tmp_path, change):
    path = tmp_path / "source.dx"
    path.write_text(FID)
    source = interop.read_jcampdx_fid(path)
    before = source.data.copy()
    options = {
        "dimensions": {"dimensions": {"points": 4}},
        "encoding": {"encoding": ("real",)},
        "domains": {"domains": ("frequency",)},
        "corrections": {"applied_corrections": {"real_factor": 1., "imaginary_factor": .5}},
        "components": {"components": source.components[::-1]},
    }
    if change in ("real", "imaginary"):
        components = list(source.components)
        index = 0 if change == "real" else 1
        components[index] = replace(components[index], data=components[index].data + 1)
        altered = replace(source, components=tuple(components))
    elif change.startswith("axis_"):
        axis = source.axes[0]
        fields = {"axis_unit": {"unit": "ms"}, "axis_values": {"values": axis.values[::-1]},
                  "axis_reference": {"reference": interop.Reference(observation_frequency=400., observation_frequency_unit="MHz")}}
        altered = replace(source, axes=(replace(axis, **fields[change]),))
    else:
        altered = replace(source, **options[change])
    with pytest.raises(ValueError, match="disagrees with its FID"):
        interop.normalize_jcampdx_fid(altered, conjugation="none")
    np.testing.assert_array_equal(source.data, before)
    assert path.read_text() == FID
