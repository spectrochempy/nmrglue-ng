from pathlib import Path
import shutil
import subprocess

import numpy as np
import pytest

from nmrglue.fileio import pipe


TEMPLATE = (Path(__file__).parents[1] / 'fixtures' / 'fileio' / 'data'
            / 'nmrpipe_3d_freq.dir' / 'nmrpipe_3d_freq_%03d.ft3')
SELECTIONS = [
    (slice(None), slice(1, 2), slice(None)),
    (slice(1, 2), slice(None), slice(2, 5)),
    (slice(None), slice(None, None, 2), slice(None, None, 2)),
    (slice(None, None, -1), slice(None, None, -1), slice(None, None, -1)),
    (slice(0, 1), slice(0, 1), slice(0, 1)),
    (slice(None), slice(None), slice(None)),
    (slice(0, 0), slice(None), slice(None)),
    (slice(None), slice(0, 0), slice(None)),
]


@pytest.mark.parametrize('selection', SELECTIONS)
@pytest.mark.parametrize('existing', [False, True])
@pytest.mark.parametrize('strided', [False, True])
def test_partial_real_planes_preserve_unselected_data(tmp_path, selection, existing, strided):
    dic, template = pipe.read(str(TEMPLATE))
    shape = template.shape
    values = np.arange(np.prod(shape), dtype='float32').reshape(shape) + 100
    patch = values[selection].copy()
    if strided:
        storage = np.empty(patch.shape[:-1] + (patch.shape[-1] * 2,), dtype='float32')
        storage[..., ::2] = patch
        patch = storage[..., ::2]
    original = patch.copy()
    mask = str(tmp_path / 'plane%03d.ft3')
    expected = np.full(shape, -7. if existing else 0., dtype='float32')
    headers = {}
    if existing:
        pipe.write(mask, dic, expected)
        headers = {z: Path(mask % (z + 1)).read_bytes()[:2048] for z in range(shape[0])}
        dic['FDCOMMENT'] = 'must not replace existing plane headers'
    before = dict(dic)
    pipe.write_slice_3D(mask, dic, patch, shape, selection)
    expected[selection] = values[selection]
    selected = set(range(shape[0])[selection[0]])
    for z in range(shape[0]):
        filename = Path(mask % (z + 1))
        if not existing and z not in selected:
            assert not filename.exists()
            continue
        assert filename.stat().st_size == 2048 + shape[1] * shape[2] * 4
        np.testing.assert_array_equal(np.fromfile(filename, dtype='float32', offset=2048),
                                      expected[z].ravel())
        if existing:
            assert filename.read_bytes()[:2048] == headers[z]
        rdic, actual = pipe.read(str(filename))
        np.testing.assert_array_equal(actual, expected[z])
        assert rdic['FDSIZE'] == shape[2]
        assert rdic['FDSPECNUM'] == shape[1]
    if existing or len(selected) == shape[0]:
        for read in (pipe.read, pipe.read_lowmem):
            _, actual = read(mask)
            np.testing.assert_array_equal(actual[:], expected)
    assert dic == before
    np.testing.assert_array_equal(patch, original)


@pytest.mark.parametrize('lead', ['x', 'y', 'z'])
def test_real_iter3d_writes_all_planes_and_restarts(tmp_path, lead):
    _, original = pipe.read(str(TEMPLATE))
    iterator = pipe.iter3D(str(TEMPLATE), in_lead=lead)
    expected_planes = original.transpose({'x': (0, 1, 2), 'y': (0, 2, 1), 'z': (1, 2, 0)}[lead])
    mask = str(tmp_path / 'output%03d.ft3')
    for index, (dic, plane) in enumerate(iterator):
        np.testing.assert_array_equal(plane, expected_planes[index])
        iterator.write(mask, plane, dic)
        dic['FDCOMMENT'] = 'iterator dictionaries are independent'
    assert index + 1 == len(expected_planes)
    with pytest.raises(StopIteration):
        next(iterator)
    iterator.reinitialize()
    dic, plane = next(iterator)
    assert dic['FDCOMMENT'] != 'iterator dictionaries are independent'
    np.testing.assert_array_equal(plane, expected_planes[0])
    expected = original.transpose(0, 2, 1) if lead == 'y' else original
    for read in (pipe.read, pipe.read_lowmem):
        _, actual = read(mask)
        np.testing.assert_array_equal(actual[:], expected)


def test_partial_writer_rejects_non_3d_data(tmp_path):
    dic, data = pipe.read(str(TEMPLATE))
    with pytest.raises(ValueError, match='passed array must be 3D'):
        pipe.write_slice_3D(str(tmp_path / '%03d.ft3'), dic, data[0], data.shape,
                            (slice(None),) * 3)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.external_software
def test_partial_real_plane_is_readable_by_nmrpipe(tmp_path):
    binary = shutil.which('nmrPipe')
    if binary is None:
        pytest.skip('NMRPipe executable is not available')
    dic, source = pipe.read(str(TEMPLATE))
    mask = str(tmp_path / 'plane%03d.ft3')
    selection = (slice(None), slice(1, 2), slice(None))
    pipe.write_slice_3D(mask, dic, source[selection], source.shape, selection)
    output = tmp_path / 'native.ft3'
    subprocess.run([binary, '-in', mask % 1, '-fn', 'MULT', '-c', '1',
                    '-out', str(output), '-ov'], check=True, capture_output=True)
    expected = np.zeros(source.shape[1:], dtype='float32')
    expected[1] = source[0, 1]
    np.testing.assert_array_equal(np.fromfile(output, dtype='float32', offset=2048), expected.ravel())
