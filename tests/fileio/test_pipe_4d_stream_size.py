import numpy as np
import pytest

from nmrglue.fileio import fileiobase, pipe


@pytest.mark.parametrize("complex_f4", [False, True])
def test_stream_4d_keeps_both_outer_axis_sizes(tmp_path, complex_f4):
    shape = (4, 6, 3, 5)
    udic = fileiobase.create_blank_udic(4)
    for axis, size in enumerate(shape):
        udic[axis].update(size=size, time=False, freq=True,
                          complex=axis in (0, 3) and complex_f4,
                          encoding="direct" if axis == 3 else "magnitude")

    data = np.arange(np.prod(shape), dtype="float32").reshape(shape)
    if complex_f4:
        data = (data + 1j * (-data - 3)).astype("complex64")
    dic = pipe.create_dic(udic)
    dic["FDPIPEFLAG"] = 1.0
    assert dic["FDF4SIZE"] == shape[0]
    assert dic["FDF3SIZE"] == shape[1]
    assert dic["FDFILECOUNT"] == shape[0] * shape[1]
    filename = str(tmp_path / "stream.ft4")
    pipe.write(filename, dic, data)
    for read in (pipe.read, pipe.read_lowmem):
        _, restored = read(filename)
        assert restored.shape == shape
        np.testing.assert_array_equal(restored[:], data)
