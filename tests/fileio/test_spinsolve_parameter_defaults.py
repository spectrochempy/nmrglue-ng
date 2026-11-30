"""The public read() contract documents None as the standard parameter name."""

from pathlib import Path
import struct

import numpy as np
import pytest

from nmrglue.fileio import spinsolve


@pytest.mark.parametrize("kwargs,acquname,procname", [
    ({"acqupar": None}, "acqu.par", "proc.par"),
    ({"procpar": None}, "acqu.par", "proc.par"),
    ({"acqupar": None, "procpar": None}, "acqu.par", "proc.par"),
    ({"acqupar": None, "procpar": Path("custom proc.par")}, "acqu.par", "custom proc.par"),
    ({"acqupar": Path("custom acqu.par"), "procpar": None}, "custom acqu.par", "proc.par"),
    ({}, "acqu.par", "proc.par"),
    ({"acqupar": "custom acqu.par", "procpar": "custom proc.par"},
     "custom acqu.par", "custom proc.par"),
])
@pytest.mark.parametrize("parameters_exist", [False, True])
def test_optional_parameter_names_use_documented_defaults(
        tmp_path, kwargs, acquname, procname, parameters_exist):
    raw = struct.pack("<8I6f", 0, 0, 0, 0, 2, 1, 1, 1,
                      0.0, 0.5, 1.0, 0.25, -2.0, -0.5)
    (tmp_path / "data.1d").write_bytes(raw)
    acqu = ('bandwidth=5\nb1Freq=43.5\nlowestFrequency=-2500\n'
            'rxChannel="1H"\nlabel="a=b"\n')
    proc = ' label = "first = second"\n'
    if parameters_exist:
        (tmp_path / acquname).write_text(acqu)
        (tmp_path / procname).write_text(proc)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}

    dic, actual = spinsolve.read(tmp_path, **kwargs)

    assert dic["acqu"] == ({"bandwidth": 5, "b1Freq": 43.5,
                            "lowestFrequency": -2500, "rxChannel": "1H", "label": "a=b"}
                           if parameters_exist else {})
    assert dic["proc"] == ({"label": '"first = second"'} if parameters_exist else {})
    assert dic["spectrum"]["filename"] == "data.1d"
    np.testing.assert_array_equal(dic["spectrum"]["xaxis"], [0.0, 0.5])
    np.testing.assert_array_equal(actual, [1 + 0.25j, -2 - 0.5j])
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before
