import numpy as np
import pytest
import nmrglue as ng


def _data(dtype, size=5):
    data = np.arange(1, 3 * size + 1, dtype=float).reshape(3, size).astype(dtype)
    if np.iscomplexobj(data):
        data.imag = -2 * data.real
    return data[::-1, ::-1]


@pytest.mark.parametrize("dtype", ["float32", "float64", "complex64", "complex128"])
@pytest.mark.parametrize("mid", [False, True])
@pytest.mark.parametrize("size", [5, 6])
@pytest.mark.parametrize(
    "operation,argument,target",
    [
        ("zf_pad", 3, None),
        ("zf_double", 2, None),
        ("zf_size", 12, 12),
        ("zf_auto", None, 8),
    ],
)
def test_zero_fill_preserves_order_and_inserts_only_zero(
    dtype, mid, size, operation, argument, target
):
    data = _data(dtype, size)
    original = data.copy()
    if operation == "zf_pad":
        target = size + argument
    if operation == "zf_double":
        target = size * 4
    expected = np.zeros((3, target), dtype=dtype)
    cut = size // 2 if mid else size
    expected[..., :cut] = original[..., :cut]
    expected[..., target - size + cut :] = original[..., cut:]
    args = () if argument is None else (argument,)
    actual = getattr(ng.proc_base, operation)(data, *args, mid=mid)
    np.testing.assert_array_equal(actual, expected)
    assert actual.dtype == data.dtype
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize("dtype", ["float32", "complex128"])
@pytest.mark.parametrize("zeros", [0, 1, 2])
def test_interpoint_zero_fill(dtype, zeros):
    data = _data(dtype)
    actual = ng.proc_base.zf_inter(data, zeros)
    np.testing.assert_array_equal(actual[..., :: zeros + 1], data)
    for offset in range(1, zeros + 1):
        np.testing.assert_array_equal(
            actual[..., offset :: zeros + 1], np.zeros_like(data)
        )
    assert actual.shape == (3, 5 * (zeros + 1))


@pytest.mark.parametrize("dtype", ["float32", "float64", "complex64", "complex128"])
@pytest.mark.parametrize(
    "operation",
    [
        "add",
        "mult",
        "set",
        "set_complex",
        "set_real",
        "set_imag",
        "neg_real",
        "neg_all",
        "neg_even",
        "neg_odd",
        "neg_left",
        "neg_right",
        "neg_middle",
        "neg_edges",
        "rev",
    ],
)
def test_scalar_and_index_operations_have_literal_effects(dtype, operation):
    data = _data(dtype, size=8)
    original = data.copy()
    expected = original.copy()
    args = ()
    kwargs = {}
    if operation == "add":
        kwargs = {"r": 2, "i": 3, "c": 4}
        expected.real[:] = original.real + 6
        if np.iscomplexobj(data):
            expected.imag[:] = original.imag + 7
    elif operation == "mult":
        kwargs = {"r": 2, "i": 3, "c": 4}
        expected.real[:] = original.real * 8
        if np.iscomplexobj(data):
            expected.imag[:] = original.imag * 12
    elif operation in ["set", "set_complex", "set_real", "set_imag"]:
        args = (7,)
        if operation in ["set", "set_complex", "set_real"]:
            expected.real[:] = 7
        if np.iscomplexobj(data) and operation in ["set", "set_complex", "set_imag"]:
            expected.imag[:] = 0 if operation == "set" else 7
    elif operation == "neg_real":
        expected.real[:] = -original.real
    elif operation == "rev":
        expected = expected[..., ::-1]
    else:
        positions = {
            "neg_all": range(8),
            "neg_even": [0, 2, 4, 6],
            "neg_odd": [1, 3, 5, 7],
            "neg_left": [0, 1, 2, 3],
            "neg_right": [4, 5, 6, 7],
            "neg_middle": [2, 3, 4, 5],
            "neg_edges": [0, 1, 6, 7],
        }[operation]
        expected[..., list(positions)] *= -1
    actual = getattr(ng.proc_base, operation)(data, *args, **kwargs)
    np.testing.assert_array_equal(actual, expected)
    assert actual.dtype == original.dtype


@pytest.mark.parametrize("dtype", ["complex64", "complex128"])
@pytest.mark.parametrize("packing", ["interleaved", "appended"])
def test_real_imag_packing_is_explicit_and_reversible(dtype, packing):
    data = _data(dtype)
    if packing == "interleaved":
        expected = np.array(
            [[v for z in row for v in (z.real, z.imag)] for row in data],
            dtype=data.real.dtype,
        )
        encoders = ["ri2c", "interleave_complex", "unpack_complex"]
        decoders = [
            "c2ri",
            "separate_interleaved",
            "seperate_interleaved",
            "pack_complex",
            "decode_States",
        ]
    else:
        expected = np.array(
            [list(row.real) + list(row.imag) for row in data], dtype=data.real.dtype
        )
        encoders = ["ri2rr", "append_imag"]
        decoders = ["rr2ri", "unappend_imag"]
    for encode in encoders:
        actual = getattr(ng.proc_base, encode)(data)
        np.testing.assert_array_equal(actual, expected)
        assert actual.dtype == data.real.dtype
        for decode in decoders:
            np.testing.assert_array_equal(getattr(ng.proc_base, decode)(actual), data)


@pytest.mark.parametrize("dtype", ["float64", "complex128"])
@pytest.mark.parametrize("axis", [0, 1, -1])
def test_coadd_is_a_weighted_sum_of_complete_blocks(dtype, axis):
    data = _data(dtype, size=7)
    canonical = axis % 2
    shape = list(data.shape)
    shape[canonical] //= 2
    expected = np.empty(shape, dtype=dtype)
    for i, j in np.ndindex(expected.shape):
        expected[i, j] = (
            data[2 * i, j] - 3 * data[2 * i + 1, j]
            if canonical == 0
            else data[i, 2 * j] - 3 * data[i, 2 * j + 1]
        )
    np.testing.assert_array_equal(
        ng.proc_base.coadd(data, [1, -3], axis=axis), expected
    )


@pytest.mark.parametrize("dtype", ["float64", "complex128"])
def test_differences_integrals_modulus_and_extracts(dtype):
    data = np.array([[1, 4, 9, 16, 25, 36, 49, 64]], dtype=dtype)
    if np.iscomplexobj(data):
        data.imag = 2 * data.real
    factor = 1 + 2j if np.iscomplexobj(data) else 1
    np.testing.assert_array_equal(
        ng.proc_base.dx(data), np.array([[3, 8, 12, 16, 20, 24, 28, 15]]) * factor
    )
    np.testing.assert_array_equal(
        ng.proc_base.integ(data), np.array([[1, 5, 14, 30, 55, 91, 140, 204]]) * factor
    )
    np.testing.assert_allclose(
        ng.proc_base.mc(data), data.real * np.sqrt(5 if np.iscomplexobj(data) else 1)
    )
    np.testing.assert_array_equal(
        ng.proc_base.mc_pow(data), data.real**2 * (5 if np.iscomplexobj(data) else 1)
    )
    np.testing.assert_array_equal(
        ng.proc_base.ext_left(data), np.array([[1, 4, 9, 16]]) * factor
    )
    np.testing.assert_array_equal(
        ng.proc_base.ext_right(data), np.array([[25, 36, 49, 64]]) * factor
    )
    np.testing.assert_array_equal(
        ng.proc_base.ext_mid(data), np.array([[9, 16, 25, 36]]) * factor
    )
    np.testing.assert_array_equal(
        ng.proc_base.ext(data, 1, 5, 0, 1), np.array([[4, 9, 16, 25]]) * factor
    )
    np.testing.assert_array_equal(
        ng.proc_base.add_ri(data), data.real * (3 if np.iscomplexobj(data) else 1)
    )


@pytest.mark.parametrize("rotate", [False, True])
@pytest.mark.parametrize("dtype", ["complex64", "complex128"])
def test_rance_kay_pair_transform_has_known_channels_and_inverse(rotate, dtype):
    from nmrglue.process.nmrtxt.rance_kay import bruk_ranceY

    data = np.array([[1 + 2j, 3 + 4j], [5 + 6j, 7 + 8j]], dtype=dtype)
    original = data.copy()
    expected = np.array([[-4 - 4j, -4 - 4j], [6 + 8j, 10 + 12j]], dtype=dtype)
    if rotate:
        expected[1] = np.array([-8 + 6j, -12 + 10j])
    dic = {"sentinel": 17}
    header, actual = bruk_ranceY(dic, data, rotate_phase=rotate)
    assert header is dic
    assert actual.dtype == data.dtype
    np.testing.assert_array_equal(actual, expected)
    summed = actual[1] * (-1j if rotate else 1)
    np.testing.assert_array_equal((summed + actual[0]) / 2, original[0])
    np.testing.assert_array_equal((summed - actual[0]) / 2, original[1])
    np.testing.assert_array_equal(data, original)
