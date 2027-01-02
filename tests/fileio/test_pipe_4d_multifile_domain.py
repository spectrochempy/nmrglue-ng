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


@pytest.mark.parametrize("mask_name", ["plane%03d.ft4", "plane%02d_%03d.ft4"])
@pytest.mark.parametrize("swap_outer", [False, True])
@pytest.mark.parametrize("crop", [None, "plain", "no_count", "calibrated", "bad_size"])
def test_multifile_4d_reads_mixed_domain_plane_bytes(tmp_path, mask_name,
                                                     swap_outer, crop):
    shape = (4, 6, 3, 5)
    ramp = np.arange(np.prod(shape), dtype="float32").reshape(shape)
    data = ramp + 1j * (-ramp - 2)
    stored = np.concatenate((data.real, data.imag), axis=-1)

    # Header word offsets and plane layout are defined in NMRPipe's fdatap.h.
    header = np.zeros(512, dtype="<f4")
    header[2] = 2.345
    header[9] = 4
    header[24:28] = [2, 1, 4, 3] if swap_outer else [2, 1, 3, 4]
    header[55] = 1
    header[99] = shape[3]
    header[219] = shape[2]
    header[442] = shape[0] * shape[1]

    # The outermost axis is real time-domain; the other is complex frequency-domain.
    header[[15, 32]] = [shape[1], shape[0]]
    real_quad, real_ft, real_td = (51, 200, 388) if swap_outer else (54, 201, 389)
    header[[real_quad, real_ft, real_td]] = [1, 7, shape[0]]
    if swap_outer:
        ft_flag, ft_size, td_size, x1, xn = (31, 201, 389, 263, 264)
    else:
        ft_flag, ft_size, td_size, x1, xn = (13, 200, 388, 261, 262)
    header[[ft_flag, ft_size, td_size]] = [1, 3, 2]
    if crop is not None:
        header[[ft_size, td_size]] = [6, 3]
        header[real_ft] = shape[0]
    if crop == "no_count":
        header[442] = 0
    if crop in ("calibrated", "bad_size"):
        header[[x1, xn]] = [2, 4]
    if crop == "calibrated":
        header[td_size] = 2
    if crop == "bad_size":
        header[15] = 1

    mask = str(tmp_path / mask_name)
    for a in range(shape[0]):
        for z in range(shape[1]):
            number = (a + 1, z + 1) if mask_name.count("%") == 2 else a * shape[1] + z + 1
            (tmp_path / (mask_name % number)).write_bytes(
                header.tobytes() + stored[a, z].astype("<f4").tobytes()
            )

    for read in (pipe.read, pipe.read_lowmem):
        _, restored = read(mask)
        assert restored.shape == shape
        assert restored.dtype == data.dtype
        np.testing.assert_array_equal(restored[:], data)


@pytest.mark.parametrize("axis_order", [(3, 1, 2, 4), (4, 1, 3, 2)])
def test_multifile_4d_reads_planes_after_outer_axis_transpose(tmp_path, axis_order):
    shape = (2, 3, 4, 5)
    data = np.arange(np.prod(shape), dtype="float32").reshape(shape)

    header = np.zeros(512, dtype="<f4")
    header[2] = 2.345
    header[9] = 4
    header[24:28] = axis_order
    header[[15, 32]] = [shape[1], shape[0]]
    header[[51, 54, 55, 56, 106]] = 1
    header[[13, 31, 220, 222]] = 1
    header[99], header[219], header[442] = shape[3], shape[2], shape[0] * shape[1]
    ft_sizes = {1: 98, 2: 96, 3: 200, 4: 201}
    for size, axis in zip(reversed(shape), axis_order):
        header[ft_sizes[axis]] = size

    mask = str(tmp_path / "transposed%03d_%03d.ft4")
    for a in range(shape[0]):
        for z in range(shape[1]):
            (tmp_path / f"transposed{a + 1:03d}_{z + 1:03d}.ft4").write_bytes(
                header.tobytes() + data[a, z].astype("<f4").tobytes()
            )
    for read in (pipe.read, pipe.read_lowmem):
        _, restored = read(mask)
        assert restored.dtype == data.dtype
        assert restored.shape == shape
        np.testing.assert_array_equal(restored[:], data)


@pytest.mark.parametrize("mask_name", ["plane%03d.ft4", "plane%02d_%03d.ft4"])
@pytest.mark.parametrize("shape", [(4, 8, 3, 5), (1, 8, 3, 5)])
def test_multifile_4d_preserves_stored_extent_and_real_xy(tmp_path, mask_name, shape):
    # EXT without -sw can leave both Z calibration sizes stale (FTSIZE 6,
    # TDSIZE 3) while changing stored Z to 8. X and Y are real; Z is complex.
    header = np.zeros(512, dtype="<f4")
    header[2], header[9] = 2.345, 4
    header[24:28] = [2, 1, 3, 4]
    header[[54, 55, 56]] = 1
    header[[13, 31]] = 1
    header[200], header[388], header[201] = 6, 3, shape[0]
    header[[15, 32, 219, 99, 442]] = [
        shape[1], shape[0], shape[2], shape[3], shape[0] * shape[1],
    ]
    data = np.arange(np.prod(shape), dtype="<f4").reshape(shape)

    mask = str(tmp_path / mask_name)
    for a in range(shape[0]):
        for z in range(shape[1]):
            number = (a + 1, z + 1) if mask_name.count("%") == 2 else a * shape[1] + z + 1
            (tmp_path / (mask_name % number)).write_bytes(
                header.tobytes() + data[a, z].tobytes())

    _, eager = pipe.read(mask)
    _, lazy = pipe.read_lowmem(mask)
    assert eager.shape == lazy.shape == shape
    np.testing.assert_array_equal(eager, data)
    np.testing.assert_array_equal(lazy[:, -1], np.squeeze(data[:, -1]))


@pytest.mark.parametrize("mask_name", ["plane%03d.ft4", "plane%02d_%03d.ft4"])
@pytest.mark.parametrize("frequency", [False, True])
@pytest.mark.parametrize("missing_last_plane", [False, True])
def test_multifile_4d_reads_legacy_real_fourth_axis(
        tmp_path, mask_name, frequency, missing_last_plane):
    shape = (4, 6, 3, 5)
    header = np.zeros(512, dtype="<f4")
    header[2], header[9] = 2.345, 4
    header[24:28] = [2, 1, 3, 4]
    header[[51, 54, 55, 56, 106]] = 1
    header[[13, 31]] = int(frequency)
    header[[200, 201, 388, 389]] = [shape[1], shape[0], shape[1], shape[0]]
    # Older nmrglue emitted FDF4SIZE=1 and a count based on that value.
    header[[15, 32, 219, 99, 442]] = [shape[1], 1, shape[2], shape[3], shape[1]]
    data = np.arange(np.prod(shape), dtype="<f4").reshape(shape)

    mask = str(tmp_path / mask_name)
    for a in range(shape[0]):
        for z in range(shape[1]):
            number = (a + 1, z + 1) if mask_name.count("%") == 2 else a * shape[1] + z + 1
            (tmp_path / (mask_name % number)).write_bytes(
                header.tobytes() + data[a, z].tobytes())

    if missing_last_plane:
        last_index = (shape[0], shape[1]) if mask_name.count("%") == 2 else shape[0] * shape[1]
        (tmp_path / (mask_name % last_index)).unlink()

    _, lazy = pipe.read_lowmem(mask)
    assert lazy.shape == shape
    if missing_last_plane:
        with pytest.raises(OSError, match="File not found"):
            pipe.pipe_4d(mask, fcheck=True)
        with pytest.raises(FileNotFoundError):
            pipe.read(mask)
        np.testing.assert_array_equal(lazy[-1, -2], data[-1, -2])
    else:
        _, eager = pipe.read(mask)
        assert eager.shape == shape
        np.testing.assert_array_equal(eager, data)
        np.testing.assert_array_equal(lazy[:], data)
