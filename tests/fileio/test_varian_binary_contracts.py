"""Synthetic Varian binary layouts built independently of nmrglue writers.

Structures, big-endian conversion and shared status masks: OpenVnmrJ data.h,
commit 0f6b0a4664def0cdf2ee9eb37cb2df7369f38ca3. These tests qualify parsing
and trace ordering, not native acquisition metadata or vendor processing.
"""

import struct

import numpy as np
import pytest

from nmrglue.fileio import varian


FORMATS = [('>i2', 0x11), ('>i4', 0x15), ('>f4', 0x19)]


def _binary_fid(path, nblocks=2, ntraces=2, npoints=5, dtype='>i4', status=0x15, nbheaders=1):
    dtype = np.dtype(dtype)
    if nbheaders >= 2:
        status |= 0x20
    words = np.arange(nblocks*ntraces*2*npoints).reshape(nblocks, ntraces, 2*npoints)
    words = words-13
    words[..., 1::2] = -3*words[..., 1::2]-2
    if dtype.kind == 'f':
        words = words.astype(float)/4
    byte_count = 2*npoints*dtype.itemsize
    file_fields = (nblocks, ntraces, 2*npoints, dtype.itemsize, byte_count,
                   28*nbheaders+ntraces*byte_count, 0, status, nbheaders)
    content = bytearray(struct.pack('>6ihhi', *file_fields))
    headers, hyperheaders = [], []
    for block in range(nblocks):
        fields = (block, status | 0x80, block+1, 0x10, 20+block,
                  block+.25, -block-.5, block+.125, -block-.75)
        content.extend(struct.pack('>4hi4f', *fields))
        headers.append(fields)
        if nbheaders >= 2:
            extra = (7, 2, 8, 9, 123+block, block+1.25, -block-2.5, .125, -.25)
            content.extend(struct.pack('>4hi4f', *extra))
            hyperheaders.append(extra)
        for extra_index in range(2, nbheaders):
            content.extend(bytes([0x30+extra_index])*28)
        content.extend(words[block].astype(dtype).tobytes())
    path.write_bytes(content)
    expected = words[..., ::2]+1j*words[..., 1::2]
    return expected.reshape(nblocks*ntraces, npoints), file_fields, headers, hyperheaders


def _assert_headers(parsed, file_fields, headers, hyperheaders, read_blockhead):
    names = ('nblocks', 'ntraces', 'np', 'ebytes', 'tbytes', 'bbytes', 'vers_id', 'status', 'nbheaders')
    assert tuple(parsed[k] for k in names) == file_fields
    if not read_blockhead:
        assert 'blockheader' not in parsed
        return
    assert len(parsed['blockheader']) == len(headers)
    ordinary_names = ('scale', 'status', 'index', 'mode', 'ctcount', 'lpval', 'rpval', 'lvl', 'tlt')
    for index, (actual, fields) in enumerate(zip(parsed['blockheader'], headers)):
        assert tuple(actual[k] for k in ordinary_names) == fields
        assert actual['S_COMPLEX'] == 1
        if hyperheaders:
            extra_names = ('s_spare1', 'status', 's_spare2', 's_spare3', 'l_spare1',
                           'lpval1', 'rpval1', 'f_spare1', 'f_spare2')
            assert tuple(actual['hyperhead'][k] for k in extra_names) == hyperheaders[index]
            assert actual['hyperhead']['UHYPERCOMPLEX'] == 1
        else:
            assert 'hyperhead' not in actual


@pytest.mark.parametrize('nblocks', [2, 4])
@pytest.mark.parametrize('ntraces', [1, 2, 3])
@pytest.mark.parametrize('dtype,status', FORMATS)
@pytest.mark.parametrize('nbheaders', [1, 2, 4])
@pytest.mark.parametrize('read_blockhead', [False, True])
@pytest.mark.parametrize('reader', [varian.read_fid, varian.read_fid_ntraces])
def test_binary_block_and_trace_layout(tmp_path, nblocks, ntraces, dtype, status, nbheaders, read_blockhead, reader):
    path = tmp_path/'fid'
    expected, fields, headers, extra = _binary_fid(path, nblocks, ntraces,
                                                 dtype=dtype, status=status, nbheaders=nbheaders)
    original = path.read_bytes()
    parsed, actual = reader(path, shape=(999, 999), torder='ignored', as_2d=True,
                            read_blockhead=read_blockhead)
    np.testing.assert_array_equal(actual, expected)
    assert actual.dtype == np.dtype('complex64' if dtype != '>i4' else 'complex128')
    _assert_headers(parsed, fields, headers, extra, read_blockhead)
    assert path.read_bytes() == original


@pytest.mark.parametrize('reader', [varian.read_fid, varian.read_fid_ntraces])
@pytest.mark.parametrize('order,indices', [
    ('flat', [0, 1, 2, 3, 4, 5, 6, 7]),
    ('regular', [0, 1, 4, 5, 2, 3, 6, 7]),
    ('opposite', [0, 2, 4, 6, 1, 3, 5, 7]),
])
def test_three_dimensional_phase_loop_order_has_explicit_trace_oracle(tmp_path, reader, order, indices):
    path = tmp_path/'fid'
    raw, _, _, _ = _binary_fid(path, nblocks=4, ntraces=2)
    _, actual = reader(path, shape=(2, 4, 5), torder=order)
    # regular loops: evolution then phase2,phase; opposite: evolution then phase,phase2.
    np.testing.assert_array_equal(actual, raw[indices].reshape(2, 4, 5))


@pytest.mark.parametrize('reader', [varian.read_fid, varian.read_fid_ntraces])
@pytest.mark.parametrize('shape,warning', [(None, 'unknown shape'), ((7, 5), 'cannot be shaped'),
                                         ((2, 2, 5), 'returning raw 2D data')])
def test_missing_or_inconsistent_shape_preserves_all_traces(tmp_path, reader, shape, warning):
    path = tmp_path/'fid'
    expected, _, _, _ = _binary_fid(path, nblocks=2, ntraces=3)
    with pytest.warns(UserWarning, match=warning):
        _, actual = reader(path, shape=shape, torder='regular')
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.parametrize('nbheaders', [1, 2, 4])
def test_multi_trace_low_memory_reader_explicitly_rejects_unsupported_layout(tmp_path, nbheaders):
    path = tmp_path/'fid'
    _binary_fid(path, ntraces=3, nbheaders=nbheaders)
    with pytest.raises(NotImplementedError):
        varian.read_fid_lowmem(path, shape=(6, 5))


@pytest.mark.parametrize('dtype,status', FORMATS)
@pytest.mark.parametrize('nbheaders', [1, 2, 4])
@pytest.mark.parametrize('order,shape,indices', [
    ('flat', None, list(range(8))),
    ('flat', (8, 5), list(range(8))),
    ('regular', (2, 4, 5), [0, 1, 4, 5, 2, 3, 6, 7]),
    ('opposite', (2, 4, 5), [0, 2, 4, 6, 1, 3, 5, 7]),
])
def test_single_trace_low_memory_offsets_slices_and_axis_views(tmp_path, dtype, status, nbheaders, order, shape, indices):
    path = tmp_path/'fid'
    raw, _, _, _ = _binary_fid(path, nblocks=8, ntraces=1,
                              dtype=dtype, status=status, nbheaders=nbheaders)
    original = path.read_bytes()
    _, lazy = varian.read_fid_lowmem(path, shape=shape, torder=order)
    expected = raw[indices].reshape((8, 5) if shape is None else shape)
    assert lazy.shape == expected.shape
    assert lazy.dtype == np.dtype('complex64' if dtype != '>i4' else 'complex128')
    for selection in [Ellipsis, (slice(1, None, 2),)*expected.ndim,
                      (slice(None, None, -1),)*expected.ndim,
                      (0,)+(slice(None),)*(expected.ndim-1),
                      (slice(0, 0),)*expected.ndim]:
        np.testing.assert_array_equal(lazy[selection], np.squeeze(expected[selection]))
    axes = tuple(reversed(range(expected.ndim)))
    np.testing.assert_array_equal(lazy.transpose(axes)[...], expected.transpose(axes))
    np.testing.assert_array_equal(lazy.swapaxes(0, -1)[...], expected.swapaxes(0, -1))
    assert path.read_bytes() == original


def test_custom_index_to_trace_callback_is_used_for_partial_reads(tmp_path):
    path = tmp_path/'fid'
    raw, _, _, _ = _binary_fid(path, nblocks=8, ntraces=1)
    _, lazy = varian.read_fid_lowmem(path, torder=lambda shape, index: shape[0]-1-index[0])
    np.testing.assert_array_equal(lazy[...], raw[::-1])
    np.testing.assert_array_equal(lazy[1::3, ::-2], raw[::-1][1::3, ::-2])


@pytest.mark.parametrize('shape,message', [((8, 4), 'last dimension'), ((7, 5), 'number of traces')])
def test_low_memory_shape_validation_prevents_wrong_offsets(tmp_path, shape, message):
    path = tmp_path/'fid'
    _binary_fid(path, nblocks=8, ntraces=1)
    with pytest.raises(ValueError, match=message):
        varian.read_fid_lowmem(path, shape=shape)


def _literal_procpar(path, phase_order):
    numeric = {'np': [10], 'ni': [2], 'ni2': [1], 'phase': [1, 2], 'phase2': [1, 2]}
    text = ''
    for name, values in numeric.items():
        text += f'{name} 7 1 32767 0 0 2 1 0 1 64\n'
        text += str(len(values))+' '+' '.join(map(str, values))+'\n0\n'
    text += f'array 2 2 0 0 0 2 1 0 1 64\n1 "{phase_order}"\n0\n'
    path.write_text(text)


@pytest.mark.parametrize('reader', [varian.read, varian.read_lowmem])
@pytest.mark.parametrize('phase_order,indices', [
    ('phase2,phase', [0, 1, 4, 5, 2, 3, 6, 7]),
    ('phase,phase2', [0, 2, 4, 6, 1, 3, 5, 7]),
])
def test_directory_reader_infers_shape_and_phase_order_from_literal_procpar(tmp_path, reader, phase_order, indices):
    raw, _, _, _ = _binary_fid(tmp_path/'fid', nblocks=8, ntraces=1)
    _literal_procpar(tmp_path/'procpar', phase_order)
    before = {name: (tmp_path/name).read_bytes() for name in ('fid', 'procpar')}
    header, result = reader(tmp_path)
    assert header['procpar']['array']['values'] == [phase_order]
    assert result.shape == (2, 4, 5)
    np.testing.assert_array_equal(result[...], raw[indices].reshape(2, 4, 5))
    assert {name: (tmp_path/name).read_bytes() for name in before} == before


@pytest.mark.parametrize('phase_order,indices', [
    ('phase2,phase', [0, 1, 4, 5, 2, 3, 6, 7]),
    ('phase,phase2', [0, 2, 4, 6, 1, 3, 5, 7]),
])
def test_directory_reader_supports_multiple_traces_per_block(tmp_path, phase_order, indices):
    raw, fields, headers, extra = _binary_fid(tmp_path/'fid', nblocks=4, ntraces=2, nbheaders=2)
    _literal_procpar(tmp_path/'procpar', phase_order)
    parsed, result = varian.read(tmp_path, read_blockhead=True)
    _assert_headers(parsed, fields, headers, extra, True)
    np.testing.assert_array_equal(result, raw[indices].reshape(2, 4, 5))


def test_directory_as_2d_bypasses_phase_order_and_declared_shape(tmp_path):
    raw, _, _, _ = _binary_fid(tmp_path/'fid', nblocks=2, ntraces=3)
    _literal_procpar(tmp_path/'procpar', 'phase2,phase')
    _, result = varian.read(tmp_path, as_2d=True, shape=(999, 999), torder='ignored')
    np.testing.assert_array_equal(result, raw)
