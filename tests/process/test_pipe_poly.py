"""Polynomial baseline correction with NMRPipe coordinates and headers."""

import subprocess

import numpy as np
import pytest
from scipy.integrate import trapezoid

from nmrglue import pipe, pipe_proc, proc_bl
from nmrglue.fileio import fileiobase


def _header(shape):
    udic = fileiobase.create_blank_udic(len(shape))
    for axis, size in enumerate(shape):
        udic[axis].update(
            size=size, complex=False, time=False, freq=True,
            obs=125.0 * (axis + 1), sw=2000.0 + 300.0 * axis, car=780.0,
        )
    return pipe.create_dic(udic)


@pytest.mark.parametrize("support", [
    {"regions": [(1, 2), (2, 3), (4, 4), (7, 8)]},
    {"nodes": np.array([8, 7, 1, 2, 3, 4, 8])},
])
def test_explicit_point_union(support):
    data = np.array([2, 6, 9, 3, 99, -10, 4, 1], dtype=">i4")
    data.flags.writeable = False
    expected = proc_bl.poly_fd(
        data, degree=1, baseline_mask=[True, True, True, True, False, False, True, True],
    )
    _, actual = pipe_proc.poly(_header(data.shape), data, degree=1, **support)
    assert actual.dtype == np.float32
    np.testing.assert_array_equal(actual, expected.astype(np.float32))


@pytest.mark.parametrize("degree", [0, 1, 2])
@pytest.mark.parametrize("ndim", [1, 2])
def test_known_background_and_pipe_round_trip(tmp_path, degree, ndim):
    grid = np.linspace(-1, 1, 513)
    amplitude = np.array([.50, -.25])[:ndim, None]
    background = amplitude * sum(grid**power for power in range(degree + 1))
    signal = np.zeros_like(background)
    signal[0, 100:140] = .25
    if ndim == 2:
        signal[1, 220:260] = -.375
    if ndim == 1:
        background, signal = background[0], signal[0]
    data = (background + signal).astype(np.float32)
    source = str(tmp_path / "source.ft")
    target = str(tmp_path / "corrected.ft")
    pipe.write(source, _header(data.shape), data)
    header, data = pipe.read(source)
    original_header = dict(header)
    original_data = data.copy()
    header_out, corrected = pipe_proc.poly(
        header, data, degree=degree, regions=[(1, 100), (141, 220), (261, 513)],
    )

    assert header_out is header
    expected_updates = {
        "FDMIN": float(corrected.min()), "FDDISPMIN": float(corrected.min()),
        "FDMAX": float(corrected.max()), "FDDISPMAX": float(corrected.max()),
        "FDSCALEFLAG": 1.0,
    }
    assert header == original_header | expected_updates
    np.testing.assert_array_equal(data, original_data)
    pipe.write(target, header, corrected)
    reread_header, reread = pipe.read(target)
    assert reread_header == header
    np.testing.assert_array_equal(reread, corrected)
    for dim in range(ndim):
        before = pipe.make_uc(original_header, data, dim=dim)
        after = pipe.make_uc(reread_header, reread, dim=dim)
        np.testing.assert_array_equal(before.ppm_scale(), after.ppm_scale())
        np.testing.assert_array_equal(before.hz_scale(), after.hz_scale())

    atol = np.finfo(np.float32).eps * np.max(np.abs(data))
    np.testing.assert_allclose(data - corrected, background, rtol=0, atol=atol)
    np.testing.assert_allclose(corrected, signal, rtol=0, atol=atol)
    for trace, ideal in zip(np.atleast_2d(corrected), np.atleast_2d(signal)):
        peak = ideal != 0
        np.testing.assert_allclose(
            trapezoid(trace[peak]), trapezoid(ideal[peak]),
            rtol=0, atol=atol * (np.count_nonzero(peak) - 1),
        )


def test_stored_axis_after_pipe_transpose():
    data = np.arange(32.0).reshape(4, 8)[:, ::2] ** 2
    data.flags.writeable = False
    header = _header(data.shape)
    header["FDF1FTFLAG"] = 0.0
    _, rows = pipe_proc.poly(header, data, degree=0, nodes=[1, 4])
    np.testing.assert_array_equal(rows, data - data[:, [0, -1]].mean(axis=1, keepdims=True))

    header["FDF1FTFLAG"] = 1.0
    header["FDF2FTFLAG"] = 0.0
    header, transposed = pipe_proc.tp(header, data)
    assert header["FDDIMORDER"][0] == 1
    _, columns = pipe_proc.poly(header, transposed, degree=0, nodes=[1, 4])
    np.testing.assert_array_equal(columns.T, data - data[[0, -1]].mean(axis=0))


@pytest.mark.parametrize(("order", "data", "expected"), [
    ((1, 2, 3, 4), [3, 3, 7, 3], [0, 0, 4, 0]),
    ((3, 2, 1, 4), [[3, 3, 7, 3], [4, 4, 0, 4]], [[0, 0, 4, 0], [0, 0, -4, 0]]),
])
def test_stored_pipe_axis_can_have_a_different_physical_label(tmp_path, order, data, expected):
    data = np.asarray(data, dtype=np.float32)
    header = _header(data.shape)
    header["FDDIMORDER"] = list(map(float, order))
    for index, dimension in enumerate(order, start=1):
        header[f"FDDIMORDER{index}"] = float(dimension)
    header["FDTRANSPOSED"] = float(order[0] == 1)
    for field in ("FTFLAG", "QUADFLAG", "SW", "OBS", "CAR", "ORIG"):
        header[f"FDF{order[0]}{field}"] = header[f"FDF2{field}"]
    header["FDF2FTFLAG"] = 0.0

    source = str(tmp_path / "source.ft")
    target = str(tmp_path / "corrected.ft")
    pipe.write(source, header, data)
    header, data = pipe.read(source)
    original_axis = pipe.make_uc(header, data)
    header, corrected = pipe_proc.poly(header, data, degree=0, nodes=[1, 4])
    pipe.write(target, header, corrected)
    reread_header, reread = pipe.read(target)

    assert reread_header["FDDIMORDER"] == list(order)
    np.testing.assert_array_equal(reread, expected)
    np.testing.assert_array_equal(pipe.make_uc(reread_header, reread).hz_scale(), original_axis.hz_scale())


def test_inactive_axis_may_have_interleaved_complex_rows(tmp_path):
    data = np.arange(32, dtype=np.float32).reshape(4, 8)
    header = _header(data.shape)
    header.update(FDF1QUADFLAG=0.0, FDF1FTFLAG=0.0, FDQUADFLAG=0.0, FDSPECNUM=2.0)
    header_out, corrected = pipe_proc.poly(header, data, degree=0, nodes=[1, 8])
    path = str(tmp_path / "mixed.ft2")
    pipe.write(path, header_out, corrected)
    reread_header, reread = pipe.read(path)
    assert reread_header["FDSPECNUM"] == 2.0
    assert reread_header["FDF1QUADFLAG"] == 0.0
    np.testing.assert_array_equal(reread, data - data[:, [0, -1]].mean(axis=1, keepdims=True))


@pytest.mark.parametrize("ndim", [1, 2])
@pytest.mark.parametrize("auto_options", [{}, {
    "noise_sigma": .02, "threshold": 4.5, "background_fraction": .4,
}])
def test_automatic_replays_kernel(ndim, auto_options):
    rng = np.random.default_rng(501)
    grid = np.linspace(-1, 1, 513)
    data = .2 + .1 * grid + rng.normal(size=(ndim, len(grid))) * np.array([.01, .02])[:ndim, None]
    data[:, 235:275] += np.array([.2, -.3])[:ndim, None]
    if ndim == 1:
        data = data[0]

    exclude_mask = np.zeros(513, dtype=bool)
    exclude_mask[[0, -1]] = True
    exclude_mask[233:280] = True
    expected, _, _ = proc_bl.poly_fd_auto(
        data, degree=1, window=15, exclude_mask=exclude_mask, axis=-1, **auto_options,
    )
    _, actual = pipe_proc.poly(
        _header(data.shape), data, degree=1, auto=True, window=15,
        exclude_regions=[(1, 1), (513, 513), (234, 280)], **auto_options,
    )
    np.testing.assert_array_equal(actual, expected.astype(np.float32))


@pytest.mark.parametrize(("kwargs", "error"), [
    ({}, ValueError),
    ({"regions": []}, ValueError),
    ({"nodes": []}, ValueError),
    ({"regions": [(1, 4)], "nodes": []}, ValueError),
    ({"regions": [(4, 1)]}, ValueError),
    ({"regions": [(1, 2, 3)]}, ValueError),
    ({"nodes": [[1, 2]]}, TypeError),
    ({"nodes": [0]}, ValueError),
    ({"nodes": [9]}, ValueError),
    ({"nodes": [True]}, TypeError),
    ({"nodes": [np.bool_(True)]}, TypeError),
    ({"nodes": [np.timedelta64(2, "s")]}, TypeError),
    ({"nodes": ["1ppm"]}, TypeError),
    ({"nodes": [1.0]}, TypeError),
    ({"auto": 1, "window": 5}, TypeError),
    ({"auto": True}, ValueError),
    ({"auto": True, "window": 5, "nodes": []}, ValueError),
    ({"auto": True, "window": 6}, ValueError),
    ({"nodes": [1, 8], "window": 5}, ValueError),
    ({"nodes": [1, 8], "exclude_regions": []}, ValueError),
    ({"nodes": [1, 8], "noise_sigma": 1}, ValueError),
    ({"nodes": [1, 8], "threshold": 3.5}, ValueError),
    ({"nodes": [1, 8], "background_fraction": .3}, ValueError),
    ({"nodes": [1], "nw": 1}, TypeError),
])
def test_invalid_support_and_modes(kwargs, error):
    with pytest.raises(error):
        pipe_proc.poly(_header((8,)), np.ones(8), degree=0, **kwargs)


@pytest.mark.parametrize("changes", [
    {"FDDIMCOUNT": 1}, {"FDSIZE": 7}, {"FDSPECNUM": 1},
    {"FDDIMORDER": [1, 2, 3, 4]}, {"FDDIMORDER": []}, {"FDDIMORDER1": 1},
    {"FDTRANSPOSED": 2}, {"FDTRANSPOSED": 1, "FDF1QUADFLAG": 0.0},
    {"FDDIMORDER": [2, 2, 3, 4], "FDDIMORDER2": 2},
    {"FDDIMORDER": [2.5, 1, 3, 4], "FDDIMORDER1": 2.5}, {"FDF2FTFLAG": 0.0}, {"FDF2FTFLAG": 1.1},
    {"FDF2QUADFLAG": 0.0},
])
def test_inconsistent_header(changes):
    header = _header((2, 8)) | changes
    original = header.copy()
    with pytest.raises(ValueError):
        pipe_proc.poly(header, np.ones((2, 8)), degree=0, nodes=[1])
    assert header == original


@pytest.mark.parametrize("data", [
    np.ones(4, dtype=complex), np.ones((1, 1, 4)), np.empty(0), np.array([1.0, np.inf]),
])
def test_invalid_data(data):
    with pytest.raises(ValueError):
        pipe_proc.poly(_header((4,)), data, degree=0, nodes=[1])


def test_masked_input_is_rejected_without_changing_header():
    header = _header((4,))
    original = header.copy()
    data = np.ma.array([0., 0., 1000., 0.], mask=[False, False, True, False])

    with pytest.raises(TypeError, match="masked arrays"):
        pipe_proc.poly(header, data, degree=0, regions=[(1, 4)])

    assert header == original


def test_insufficient_manual_support():
    with pytest.raises(ValueError, match="support|point"):
        pipe_proc.poly(_header((8,)), np.ones(8), degree=3, nodes=[1, 8])


def test_late_automatic_failure_is_atomic():
    rng = np.random.default_rng(209)
    data = np.stack([rng.normal(scale=.02, size=513), np.ones(513)])[:, ::-1]
    header = _header(data.shape)
    original = header.copy()
    original_data = data.copy()
    with pytest.raises(ValueError, match="axis 1, trace 1") as error:
        pipe_proc.poly(header, data, degree=1, auto=True, window=15)
    assert isinstance(error.value.__cause__, ValueError)
    assert header == original
    np.testing.assert_array_equal(data, original_data)


def test_conversion_to_pipe_float32_is_atomic():
    data = np.array([[0, 0, 1.0], [0, 0, 1e39]])
    header = _header(data.shape)
    original = header.copy()
    original_data = data.copy()
    with np.errstate(over="raise"), pytest.raises(ValueError, match="finite in Pipe float32"):
        pipe_proc.poly(header, data, degree=0, nodes=[1, 2])
    assert header == original
    np.testing.assert_array_equal(data, original_data)


@pytest.mark.external_software
@pytest.mark.parametrize("degree", [0, 1, 2])
@pytest.mark.parametrize("ndim", [1, 2])
def test_exact_nodes_against_native_poly(tmp_path, degree, ndim):
    grid = np.linspace(-1, 1, 513)
    amplitude = np.array([.50, -.25])[:ndim, None]
    data = amplitude * sum(grid**power for power in range(degree + 1))
    nodes = np.array([1, 2, 70, 161, 303, 400, 512, 513])
    data[:, nodes - 1] += .005 * np.array([1, -3, 2, -1, 4, 0, -1, 2])
    data[:, 100:140] += np.array([.25, -.375])[:ndim, None]
    data[:, 220:260] += np.array([-.125, .1875])[:ndim, None]
    if ndim == 1:
        data = data[0]

    source = str(tmp_path / "source.ft")
    target = str(tmp_path / "native.ft")
    pipe.write(source, _header(data.shape), data.astype(np.float32))
    header, data = pipe.read(source)
    subprocess.run(
        ["nmrPipe", "-in", source, "-fn", "POLY", "-ord", str(degree),
         "-nl", *map(str, nodes), "-nw", "0", "-out", target, "-ov"],
        check=True, capture_output=True, timeout=30,
    )
    native_header, reference = pipe.read(target)
    _, actual = pipe_proc.poly(header, data, degree=degree, nodes=nodes)
    tolerance = 5e-6 * max(1.0, np.max(np.abs(data)))
    np.testing.assert_allclose(actual, reference, rtol=0, atol=tolerance)
    for peak in (slice(100, 140), slice(220, 260)):
        area_delta = trapezoid(actual[..., peak].astype(float) - reference[..., peak], axis=-1)
        np.testing.assert_allclose(area_delta, 0, rtol=0, atol=39 * tolerance)
    for axis in range(ndim):
        original = pipe.make_uc(header, data, dim=axis)
        native = pipe.make_uc(native_header, reference, dim=axis)
        np.testing.assert_array_equal(original.hz_scale(), native.hz_scale())
        np.testing.assert_array_equal(original.ppm_scale(), native.ppm_scale())
