"""Synthetic processed-storage contracts; no native 3D acquisition claim.

Bruker TopSpin Processing Commands and Parameters v007 (H9776SA3_7_007,
2020), sections NC_proc, XDIM and 3D processing: status metadata define
scaling, subcube sizes and component names. Reference:
https://nmr.chem.ucsb.edu/docs/Bruker_NMR_Manuals/processing-reference_v007.pdf
Payloads below are literal struct words, independently mapped by scalar
coordinates rather than the reader or its reorder_submatrix helper.
"""
from copy import deepcopy
from itertools import product
import math
import struct

import numpy as np
import pytest

from nmrglue.fileio import bruker


LAYOUTS = [((8,), (4,)), ((4, 8), (2, 4)), ((4, 6, 8), (2, 3, 4))]


def _component_names(ndim):
    return [str(ndim) + ''.join(parts) for parts in product('ri', repeat=ndim)]


def _values(shape, component):
    # Each axis and component contributes a distinct decimal digit range.
    result = np.empty(shape, dtype='float64')
    for coordinate in np.ndindex(shape):
        result[coordinate] = component * 1000 - 20 + sum(
            value * 10 ** axis for axis, value in enumerate(reversed(coordinate)))
    return result


def _disk_words(shape, tile, component):
    # In disk order: complete subcubes, direct coordinate varying fastest.
    words = []
    block_counts = tuple(size // width for size, width in zip(shape, tile))
    for disk_index in range(math.prod(shape)):
        block_number, local_number = divmod(disk_index, math.prod(tile))
        coordinate = []
        for count, width in reversed(list(zip(block_counts, tile))):
            block_number, block = divmod(block_number, count)
            local_number, local = divmod(local_number, width)
            coordinate.append(block * width + local)
        words.append(component * 1000 - 20 + sum(
            value * 10 ** axis for axis, value in enumerate(coordinate)))
    return words


def _write_headers(path, shape, tile, big=False, isfloat=False, nc=-3):
    for axis, (size, width) in enumerate(zip(reversed(shape), reversed(tile))):
        name = 'procs' if axis == 0 else f'proc{axis + 1}s'
        # Higher-dimensional NC_proc must not override direct status scaling.
        (path / name).write_text(
            f'##TITLE= synthetic {name}\n##$SI= {size}\n##$XDIM= {width}\n'
            f'##$BYTORDP= {int(big)}\n##$DTYPP= {2 if isfloat else 0}\n'
            f'##$NC_proc= {nc if axis == 0 else 19}\n##END=')


@pytest.mark.parametrize('shape,tile', LAYOUTS)
@pytest.mark.parametrize('big,isfloat', list(product([False, True], repeat=2)))
@pytest.mark.parametrize('nc', [-3, 0, 4])
@pytest.mark.parametrize('all_components', [False, True])
@pytest.mark.parametrize('scale', [False, True])
def test_processed_components_decode_tiling_types_and_scaling(
        tmp_path, shape, tile, big, isfloat, nc, all_components, scale):
    _write_headers(tmp_path, shape, tile, big, isfloat, nc)
    names = _component_names(len(shape))
    for component, name in enumerate(names):
        words = _disk_words(shape, tile, component)
        (tmp_path / name).write_bytes(struct.pack(
            ('>' if big else '<') + ('d' if isfloat else 'i') * len(words), *words))
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    header, actual = bruker.read_pdata(
        str(tmp_path), read_acqus=False, all_components=all_components, scale_data=scale)
    outputs = actual if isinstance(actual, list) else [actual]
    assert len(outputs) == (2 ** len(shape) if all_components else 1)
    assert bruker.guess_shape_and_submatrix_shape(header) == (shape, tile)
    for component, output in enumerate(outputs):
        expected = _values(shape, component) * (2. ** nc if scale else 1)
        np.testing.assert_array_equal(output, expected)
        assert output.shape == shape
        assert output.dtype.kind == ('f' if scale or isfloat else 'i')
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


@pytest.mark.parametrize('ndim', [1, 2, 3, 4])
def test_processed_geometry_uses_status_axes_in_reverse_order(ndim):
    sizes = [8, 6, 4, 2][:ndim]
    widths = [4, 3, 2, 1][:ndim]
    header = {('procs' if axis == 0 else f'proc{axis + 1}s'):
              {'SI': size, 'XDIM': width}
              for axis, (size, width) in enumerate(zip(sizes, widths))}
    before = deepcopy(header)
    assert bruker.guess_shape_and_submatrix_shape(header) == (
        tuple(reversed(sizes)), tuple(reversed(widths)))
    assert header == before


@pytest.mark.parametrize('axis,key', list(product(range(4), ['SI', 'XDIM'])))
def test_incomplete_processed_geometry_is_reported_unknown(axis, key):
    header = {name: {'SI': 4, 'XDIM': 2}
              for name in ['procs', 'proc2s', 'proc3s', 'proc4s']}
    del header[['procs', 'proc2s', 'proc3s', 'proc4s'][axis]][key]
    before = deepcopy(header)
    assert bruker.guess_shape_and_submatrix_shape(header) == (None, None)
    assert header == before


def test_missing_processed_metadata_keeps_flat_words_and_warns(tmp_path):
    (tmp_path / '1r').write_bytes(struct.pack('<4i', 7, -8, 9, -10))
    with pytest.warns(UserWarning) as warnings:
        header, actual = bruker.read_pdata(str(tmp_path), read_acqus=False, read_procs=False)
    assert [str(w.message) for w in warnings] == [
        'Submatrix shape not defined, returning 1D data',
        'Data shape not defined, returning 1D data',
        'Unable to scale data, returning unscaled data']
    assert header == {}
    np.testing.assert_array_equal(actual, [7, -8, 9, -10])


@pytest.mark.parametrize('shape,tile', [((4, 4), (2, 2)), ((2, 2), (0, 2))])
def test_incompatible_processed_layout_warns_and_preserves_words(tmp_path, shape, tile):
    filename = tmp_path / '2rr'
    raw = struct.pack('>4d', 3.5, -7.25, 11.0, 2.5)
    filename.write_bytes(raw)
    with pytest.warns(UserWarning, match='unable to reorder data'):
        header, actual = bruker.read_pdata_binary(filename, shape, tile, big=True, isfloat=True)
    assert header == {'FILE_SIZE': len(raw)}
    np.testing.assert_array_equal(actual, [3.5, -7.25, 11.0, 2.5])
    assert filename.read_bytes() == raw


def test_all_components_reads_only_present_components_in_documented_order(tmp_path):
    shape, tile = (4, 6, 8), (2, 3, 4)
    _write_headers(tmp_path, shape, tile, nc=0)
    for component, name in [(0, '3rrr'), (2, '3rir'), (7, '3iii')]:
        (tmp_path / name).write_bytes(struct.pack('<192i', *_disk_words(shape, tile, component)))
    _, actual = bruker.read_pdata(str(tmp_path), read_acqus=False, all_components=True)
    assert len(actual) == 3
    for output, component in zip(actual, [0, 2, 7]):
        np.testing.assert_array_equal(output, _values(shape, component))


@pytest.mark.parametrize('header', [{}, {'procs': {}}])
@pytest.mark.parametrize('reverse', [False, True])
def test_missing_scaling_metadata_warns_without_changing_samples(header, reverse):
    data = np.array([3.5, -7.25, 0., 1.25])
    data.setflags(write=False)
    before = deepcopy(header)
    with pytest.warns(UserWarning, match='Unable to scale data'):
        actual = bruker.scale_pdata(header, data, reverse=reverse)
    np.testing.assert_array_equal(actual, data)
    assert header == before


@pytest.mark.parametrize('nc', [-3, 0, 4])
def test_processed_scaling_and_inverse_preserve_readonly_input(nc):
    data = np.array([[3.5, -7.25], [0., 1.25]])
    original = data.copy()
    data.setflags(write=False)
    header = {'procs': {'NC_proc': nc}}
    scaled = bruker.scale_pdata(header, data)
    np.testing.assert_array_equal(scaled, data * 2. ** nc)
    np.testing.assert_array_equal(bruker.scale_pdata(header, scaled, reverse=True), data)
    np.testing.assert_array_equal(data, original)


@pytest.mark.parametrize('big,isfloat', list(product([False, True], repeat=2)))
@pytest.mark.parametrize('geometry', ['shape', 'submatrix', 'both'])
def test_explicit_processed_overrides_and_acquisition_file_selection(
        tmp_path, big, isfloat, geometry):
    shape, tile = (4, 8), (2, 4)
    # Explicit binary overrides take priority over contradictory status types.
    _write_headers(tmp_path, shape, tile, big=not big, isfloat=not isfloat, nc=0)
    acquisition = '##TITLE= synthetic acqus\n##$AQ_mod= 0\n##$TD= 8\n##END='
    (tmp_path / 'acqus').write_text(acquisition)
    words = _disk_words(shape, tile, 0)
    raw = struct.pack(('>' if big else '<') + ('d' if isfloat else 'i') * 32, *words)
    (tmp_path / '2rr').write_bytes(raw)
    kwargs = {}
    if geometry in ['shape', 'both']:
        kwargs['shape'] = shape
    if geometry in ['submatrix', 'both']:
        kwargs['submatrix_shape'] = tile
    selected = ['2rr', 'missing']
    header, actual = bruker.read_pdata(
        str(tmp_path), bin_files=selected, acqus_files=['acqus'],
        big=big, isfloat=isfloat, **kwargs)
    assert selected == ['2rr', 'missing']
    assert header['acqus'] == {'_coreheader': ['##TITLE= synthetic acqus'],
                               '_comments': [], 'AQ_mod': 0, 'TD': 8}
    np.testing.assert_array_equal(actual, _values(shape, 0))
    assert (tmp_path / '2rr').read_bytes() == raw
    assert (tmp_path / 'acqus').read_text() == acquisition


def test_read_pdata_reports_when_none_of_the_requested_components_exist(tmp_path):
    requested = ["2rr", "2ii"]
    with pytest.raises(OSError, match="No Bruker binary file"):
        bruker.read_pdata(tmp_path, bin_files=requested)
    assert requested == ["2rr", "2ii"]
