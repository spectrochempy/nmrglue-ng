import warnings

import numpy as np
import pytest

import nmrglue as ng


@pytest.mark.parametrize('mode', ['linear', 'exponential'])
@pytest.mark.parametrize('dtype', ['f4', 'f8', 'i4', 'c8', 'c16', '>f4', '>c8'])
@pytest.mark.parametrize('parameters', [(0., 0., 0.), (60., 35., .7), (90., -35., 1.2)])
@pytest.mark.parametrize('inverse', [False, True])
@pytest.mark.parametrize('ndim', [1, 2])
def test_real_phase_is_complex_rotation(mode, dtype, parameters, inverse, ndim):
    data = np.arange(36).reshape(2, 18).astype(dtype)
    if np.iscomplexobj(data):
        data += 1j * (data.real % 5)
    data = data[:, ::-2]
    if ndim == 1:
        data = data[0]
    original = data.copy()
    p0, p1, tc = parameters
    grid = np.arange(data.shape[-1]) / data.shape[-1]
    degrees = p0 + p1 * grid if mode == 'linear' else p0 * np.exp(-tc * grid)
    angle = degrees * np.pi / 180 * (-1 if inverse else 1)
    expected = data * (np.cos(angle) + 1j * np.sin(angle))
    function = ng.proc_base.ps if mode == 'linear' else ng.proc_base.ps_exp
    kwargs = dict(p0=p0, p1=p1) if mode == 'linear' else dict(p0=p0, tc=tc)
    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter('always')
        result = function(data, inv=inverse, **kwargs)
    assert not any(w.category.__name__ == 'ComplexWarning' for w in recorded)
    assert result.dtype == np.result_type(data.dtype, np.complex64)
    tol = 3e-6 if result.dtype.itemsize == 8 else 2e-12
    np.testing.assert_allclose(result, expected, rtol=tol, atol=tol)
    np.testing.assert_array_equal(data, original)
    np.testing.assert_allclose(np.abs(result), np.abs(data), rtol=tol, atol=tol)
    np.testing.assert_allclose(function(result, inv=not inverse, **kwargs), data,
                               rtol=tol, atol=tol)


@pytest.mark.parametrize('mode', ['linear', 'exponential'])
@pytest.mark.parametrize('complex_input', [False, True])
@pytest.mark.parametrize('hilbert', [False, True])
@pytest.mark.parametrize('inverse', [False, True])
def test_pipe_phase_preserves_complex_packing(tmp_path, mode, complex_input, hilbert, inverse):
    data = np.arange(9, dtype=np.float32)
    if complex_input:
        data = (data + 1j * data[::-1]).astype(np.complex64)
    udic = ng.fileiobase.create_blank_udic(1)
    udic[0].update(size=9, complex=complex_input, time=False, freq=True)
    dic = ng.pipe.create_dic(udic)
    source = data.copy()
    if hilbert:
        _, source = ng.pipe_proc.ht(dic.copy(), source)
    grid = np.arange(9) / 9
    degrees = 60. + 35. * grid if mode == 'linear' else 60. * np.exp(-.7 * grid)
    angle = degrees * np.pi / 180 * (-1 if inverse else 1)
    expected = source * (np.cos(angle) + 1j * np.sin(angle))
    header, result = ng.pipe_proc.ps(dic, data, p0=60., p1=35., tc=.7,
                                    exp=mode == 'exponential', inv=inverse, ht=hilbert)
    assert np.iscomplexobj(result)
    assert header['FDF2QUADFLAG'] == 0.
    assert header['FDQUADFLAG'] == 0.
    np.testing.assert_allclose(result, expected, rtol=3e-6, atol=3e-6)
    path = str(tmp_path / 'phased.ft1')
    ng.pipe.write(path, header, result)
    _, reread = ng.pipe.read(path)
    np.testing.assert_allclose(reread, expected, rtol=3e-6, atol=3e-6)


@pytest.mark.parametrize('transposed', [False, True])
@pytest.mark.parametrize('exponential', [False, True])
@pytest.mark.parametrize('inverse', [False, True])
def test_phase_promotes_2d_fast_axis_header(tmp_path, transposed, exponential, inverse):
    data = np.arange(48, dtype=np.float32).reshape(6, 8)
    udic = ng.fileiobase.create_blank_udic(2)
    for axis, size in enumerate(data.shape):
        udic[axis].update(size=size, complex=False, freq=True, time=False)
    dic = ng.pipe.create_dic(udic)
    if transposed:
        dic, data = ng.pipe_proc.tp(dic, data, nohyper=True)
    fn = 'FDF1' if transposed else 'FDF2'
    header, result = ng.pipe_proc.ps(dic, data, p0=90., exp=exponential, inv=inverse)
    expected = (-1j if inverse else 1j) * data
    assert np.iscomplexobj(result)
    assert header[fn + 'QUADFLAG'] == 0.
    assert header['FDQUADFLAG'] == 0.
    np.testing.assert_allclose(result, expected, atol=3e-6)
    path = str(tmp_path / 'phased.ft2')
    ng.pipe.write(path, header, result)
    _, reread = ng.pipe.read(path)
    np.testing.assert_allclose(reread, expected, atol=3e-6)


@pytest.mark.parametrize('transposed', [False, True])
@pytest.mark.parametrize('hilbert', [False, True])
@pytest.mark.parametrize('exponential', [False, True])
@pytest.mark.parametrize('inverse', [False, True])
def test_phase_restores_mixed_quadrature_trace_counts(tmp_path, transposed, hilbert,
                                                     exponential, inverse):
    data = np.arange(48, dtype=np.float32).reshape(6, 8)
    udic = ng.fileiobase.create_blank_udic(2)
    shape = (8, 3) if transposed else (6, 8)
    for axis, size in enumerate(shape):
        udic[axis].update(size=size, complex=axis == int(transposed),
                          time=False, freq=True)
    dic = ng.pipe.create_dic(udic)
    if transposed:
        dic['FDTRANSPOSED'] = 1.
        dic['FDDIMORDER1'], dic['FDDIMORDER2'] = 1., 2.
        dic['FDDIMORDER'] = [1., 2., 3., 4.]
    dic['FDSIZE'] = 8.
    dic['FDSPECNUM'] = dic['FDSLICECOUNT'] = 3.
    assert ng.pipe.find_shape(dic) == data.shape
    before_path = str(tmp_path / 'real.ft2')
    ng.pipe.write(before_path, dic, data)
    np.testing.assert_array_equal(ng.pipe.read(before_path)[1], data)
    source = data
    if hilbert:
        _, source = ng.pipe_proc.ht(dic.copy(), data)
    angle = np.pi / 3 * (-1 if inverse else 1)
    expected = source * (np.cos(angle) + 1j * np.sin(angle))
    header, result = ng.pipe_proc.ps(dic, data, p0=60., exp=exponential,
                                    inv=inverse, ht=hilbert)
    assert header['FDSPECNUM'] == 6.
    assert header['FDSLICECOUNT'] == 6.
    assert ng.pipe.find_shape(header) == (6, 16)
    np.testing.assert_allclose(result, expected, rtol=3e-6, atol=3e-6)
    after_path = str(tmp_path / 'complex.ft2')
    ng.pipe.write(after_path, header, result)
    np.testing.assert_allclose(ng.pipe.read(after_path)[1], expected, rtol=3e-6, atol=3e-6)


def test_phase_after_deleting_imaginaries_roundtrips(tmp_path):
    data = (np.arange(48).reshape(6, 8) * (1 + 2j)).astype(np.complex64)
    udic = ng.fileiobase.create_blank_udic(2)
    for axis, size in enumerate(data.shape):
        udic[axis].update(size=size, complex=True)
    dic, real = ng.pipe_proc.di(ng.pipe.create_dic(udic), data)
    assert dic['FDSPECNUM'] == 3.
    header, result = ng.pipe_proc.ps(dic, real, p0=60.)
    expected = real * (.5 + 1j * np.sqrt(3) / 2)
    assert header['FDSPECNUM'] == 6.
    assert header['FDSLICECOUNT'] == 6.
    path = str(tmp_path / 'after-di.ft2')
    ng.pipe.write(path, header, result)
    np.testing.assert_allclose(ng.pipe.read(path)[1], expected, rtol=3e-6, atol=3e-6)


@pytest.mark.parametrize('exponential', [False, True])
@pytest.mark.parametrize('inverse', [False, True])
def test_already_complex_phase_preserves_trace_counters(exponential, inverse):
    data = (np.arange(48).reshape(6, 8) * (1 + 2j)).astype(np.complex64)
    udic = ng.fileiobase.create_blank_udic(2)
    for axis, size in enumerate(data.shape):
        udic[axis].update(size=size, complex=True)
    dic = ng.pipe.create_dic(udic)
    dic['FDSLICECOUNT'] = 0.
    before = dic.copy()
    header, _ = ng.pipe_proc.ps(dic, data, p0=60., exp=exponential, inv=inverse)
    for key in ['FDSPECNUM', 'FDSLICECOUNT']:
        assert header[key] == before[key]
