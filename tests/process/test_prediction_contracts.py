import numpy as np
import pytest
import nmrglue as ng

METHODS = ["svd", "qr", "cholesky", "tls"]


def _signal(points):
    return (1 + 0.2j) * (0.94 * np.exp(0.4j)) ** points + (0.35 - 0.1j) * (
        0.86 * np.exp(-0.9j)
    ) ** points


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize(
    "mode,append,roots",
    [
        (mode, append, "auto")
        for mode in ["f", "b", "fb", "bf"]
        for append in ["before", "after"]
    ]
    + [(mode, append, None) for mode in ["f", "b"] for append in ["before", "after"]],
)
@pytest.mark.parametrize("ndim", [1, 2])
def test_prediction_recovers_known_sum_of_exponentials(
    method, mode, append, roots, ndim
):
    data = _signal(np.arange(24))
    expected = _signal(np.arange(-4, 24) if append == "before" else np.arange(28))
    if ndim == 2:
        data = np.stack([data, 2 * data, -0.5j * data])
        expected = np.stack([expected, 2 * expected, -0.5j * expected])
    original = data.copy()
    actual = ng.proc_lp.lp(
        data, pred=4, order=2, mode=mode, append=append, bad_roots=roots, method=method
    )
    np.testing.assert_allclose(actual, expected, rtol=2e-10, atol=2e-10)
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize(
    "method,alias",
    [("svd", "lp_svd"), ("qr", "lp_qr"), ("cholesky", "lp_cho"), ("tls", "lp_tls")],
)
def test_method_aliases_predict_geometric_signal(method, alias):
    data = _signal(np.arange(24))
    np.testing.assert_allclose(
        getattr(ng.proc_lp, alias)(data, pred=3, order=2),
        _signal(np.arange(27)),
        rtol=1e-11,
        atol=1e-12,
    )


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("mode", ["f", "b"])
@pytest.mark.parametrize("full", [False, True])
def test_signal_model_recovers_two_known_poles(method, mode, full):
    damping = np.array([0.04, 0.08])
    frequency = np.array([0.12, -0.21])
    amp = np.array([2.5, 0.7])
    phase = np.array([0.3, -0.5])
    poles = np.exp(-damping + 2j * np.pi * frequency)
    data = np.sum(
        (amp * np.exp(1j * phase))[:, None] * poles[:, None] ** np.arange(40), axis=0
    )
    result = ng.proc_lp.lp_model(data, order=2, mode=mode, method=method, full=full)
    ordering = np.argsort(result[1])
    np.testing.assert_allclose(
        np.asarray(result[0])[ordering], damping[::-1] / np.pi, rtol=1e-10, atol=1e-12
    )
    np.testing.assert_allclose(
        np.asarray(result[1])[ordering], frequency[::-1], rtol=1e-10, atol=1e-12
    )
    if full:
        np.testing.assert_allclose(
            np.asarray(result[2])[ordering], amp[::-1], rtol=1e-10, atol=1e-12
        )
        np.testing.assert_allclose(
            np.asarray(result[3])[ordering], phase[::-1], rtol=1e-10, atol=1e-12
        )


@pytest.mark.parametrize("bad", ["incr", "decr"])
@pytest.mark.parametrize("fix", ["on", "reflect"])
def test_root_stabilization_has_known_polar_geometry(bad, fix):
    poles = np.array([2j, 0.5j, -1j], complex)
    expected = poles.copy()
    if bad == "incr":
        expected[0] = 1j if fix == "on" else 0.5j
    else:
        expected[1] = 1j if fix == "on" else 2j
    np.testing.assert_allclose(ng.proc_lp.fix_roots(poles, bad, fix), expected)


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("mirror", ["0", "180"])
@pytest.mark.parametrize("fix", [False, True])
def test_two_dimensional_prediction_extends_separable_geometric_decay(
    method, mirror, fix
):
    data = np.tile(0.8 ** np.arange(8), (6, 1))
    expected = np.tile(0.8 ** np.arange(11), (6, 1))
    actual = ng.proc_lp.lp2d(
        data, pred=3, P=1, M=1, mirror=mirror, fix_points=fix, method=method
    )
    np.testing.assert_allclose(actual, expected, rtol=1e-11, atol=1e-12)


@pytest.mark.parametrize("mode", ["0", "180"])
def test_prediction_mirror_has_known_reflected_samples(mode):
    data = np.array([1 + 2j, 3 + 4j, 5 + 6j])
    expected = (
        [5 + 6j, 3 + 4j, 1 + 2j, 3 + 4j, 5 + 6j]
        if mode == "0"
        else [5 + 6j, 3 + 4j, 1 + 2j, 1 + 2j, 3 + 4j, 5 + 6j]
    )
    np.testing.assert_array_equal(ng.proc_lp.make_mirror(data, mode), expected)


@pytest.mark.parametrize(
    "keyword,value",
    [
        ("mode", "invalid"),
        ("append", "invalid"),
        ("bad_roots", "invalid"),
        ("fix_mode", "invalid"),
        ("mirror", "invalid"),
        ("method", "invalid"),
    ],
)
def test_invalid_prediction_options_fail_without_mutation(keyword, value):
    data = _signal(np.arange(16))
    original = data.copy()
    with pytest.raises(ValueError):
        ng.proc_lp.lp(data, order=2, **{keyword: value})
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize("mode", ["f", "b"])
@pytest.mark.parametrize("solver", ["sm", "lstsq"])
def test_hsvd_recovers_two_known_poles(mode, solver):
    data = _signal(np.arange(40))
    expected = np.array([0.94 * np.exp(0.4j), 0.86 * np.exp(-0.9j)])
    if mode == "b":
        expected = 1 / expected
    actual = ng.proc_lp.find_lproots_hsvd(data, M=8, K=2, mode=mode, zmethod=solver)
    np.testing.assert_allclose(
        actual[np.argsort(np.angle(actual))],
        expected[np.argsort(np.angle(expected))],
        rtol=1e-11,
        atol=1e-12,
    )


@pytest.mark.parametrize(
    "mode,append", [("f", "after"), ("b", "before"), ("fb", "after")]
)
@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("ndim", [1, 2])
def test_pipe_prediction_explicit_points_and_header(mode, append, method, ndim):
    data = _signal(np.arange(24))
    expected = _signal(np.arange(28)) if append == "after" else data.copy()
    if ndim == 2:
        data = np.stack([data, 2 * data])
        expected = np.stack([expected, 2 * expected])
    dic = ng.pipe.create_empty_dic()
    dic["FDF2SW"] = 1000.0
    dic["FDF2OBS"] = 400.0
    dic["FDF2CAR"] = 5.0
    header, actual = ng.pipe_proc.lp(
        dic,
        data,
        pred=4,
        ord=2,
        mode=mode,
        append=append,
        bad_roots="auto",
        method=method,
    )
    np.testing.assert_allclose(actual, expected, rtol=1e-10, atol=1e-11)
    assert header["FDSIZE"] == expected.shape[-1]
    assert header["FDF2TDSIZE"] == expected.shape[-1]
    assert header["FDF2APOD"] == expected.shape[-1]


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("default", [False, True])
@pytest.mark.parametrize("mirror", ["0", "180"])
def test_pipe_two_dimensional_prediction(method, default, mirror):
    data = np.tile(0.8 ** np.arange(8), (6, 1))
    xsize, ysize = (16, 12) if default else (11, 9)
    expected = np.tile(0.8 ** np.arange(xsize), (ysize, 1))
    kwargs = {} if default else {"xSize": xsize, "ySize": ysize}
    universal = ng.fileiobase.create_blank_udic(2)
    for axis, size in enumerate(data.shape):
        universal[axis].update(size=size, complex=False)
    header, actual = ng.pipe_proc.lp2d(
        ng.pipe.create_dic(universal),
        data,
        xOrd=1,
        yOrd=1,
        xMirror=mirror,
        yMirror=mirror,
        method=method,
        **kwargs,
    )
    np.testing.assert_allclose(actual, expected, rtol=1e-10, atol=1e-12)
    assert header["FDSIZE"] == xsize
    assert header["FDF2TDSIZE"] == xsize
    assert header["FDF1TDSIZE"] == ysize


@pytest.mark.parametrize(
    "function,args,kwargs",
    [
        ("find_roots", ([1 + 0j],), {"mode": "invalid"}),
        ("fix_roots", ([2j],), {"fix_roots": "invalid"}),
        ("fix_roots", ([2j],), {"fix_mode": "invalid"}),
        ("find_lproots_hsvd", (np.ones(12), 3, 2, "invalid"), {}),
        ("find_lproots_hsvd", (np.ones(12), 3, 2, "f"), {"zmethod": "invalid"}),
        ("find_lproots_hsvd", (np.ones(12), 3, 6, "f"), {}),
        ("lp2d", (np.ones(12), 2, 1, 1), {}),
        ("lp2d", (np.ones((4, 8)), 2, 1, 1), {"mirror": "invalid"}),
        ("lp2d", (np.ones((4, 8)), 2, 1, 1), {"method": "invalid"}),
        ("lp", (np.ones((2, 3, 4)),), {}),
        ("lp_1d", (np.ones((2, 8)),), {}),
    ],
)
def test_invalid_prediction_geometry_and_solver_parameters(function, args, kwargs):
    with pytest.raises(ValueError):
        getattr(ng.proc_lp, function)(*args, **kwargs)
