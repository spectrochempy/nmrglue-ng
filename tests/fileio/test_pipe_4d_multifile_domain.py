import numpy as np
import pytest

from nmrglue.fileio import fileiobase, pipe


@pytest.mark.parametrize("mask_name", ["plane%03d.ft4", "plane%02d_%03d.ft4"])
@pytest.mark.parametrize("time,complex_indirect", [(False, True), (True, False),
                                                  (False, False), (True, True)])
def test_multifile_4d_uses_outer_axis_domains(tmp_path, mask_name, time,
                                              complex_indirect):
    shape = (4, 6, 3, 5)
    udic = fileiobase.create_blank_udic(4)
    for axis, size in enumerate(shape):
        direct = axis == 3
        udic[axis].update(size=size, time=time, freq=not time,
                          complex=direct or (axis < 2 and complex_indirect),
                          encoding="direct" if direct else "magnitude")

    ramp = np.arange(np.prod(shape), dtype="float32").reshape(shape)
    data = (ramp + 1j * (-ramp - 2)).astype("complex64")
    dic = pipe.create_dic(udic)
    mask = str(tmp_path / mask_name)
    pipe.write(mask, dic, data)
    for read in (pipe.read, pipe.read_lowmem):
        _, restored = read(mask)
        assert restored.dtype == data.dtype
        assert restored.shape == shape
        np.testing.assert_array_equal(restored[:], data)
