"""Reject output row counts that cannot encode complete mixed-quadrature pairs."""

import copy

import numpy as np
import pytest

from nmrglue.fileio import fileiobase, pipe
from nmrglue.process import pipe_proc, proc_lp


def _header(shape, direct_complex, indirect_complex, transposed):
    universal = fileiobase.create_blank_udic(2)
    for axis, (size, complex_axis) in enumerate(zip(shape, [indirect_complex, direct_complex])):
        universal[axis].update(size=size, complex=complex_axis,
                               sw=1000., obs=400., car=1800.)
    header = pipe.create_dic(universal)
    header['FDSPECNUM'] = shape[0] / (2 if indirect_complex and not direct_complex else 1)
    header['FDSLICECOUNT'] = shape[0]
    if transposed:
        suffixes = {key[4:] for key in header if key.startswith('FDF1')}
        suffixes &= {key[4:] for key in header if key.startswith('FDF2')}
        for suffix in suffixes:
            a, b = 'FDF1'+suffix, 'FDF2'+suffix
            header[a], header[b] = header[b], header[a]
        header['FDDIMORDER'][:2] = [1., 2.]
        header['FDDIMORDER1'], header['FDDIMORDER2'] = 1., 2.
        header['FDTRANSPOSED'] = 1.
    return header


@pytest.mark.parametrize('dtype', ['float32', 'float64'])
@pytest.mark.parametrize('transposed', [False, True])
@pytest.mark.parametrize('rows', [5, 7, 9])
@pytest.mark.parametrize('xsize', [6, 'default'])
def test_odd_mixed_quadrature_output_is_rejected_before_prediction(dtype, transposed, rows, xsize, monkeypatch):
    data = np.tile(.8**np.arange(6), (4, 1)).astype(dtype)
    original = data.copy()
    header = _header(data.shape, False, True, transposed)
    before = copy.deepcopy(header)

    def unexpected_prediction(*args, **kwargs):
        pytest.fail('unserializable output reached the prediction routine')

    monkeypatch.setattr(pipe_proc.proc_lp, 'lp2d', unexpected_prediction)
    with pytest.raises(ValueError, match='even number of output rows'):
        pipe_proc.lp2d(header, data, xOrd=1, yOrd=1, xSize=xsize, ySize=rows)
    np.testing.assert_array_equal(data, original)
    assert header == before


def test_recorded_odd_output_reproduction_is_rejected():
    data = np.tile(.8**np.arange(6), (4, 1)).astype('float32')
    header = _header(data.shape, False, True, False)
    with pytest.raises(ValueError, match='even number of output rows'):
        pipe_proc.lp2d(header, data, xOrd=1, yOrd=1, xSize=6, ySize=5)


VALID = [(dtype, indirect, rows) for dtype in ['float32', 'float64', 'complex64', 'complex128']
         for indirect in [False, True] for rows in [5, 6, 'default']
         if not (dtype.startswith('float') and indirect and rows == 5)]


@pytest.mark.parametrize('dtype,indirect_complex,rows', VALID)
@pytest.mark.parametrize('transposed', [False, True])
def test_supported_row_counts_still_serialize(tmp_path, dtype, indirect_complex, rows, transposed):
    direct_complex = np.issubdtype(np.dtype(dtype), np.complexfloating)
    data = np.tile(.8**np.arange(6), (4, 1)).astype(dtype)
    header = _header(data.shape, direct_complex, indirect_complex, transposed)
    result_header, result = pipe_proc.lp2d(header, data, xOrd=1, yOrd=1,
                                          xSize=8, ySize=rows, fix_pts=False)
    size = 8 if rows == 'default' else rows
    expected = np.tile(.8**np.arange(8), (size, 1))
    np.testing.assert_allclose(result, expected, rtol=3e-6, atol=1e-7)
    path = tmp_path/'predicted.fid'
    pipe.write(str(path), result_header, result.astype('complex64' if direct_complex else 'float32'))
    reread_header, reread_data = pipe.read(path)
    assert reread_data.shape == (size, 8)
    np.testing.assert_allclose(reread_data, result, rtol=3e-6, atol=1e-7)
    assert reread_header['FDSPECNUM'] == size / (2 if indirect_complex and not direct_complex else 1)


def test_array_only_low_level_prediction_can_still_return_odd_rows():
    data = np.tile(.8**np.arange(6), (4, 1)).astype('float32')
    result = proc_lp.lp2d(data.T, pred=1, P=1, M=1, fix_points=False).T
    assert result.shape == (5, 6)
    np.testing.assert_allclose(result, np.tile(.8**np.arange(6), (5, 1)), rtol=3e-6, atol=1e-7)
