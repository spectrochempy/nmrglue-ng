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


@pytest.mark.parametrize("transpose_flag", [0, 1])
@pytest.mark.parametrize("time,complex_data", [(False, True), (True, False)])
def test_multifile_3d_reads_transposed_plane_bytes(tmp_path, transpose_flag,
                                                    time, complex_data):
    shape = (2, 4, 5)
    real = np.arange(np.prod(shape), dtype="float32").reshape(shape)
    data = real + 1j * (-real - 1) if complex_data else real
    stored = np.concatenate((data.real, data.imag), axis=-1) if complex_data else data
    # Header word offsets and plane layout are defined in NMRPipe's fdatap.h.
    header = np.zeros(512, dtype="<f4")
    header[2] = 2.345
    header[9] = 3
    header[24:28] = [1, 2, 3, 4]
    header[221] = transpose_flag
    header[55:57] = [not complex_data, complex_data]
    header[222] = not time
    header[220] = 1
    header[99] = shape[2]
    header[106] = 0
    header[219] = shape[1] if complex_data else shape[1] // 2
    header[13] = header[51] = 1
    header[15] = header[200] = shape[0]
    header[442] = shape[0]

    mask = str(tmp_path / "transposed%03d.fid")
    for number, plane in enumerate(stored, 1):
        (tmp_path / f"transposed{number:03d}.fid").write_bytes(
            header.tobytes() + plane.astype("<f4").tobytes()
        )

    for read in (pipe.read, pipe.read_lowmem):
        _, restored = read(mask)
        assert restored.dtype == data.dtype
        assert restored.shape == shape
        np.testing.assert_array_equal(restored[:], data)
