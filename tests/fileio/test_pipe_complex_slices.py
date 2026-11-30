from pathlib import Path
import shutil
import subprocess

import numpy as np
import pytest

from nmrglue.fileio import pipe


TEMPLATE = (Path(__file__).parents[1] / 'fixtures' / 'fileio' / 'data'
            / 'nmrpipe_3d_time.dir' / 'nmrpipe_3d_time_%03d.fid')
SELECTIONS = [
    (slice(None), slice(1, 2), slice(None)),
    (slice(1, 2), slice(None), slice(2, 5)),
    (slice(None, None, 2), slice(None, None, 2), slice(None, None, 2)),
    (slice(None, None, -1), slice(None, None, -1), slice(None, None, -1)),
    (slice(0, 1), slice(0, 1), slice(0, 1)),
    (slice(None), slice(None), slice(None)),
    (slice(0, 0), slice(None), slice(None)),
    (slice(None), slice(0, 0), slice(None)),
]


@pytest.mark.parametrize('selection', SELECTIONS)
@pytest.mark.parametrize('existing', [False, True])
@pytest.mark.parametrize('strided', [False, True])
def test_complex_slice_preserves_both_components(tmp_path, selection, existing, strided):
    dic, template = pipe.read(str(TEMPLATE))
    shape = template.shape
    ramp = np.arange(np.prod(shape), dtype='float32').reshape(shape)
    values = (100 + ramp + 1j * (-300 - 2 * ramp)).astype('complex64')
    patch = values[selection].copy()
    if strided:
        storage = np.empty(patch.shape[:-1] + (patch.shape[-1] * 2,), dtype='complex64')
        storage[..., ::2] = patch
        patch = storage[..., ::2]
    original = patch.copy()
    mask = str(tmp_path / 'plane%03d.fid')
    expected = np.full(shape, -7. + 9j if existing else 0., dtype='complex64')
    headers = {}
    if existing:
        pipe.write(mask, dic, expected)
        headers = {z: Path(mask % (z + 1)).read_bytes()[:2048] for z in range(shape[0])}
    before = dict(dic)
    pipe.write_slice_3D(mask, dic, patch, shape, selection)
    expected[selection] = values[selection]
    selected = set(range(shape[0])[selection[0]])
    for z in range(shape[0]):
        filename = Path(mask % (z + 1))
        if not existing and z not in selected:
            assert not filename.exists()
            continue
        assert filename.stat().st_size == 2048 + 2 * shape[1] * shape[2] * 4
        stored = np.fromfile(filename, dtype='float32', offset=2048).reshape(shape[1], 2 * shape[2])
        np.testing.assert_array_equal(stored[:, :shape[2]], expected[z].real)
        np.testing.assert_array_equal(stored[:, shape[2]:], expected[z].imag)
        _, actual = pipe.read(str(filename))
        np.testing.assert_array_equal(actual, expected[z])
        if existing:
            assert filename.read_bytes()[:2048] == headers[z]
    if existing or len(selected) == shape[0]:
        for read in (pipe.read, pipe.read_lowmem):
            _, actual = read(mask)
            np.testing.assert_array_equal(actual[:], expected)
    assert dic == before
    np.testing.assert_array_equal(patch, original)


@pytest.mark.external_software
def test_partial_complex_plane_is_readable_by_nmrpipe(tmp_path):
    binary = shutil.which('nmrPipe')
    if binary is None:
        pytest.skip('NMRPipe executable is not available')
    dic, source = pipe.read(str(TEMPLATE))
    mask = str(tmp_path / 'plane%03d.fid')
    selection = (slice(None), slice(1, 2), slice(None))
    pipe.write_slice_3D(mask, dic, source[selection], source.shape, selection)
    output = tmp_path / 'native.fid'
    subprocess.run([binary, '-in', mask % 1, '-fn', 'MULT', '-c', '1',
                    '-out', str(output), '-ov'], check=True, capture_output=True)
    expected = np.zeros(source.shape[1:], dtype='complex64')
    expected[1] = source[0, 1]
    stored = np.concatenate((expected.real, expected.imag), axis=-1)
    np.testing.assert_array_equal(np.fromfile(output, dtype='float32', offset=2048), stored.ravel())
