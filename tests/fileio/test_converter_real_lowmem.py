"""Imaginary-only conversion factors leave real-valued channels unchanged."""

import numpy as np
import pytest

from nmrglue.fileio import convert, fileiobase, pipe


@pytest.mark.parametrize('shape', [(8,), (4, 8), (4, 6, 8)])
@pytest.mark.parametrize('complex_data', [False, True])
@pytest.mark.parametrize('direction', ['input', 'output', 'both'])
def test_imaginary_factors_match_eager_conversion_with_real_file_backend(tmp_path, shape, complex_data, direction):
    udic = fileiobase.create_blank_udic(len(shape))
    for axis, size in enumerate(shape):
        udic[axis].update(size=size, complex=complex_data, time=True, freq=False)
    real = np.arange(np.prod(shape), dtype='float32').reshape(shape)/4
    data = (real+1j*(real+3)).astype('complex64') if complex_data else real
    path = tmp_path/'source.fid'
    file_header = pipe.create_dic(udic)
    if len(shape) == 3:
        file_header['FDPIPEFLAG'] = 1.
    pipe.write(str(path), file_header, data)
    original = path.read_bytes()
    header, lazy_data = pipe.read_lowmem(str(path))
    conversion = convert.converter()
    if direction in ('input', 'both'):
        conversion.from_rnmrtk({}, lazy_data, udic=udic, agilent_compatible=True)
    else:
        conversion.from_pipe(header, lazy_data, udic=udic)
    if direction in ('output', 'both'):
        _, converted = conversion.to_rnmrtk(agilent_compatible=True)
    else:
        _, converted = conversion.to_universal()
    eager = convert.converter()
    if direction in ('input', 'both'):
        eager.from_rnmrtk({}, data, udic=udic, agilent_compatible=True)
    else:
        eager.from_pipe(header, data, udic=udic)
    _, eager_output = (eager.to_rnmrtk(agilent_compatible=True)
                       if direction in ('output', 'both') else eager.to_universal())
    np.testing.assert_array_equal(converted[...], eager_output)
    transform = direction != 'both'
    parity = np.indices(shape)[:-1].sum(axis=0) % 2
    signs = 1-2*parity if transform else np.ones(shape)
    imaginary_sign = -1 if transform else 1
    expected = signs*(data.real+1j*imaginary_sign*data.imag) if complex_data else signs*data
    expected = expected.astype(data.dtype)
    assert np.dtype(converted.dtype) == data.dtype
    for selection in [Ellipsis, (slice(None, None, -1),)*len(shape),
                      (slice(1, None, 2),)*len(shape), (0,)+(slice(None),)*(len(shape)-1)]:
        np.testing.assert_array_equal(converted[selection], expected[selection])
    order = tuple(reversed(range(len(shape))))
    np.testing.assert_array_equal(converted.transpose(order)[...], expected.transpose(order))
    np.testing.assert_array_equal(converted.swapaxes(0, -1)[...], expected.swapaxes(0, -1))
    np.testing.assert_array_equal(lazy_data[...], data)
    assert path.read_bytes() == original


@pytest.mark.parametrize('input_factor,output_factor', [(-2., 1.), (1., 3.), (-2., 3.)])
@pytest.mark.parametrize('complex_data', [False, True])
def test_nonunit_imaginary_factors_on_real_and_complex_data(tmp_path, input_factor, output_factor, complex_data):
    udic = fileiobase.create_blank_udic(2)
    for axis, size in enumerate((2, 8)):
        udic[axis].update(size=size, complex=complex_data)
    real = np.arange(16, dtype='float32').reshape(2, 8)
    data = (real+1j*(real+2)).astype('complex64') if complex_data else real
    path = tmp_path/'factors.fid'
    pipe.write(str(path), pipe.create_dic(udic), data)
    _, source = pipe.read_lowmem(str(path))
    result = convert.udata_nd(source, {'imagfactor': input_factor},
                              {'imagfactor': output_factor}, data.dtype, source.order)
    expected = data.real+1j*data.imag*input_factor*output_factor if complex_data else data
    np.testing.assert_array_equal(result[...], expected)
