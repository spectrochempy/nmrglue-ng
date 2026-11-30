"""An explicit None uses the documented lazy default axis reversal."""

import hashlib
from pathlib import Path

import numpy as np
import pytest

from nmrglue.fileio import fileiobase, pipe


class ArrayBacked(fileiobase.data_nd):
    def __init__(self, values, order=None, calls=None):
        self.values = values
        self.fshape = values.shape
        self.order = tuple(range(values.ndim)) if order is None else tuple(order)
        self.dtype = values.dtype
        self.calls = [] if calls is None else calls
        self.__setdimandshape__()

    def __fgetitem__(self, slices):
        self.calls.append(slices)
        return self.values[slices]

    def __fcopy__(self, order):
        return type(self)(self.values, order, self.calls)


def _transpose(data, convention):
    if convention == "none":
        return data.transpose(None)
    if convention == "default":
        return data.transpose()
    return data.transpose(np.arange(data.ndim - 1, -1, -1))


LAYOUTS = [(shape, order) for shape in [(5,), (2, 3), (2, 3, 4), (1, 3, 1), (0, 3)]
           for order in ([tuple(range(len(shape)))] if len(shape) == 1 else
                         [tuple(range(len(shape))), tuple(range(1, len(shape))) + (0,)])]


@pytest.mark.parametrize("shape,order", LAYOUTS)
@pytest.mark.parametrize("dtype", ["i4", "complex64"])
@pytest.mark.parametrize("convention", ["none", "default", "array"])
def test_default_axis_reversal_is_lazy_and_preserves_order(shape, order, dtype, convention):
    values = np.arange(np.prod(shape), dtype="i4").reshape(shape).astype(dtype)
    if np.iscomplexobj(values):
        values += 1j * (values + 1)
    original = values.copy()
    values.setflags(write=False)
    lazy = ArrayBacked(values, order)
    expected = values.transpose(order)
    original_shape, original_order = lazy.shape, lazy.order

    reversed_view = _transpose(lazy, convention)
    restored = _transpose(reversed_view, convention)

    assert lazy.calls == []
    assert type(reversed_view) is type(lazy)
    assert reversed_view is not lazy
    assert reversed_view.shape == expected.transpose(None).shape
    assert reversed_view.dtype == values.dtype
    assert tuple(reversed_view.order) == order[::-1]
    assert restored.shape == expected.shape
    assert tuple(restored.order) == order
    assert lazy.shape == original_shape
    assert lazy.order == original_order
    np.testing.assert_array_equal(reversed_view[...], np.squeeze(expected.transpose(None)))
    np.testing.assert_array_equal(restored[...], np.squeeze(expected))
    np.testing.assert_array_equal(values, original)
    assert not values.flags.writeable
    assert len(lazy.calls) == 2


@pytest.mark.parametrize("already_transposed", [False, True])
def test_nmrpipe_lowmem_accepts_none_without_changing_source(already_transposed):
    path = Path(__file__).parents[1] / "fixtures" / "fileio" / "data" / "nmrpipe_2d_freq.ft2"
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    _, lazy = pipe.read_lowmem(str(path))
    _, expected = pipe.read(str(path))
    if already_transposed:
        lazy = lazy.swapaxes(0, 1)
        expected = expected.swapaxes(0, 1)
    parent_shape, parent_order = lazy.shape, tuple(lazy.order)

    actual = lazy.transpose(None)

    assert type(actual) is type(lazy)
    assert actual.shape == expected.transpose(None).shape
    assert actual.dtype == expected.dtype
    np.testing.assert_array_equal(actual[:], expected.transpose(None))
    assert lazy.shape == parent_shape
    assert tuple(lazy.order) == parent_order
    assert hashlib.sha256(path.read_bytes()).hexdigest() == checksum
