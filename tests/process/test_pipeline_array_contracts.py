import numpy as np
import pytest
import nmrglue as ng


def _header(size=8, rows=4):
    udic = ng.fileiobase.create_blank_udic(2)
    udic[0].update(size=rows, complex=False, sw=800.0, obs=100.0, car=300.0)
    udic[1].update(size=size, complex=True, sw=1600.0, obs=400.0, car=2000.0)
    return ng.pipe.create_dic(udic)


def _data(size=8):
    values = np.arange(1, 4 * size + 1, dtype=np.float64).reshape(4, size)
    return values + 1j * (3 - values / 2)


def _extrema(header, expected):
    assert header["FDMIN"] == pytest.approx(expected.real.min(), rel=2e-6, abs=2e-6)
    assert header["FDMAX"] == pytest.approx(expected.real.max(), rel=2e-6, abs=2e-6)
    assert header["FDSCALEFLAG"] == 1


@pytest.mark.parametrize("inverse", [False, True])
@pytest.mark.parametrize("alternate", [False, True])
@pytest.mark.parametrize("negate", [False, True])
@pytest.mark.parametrize("real", [False, True])
@pytest.mark.parametrize("automatic", [False, True])
def test_pipeline_fourier_transform_matches_positive_dft_matrix(
    inverse, alternate, negate, real, automatic
):
    data = _data()
    dic = _header()
    dic["FDF2FTFLAG"] = float(inverse)
    if automatic:
        dic["FDF2AQSIGN"] = 16 if negate else (1 if alternate else 0)
        alternate = alternate or negate
        if inverse:
            alternate = negate = False
        real = False
    samples = data.real.astype(complex) if real else data.copy()
    if alternate and not inverse:
        samples[..., 1::2] *= -1
    if negate:
        samples = samples.conj()
    n = np.arange(8)
    matrix = np.exp(((-1 if inverse else 1) * 2j * np.pi / 8) * np.outer(n, n))
    if inverse:
        expected = np.fft.ifftshift(samples, axes=-1) @ matrix / 8
        if alternate:
            expected[..., 1::2] *= -1
    else:
        expected = np.fft.fftshift(samples @ matrix, axes=-1)
    if real:
        expected = expected[..., 4:]
    header, actual = ng.pipe_proc.ft(
        dic, data, inv=inverse, alt=alternate, neg=negate, real=real, auto=automatic
    )
    assert actual.dtype == np.dtype("complex64")
    np.testing.assert_allclose(actual, expected, rtol=3e-6, atol=3e-5)
    assert header["FDF2FTFLAG"] == float(not inverse)
    assert header["FDF2AQSIGN"] == 0
    if real:
        assert header["FDSIZE"] == 4
        assert header["FDF2QUADFLAG"] == 0
    _extrema(header, expected)


@pytest.mark.parametrize("null,bruk", [(True, False), (False, True)])
def test_fourier_special_modes(null, bruk, capsys):
    data = _data()
    dic = _header()
    original = data.copy()
    header, actual = ng.pipe_proc.ft(dic, data, null=null, bruk=bruk, debug=True)
    assert "real:" in capsys.readouterr().out
    if null:
        np.testing.assert_array_equal(actual, original)
        assert header["FDF2FTFLAG"] == 1
    else:
        signs = np.array([1, -1, 1, -1, 1, -1, 1, -1])
        matrix = np.exp(2j * np.pi * np.outer(np.arange(8), np.arange(8)) / 8)
        expected = np.fft.fftshift((original.real * signs) @ matrix, axes=-1)[..., 4:]
        np.testing.assert_allclose(actual, expected, rtol=3e-6, atol=3e-5)


@pytest.mark.parametrize(
    "kwargs,target",
    [
        ({}, 16),
        ({"pad": 3}, 11),
        ({"size": 12}, 12),
        ({"size": 3}, 8),
        ({"pad": 3, "auto": True}, 16),
    ],
)
@pytest.mark.parametrize("mid", [False, True])
def test_pipeline_zero_fill_and_calibration(kwargs, target, mid):
    data = _data()
    original = data.copy()
    dic = _header()
    expected = np.zeros((4, target), complex)
    cut = 4 if mid else 8
    expected[..., :cut] = original[..., :cut]
    expected[..., target - 8 + cut :] = original[..., cut:]
    header, actual = ng.pipe_proc.zf(dic, data, mid=mid, **kwargs)
    np.testing.assert_array_equal(actual, expected)
    assert header["FDSIZE"] == target
    assert header["FDF2ZF"] == -target
    assert header["FDF2CENTER"] == target / 2 + 1
    assert header["FDF2SW"] == 1600
    assert header["FDF2ORIG"] == pytest.approx(2000 - 1600 * (target / 2 - 1) / target)
    _extrema(header, expected)


def test_interpoint_zero_fill_changes_sampling_width():
    data = _data()
    dic = _header()
    header, actual = ng.pipe_proc.zf(dic, data, zf=2, inter=True)
    assert actual.shape == (4, 24)
    np.testing.assert_array_equal(actual[..., ::3], data)
    np.testing.assert_array_equal(actual[..., 1::3], np.zeros_like(data))
    np.testing.assert_array_equal(actual[..., 2::3], np.zeros_like(data))
    assert header["FDF2SW"] == 4800
    restored_header, restored = ng.pipe_proc.zf(
        _header(), np.pad(data, ((0, 0), (0, 8))), inv=True
    )
    np.testing.assert_array_equal(restored, data)
    assert restored_header["FDSIZE"] == 8


@pytest.mark.parametrize("operation", ["add", "mult", "set"])
@pytest.mark.parametrize("partial", [False, True])
@pytest.mark.parametrize("variant", ["channels", "common", "inverse_or_real_sum"])
def test_pipeline_scalar_arithmetic(operation, partial, variant):
    data = _data()
    expected = data.copy()
    dic = _header()
    region = slice(1, 5) if partial else slice(None)
    args = {"x1": 2, "xn": 5} if partial else {}
    if operation == "add":
        if variant == "inverse_or_real_sum":
            args["ri"] = True
            expected[..., region].real = (
                expected[..., region].real + expected[..., region].imag
            )
        else:
            r, i, c = (2, 3, 4) if variant == "channels" else (0, 0, 4)
            args.update(r=r, i=i, c=c)
            expected[..., region] += r + c + 1j * (i + c)
    elif operation == "mult":
        if variant == "common":
            dic["FDF2C1"] = 3
            args["hdr"] = True
            r = i = 3
        else:
            args.update(r=2, i=3, c=4)
            r, i = 8, 12
        if variant == "inverse_or_real_sum":
            args["inv"] = True
            r, i = 1 / r, 1 / i
        expected[..., region].real *= r
        expected[..., region].imag *= i
    else:
        if variant == "channels":
            args.update(r=2, i=3)
            r, i = 2, 3
        elif variant == "common":
            args["c"] = 4
            r = i = 4
        else:
            r = i = 0
        expected[..., region] = r + 1j * i
    header, actual = getattr(ng.pipe_proc, operation)(dic, data, **args)
    np.testing.assert_allclose(actual, expected, rtol=1e-12, atol=1e-12)
    _extrema(header, expected)


@pytest.mark.parametrize(
    "flag", ["ri", "r", "i", "left", "right", "alt", "abs", "sign"]
)
@pytest.mark.parametrize("real", [False, True])
def test_pipeline_sign_options(flag, real):
    data = _data()
    data[..., ::2] *= -1
    if real:
        data = data.real.copy()
    expected = data.copy()
    if flag == "ri":
        expected *= -1
    elif flag == "r":
        expected.real[:] *= -1
    elif flag == "i":
        if not real:
            expected.imag[:] *= -1
    elif flag == "left":
        expected[..., :4] *= -1
    elif flag == "right":
        expected[..., 4:] *= -1
    elif flag == "alt":
        expected[..., 1::2] *= -1
    else:
        function = np.abs if flag == "abs" else np.sign
        expected.real[:] = function(data.real)
        if not real:
            expected.imag[:] = function(data.imag)
    header, actual = ng.pipe_proc.sign(_header(), data, **{flag: True})
    np.testing.assert_array_equal(actual, expected)
    _extrema(header, expected)


@pytest.mark.parametrize(
    "mode", ["ri2c", "ri2rr", "c2ri", "rr2ri", "exlr", "rolr", "swap", "inv", "bswap"]
)
def test_pipeline_shuffle_modes_have_explicit_values(mode):
    values = np.array(
        [[1 + 2j, 3 + 4j, 5 + 6j, 7 + 8j], [9 + 10j, 11 + 12j, 13 + 14j, 15 + 16j]]
    )
    if mode in ["c2ri", "rr2ri"]:
        values = values.real.copy()
    expected = {
        "ri2c": [[1, 2, 3, 4, 5, 6, 7, 8], [9, 10, 11, 12, 13, 14, 15, 16]],
        "ri2rr": [[1, 3, 5, 7, 2, 4, 6, 8], [9, 11, 13, 15, 10, 12, 14, 16]],
        "c2ri": [[1 + 3j, 5 + 7j], [9 + 11j, 13 + 15j]],
        "rr2ri": [[1 + 5j, 3 + 7j], [9 + 13j, 11 + 15j]],
        "exlr": [
            [5 + 6j, 7 + 8j, 1 + 2j, 3 + 4j],
            [13 + 14j, 15 + 16j, 9 + 10j, 11 + 12j],
        ],
        "rolr": [
            [3 + 4j, 1 + 2j, 7 + 8j, 5 + 6j],
            [11 + 12j, 9 + 10j, 15 + 16j, 13 + 14j],
        ],
        "swap": [
            [2 + 1j, 4 + 3j, 6 + 5j, 8 + 7j],
            [10 + 9j, 12 + 11j, 14 + 13j, 16 + 15j],
        ],
        "inv": values,
    }
    dic, actual = ng.pipe_proc.shuf(_header(size=4, rows=2), values.copy(), mode)
    if mode == "bswap":
        np.testing.assert_array_equal(actual.byteswap(), values)
    else:
        np.testing.assert_array_equal(actual, expected[mode])
    if mode in ["ri2c", "c2ri", "ri2rr", "rr2ri"]:
        assert dic["FDSIZE"] == actual.shape[-1]
    if mode in ["ri2c", "ri2rr"]:
        assert dic["FDF2QUADFLAG"] == 1
    if mode in ["c2ri", "rr2ri"]:
        assert dic["FDF2QUADFLAG"] == 0


@pytest.mark.parametrize("axis", ["x", "y"])
@pytest.mark.parametrize("time", [False, True])
def test_pipeline_coaddition_has_known_weighted_pairs(axis, time):
    data = _data()
    dic = _header()
    expected = (
        data[..., ::2] - 3 * data[..., 1::2]
        if axis == "x"
        else data[::2] - 3 * data[1::2]
    )
    header, actual = ng.pipe_proc.coadd(dic, data, cList=[1, -3], axis=axis, time=time)
    np.testing.assert_array_equal(actual, expected)
    assert (
        header["FDSIZE" if axis == "x" else "FDSPECNUM"]
        == expected.shape[-1 if axis == "x" else 0]
    )
    if time:
        assert header["FDF2TDSIZE" if axis == "x" else "FDF1TDSIZE"] == (
            4 if axis == "x" else 2
        )


@pytest.mark.parametrize("mode", ["bad", "r2i", "i2r"])
def test_invalid_shuffle_options_fail_before_mutation(mode):
    data = _data()
    original = data.copy()
    with pytest.raises(ValueError if mode == "bad" else NotImplementedError):
        ng.pipe_proc.shuf(_header(), data, mode)
    np.testing.assert_array_equal(data, original)


MIRRORS = [
    ("left", [1 + 2j, 3 + 4j, 5 + 6j, 7 + 8j, 7 + 8j, 5 + 6j, 3 + 4j, 1 + 2j], 7),
    ("right", [7 + 8j, 5 + 6j, 3 + 4j, 1 + 2j, 1 + 2j, 3 + 4j, 5 + 6j, 7 + 8j], 3),
    ("center", [5 + 6j, 7 + 8j, 1 + 2j, 3 + 4j, 5 + 6j, 7 + 8j, 1 + 2j, 3 + 4j], 5),
    (
        "ps90-180",
        [-5 - 6j, -7 - 8j, 1 + 2j, 3 + 4j, 5 + 6j, 7 + 8j, -1 - 2j, -3 - 4j],
        5,
    ),
    ("ps0-0", [7 - 8j, 5 - 6j, 3 - 4j, 1 + 2j, 3 + 4j, 5 + 6j, 7 + 8j], 7),
]


@pytest.mark.parametrize("mode,expected,center", MIRRORS)
@pytest.mark.parametrize(
    "frequency,invl,invr",
    [(False, False, False)]
    + [(True, left, right) for left in [False, True] for right in [False, True]],
)
def test_mirror_literal_reference_and_frequency_calibration(
    mode, expected, center, frequency, invl, invr
):
    """Synthetic literals checked with NMRPipe 13.0 Rev 2026.072.12.03 MIR -sw."""
    data = np.array([1 + 2j, 3 + 4j, 5 + 6j, 7 + 8j], dtype="complex64")
    udic = ng.fileiobase.create_blank_udic(1)
    udic[0].update(size=4, complex=True, sw=800.0, obs=400.0, car=2000.0)
    dic = ng.pipe.create_dic(udic)
    dic["FDF2FTFLAG"] = float(frequency)
    expected = np.array(expected)
    if invl:
        expected[: len(expected) // 2] *= -1
    if invr:
        expected[len(expected) // 2 :] *= -1
    header, actual = ng.pipe_proc.mir(dic, data, mode, invl=invl, invr=invr)
    np.testing.assert_array_equal(actual, expected)
    assert header["FDSIZE"] == len(expected)
    if frequency:
        width = 800 * len(expected) / 4
        assert header["FDF2CENTER"] == center
        assert header["FDF2SW"] == width
        assert header["FDF2ORIG"] == pytest.approx(
            2000 - width * (len(expected) - center) / len(expected)
        )
    _extrema(header, expected)


@pytest.mark.parametrize(
    "kwargs,bounds",
    [
        ({}, (0, 8, 0, 4)),
        ({"left": True}, (0, 4, 0, 4)),
        ({"right": True}, (4, 8, 0, 4)),
        ({"mid": True}, (2, 6, 0, 4)),
        ({"x1": 2, "xn": 5, "y1": 2, "yn": 3}, (1, 5, 1, 3)),
        ({"x1": 3, "xn": 5, "pow2": True}, (2, 6, 0, 4)),
        ({"x1": -1, "xn": 3}, (0, 5, 0, 4)),
        ({"x1": 6, "xn": 10}, (3, 8, 0, 4)),
    ],
)
@pytest.mark.parametrize("frequency", [False, True])
@pytest.mark.parametrize("update", [False, True])
def test_extract_slices_and_preserves_frequency_sample_coordinates(
    kwargs, bounds, frequency, update
):
    data = _data()
    dic = _header()
    dic["FDF2FTFLAG"] = float(frequency)
    start, stop, y0, y1 = bounds
    expected = data[y0:y1, start:stop].copy()
    header, actual = ng.pipe_proc.ext(dic, data, sw=update, **kwargs)
    np.testing.assert_array_equal(actual, expected)
    assert header["FDSIZE"] == stop - start
    assert header["FDSPECNUM"] == y1 - y0
    if update and frequency:
        assert header["FDF2SW"] == pytest.approx(1600 * (stop - start) / 8)
        assert header["FDF2CENTER"] == 5 - start
        assert header["FDF2ORIG"] == pytest.approx(2000 - 1600 * (stop - 5) / 8)
    _extrema(header, expected)


@pytest.mark.parametrize("mode", ["mod", "pow"])
def test_pipeline_magnitude_removes_imaginary_channel(mode):
    data = np.array([3 + 4j, 5 + 12j, -8 + 15j], dtype="complex64")
    expected = np.array([5, 13, 17])
    if mode == "pow":
        expected = expected**2
    header, actual = ng.pipe_proc.mc(_header(size=3), data, mode=mode)
    np.testing.assert_array_equal(actual, expected)
    assert header["FDF2QUADFLAG"] == 1
    assert header["FDQUADFLAG"] == 1


@pytest.mark.parametrize("inverse", [False, True])
def test_hadamard_has_known_basis_and_inverse(inverse):
    data = np.array([1.0, 2.0, 4.0, 8.0])
    expected = np.array([15.0, -9.0, 3.0, -5.0])
    if inverse:
        expected = expected / 4
    header, actual = ng.pipe_proc.ha(_header(size=4), data, inv=inverse)
    np.testing.assert_array_equal(actual, expected)
    assert header["FDSIZE"] == 4


@pytest.mark.parametrize("time", [False, True])
def test_complex_mixing_is_a_known_channel_matrix(time):
    data = _data()
    expected = np.stack(
        [
            data[0] + 3 * data[1],
            2 * data[0] + 4 * data[1],
            data[2] + 3 * data[3],
            2 * data[2] + 4 * data[3],
        ]
    )
    header, actual = ng.pipe_proc.qmix(
        _header(), data, ic=2, oc=2, cList=[1, 2, 3, 4], time=time
    )
    np.testing.assert_array_equal(actual, expected)
    assert header["FDSPECNUM"] == 4


@pytest.mark.parametrize(
    "operation,kwargs",
    [
        ("coadd", {"axis": "invalid"}),
        ("mir", {"mode": "invalid"}),
        ("mc", {"mode": "invalid"}),
        ("qmix", {"ic": 3, "oc": 2, "cList": [1] * 6}),
        ("lp", {"mirror": "invalid"}),
        ("apod", {"qName": "invalid"}),
    ],
)
def test_invalid_pipeline_options_fail_without_changing_samples(operation, kwargs):
    data = _data()
    original = data.copy()
    with pytest.raises(ValueError):
        getattr(ng.pipe_proc, operation)(_header(), data, **kwargs)
    np.testing.assert_array_equal(data, original)


def test_complex_mixing_rejects_one_dimensional_data():
    data = np.arange(8.0)
    with pytest.raises(ValueError, match="2D"):
        ng.pipe_proc.qmix(_header(), data, ic=1, oc=1, cList=[1])
