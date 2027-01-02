import numpy as np
import pytest

from nmrglue.fileio import fileiobase, pipe


@pytest.mark.parametrize("time", [False, True])
@pytest.mark.parametrize("complex_data", [False, True])
def test_multifile_3d_uses_direct_quadrature(tmp_path, time, complex_data):
    shape = (4, 6, 8)
    data = np.arange(np.prod(shape), dtype="float32").reshape(shape)
    if complex_data:
        data = (data + 1j * (-data - 1)).astype("complex64")

    udic = fileiobase.create_blank_udic(3)
    for axis, size in enumerate(shape):
        complex_axis = complex_data and axis == 2
        udic[axis].update(size=size, time=time, freq=not time,
                          complex=complex_axis,
                          encoding="direct" if axis == 2 else "magnitude")

    mask = str(tmp_path / "plane%03d.fid")
    pipe.write(mask, pipe.create_dic(udic), data)
    for read in (pipe.read, pipe.read_lowmem):
        _, restored = read(mask)
        assert restored.dtype == data.dtype
        assert restored.shape == shape
        np.testing.assert_array_equal(restored[:], data)
