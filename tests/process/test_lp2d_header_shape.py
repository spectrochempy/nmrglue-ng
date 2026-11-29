"""LP2D keeps serialized trace counts consistent with its output shape."""

import numpy as np
import pytest

from nmrglue.fileio import fileiobase, pipe
from nmrglue.process import pipe_proc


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


@pytest.mark.parametrize('dtype', ['float32', 'float64', 'complex64', 'complex128'])
@pytest.mark.parametrize('indirect_complex', [False, True])
@pytest.mark.parametrize('transposed', [False, True])
@pytest.mark.parametrize('ysize', [4, 8, 'default'])
@pytest.mark.parametrize('xsize', [6, 10])
def test_prediction_trace_counts_and_roundtrip(tmp_path, dtype, indirect_complex, transposed, ysize, xsize):
    data = np.tile(.8**np.arange(6), (4, 1))
    direct_complex = np.issubdtype(np.dtype(dtype), np.complexfloating)
    if direct_complex:
        data = data * (1.+.2j)
    data = data.astype(dtype)
    header = _header(data.shape, direct_complex, indirect_complex, transposed)
    input_path = tmp_path / 'input.fid'
    storage_dtype = 'complex64' if direct_complex else 'float32'
    pipe.write(str(input_path), header, data.astype(storage_dtype))
    input_header, input_data = pipe.read(input_path)
    assert input_data.shape == data.shape
    np.testing.assert_allclose(input_data, data, rtol=2e-6, atol=1e-7)
    flags = {key: value for key, value in input_header.items()
             if 'QUADFLAG' in key or key in ['FDDIMORDER', 'FDTRANSPOSED']}

    updated, result = pipe_proc.lp2d(input_header, data, xOrd=1, yOrd=1,
                                    xSize=xsize, ySize=ysize, fix_pts=False)
    rows = 8 if ysize == 'default' else ysize
    expected_count = rows / (2 if indirect_complex and not direct_complex else 1)
    assert result.shape == (rows, xsize)
    assert updated['FDSPECNUM'] == expected_count
    assert updated['FDSLICECOUNT'] == rows
    assert updated['FDSIZE'] == xsize
    assert {key: updated[key] for key in flags} == flags
    assert pipe.find_shape(updated) == (rows, xsize * (2 if direct_complex else 1))

    output_path = tmp_path / 'predicted.fid'
    pipe.write(str(output_path), updated, result.astype(storage_dtype))
    reread_header, reread_data = pipe.read(output_path)
    assert reread_header['FDSPECNUM'] == expected_count
    assert reread_header['FDSLICECOUNT'] == rows
    assert reread_data.shape == result.shape
    np.testing.assert_allclose(reread_data, result, rtol=2e-6, atol=1e-7)
