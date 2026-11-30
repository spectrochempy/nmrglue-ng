from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pytest

from nmrglue.fileio import pipe


ROOT = Path(__file__).parents[1] / 'fixtures' / 'fileio' / 'data'
SCHEMES = ['2d', '2d-transposed', '3d', '4d-one-index', '4d-two-index', '3d-stream', '4d-stream']


def _case(tmp_path, scheme, complex_data, byteorder):
    kind, suffix = ('time', 'fid') if complex_data else ('freq', 'ft2')
    ndim = int(scheme[0])
    shape = {2: (4, 8) if complex_data else (2, 8),
             3: (4, 6, 8) if complex_data else (2, 3, 8),
             4: (4, 6, 8, 5) if complex_data else (2, 3, 4, 5)}[ndim]
    if scheme == '2d-transposed':
        shape = (16, 2) if complex_data else (8, 2)
    if not complex_data and ndim > 2:
        suffix = f'ft{ndim}'
    stem = f'nmrpipe_{ndim}d_{kind}'
    if scheme == '2d-transposed':
        stem += '_tp'
    if scheme in ('2d', '2d-transposed', '3d-stream', '4d-stream'):
        source_mask = ROOT / f'{stem}.{suffix}'
        indices = [()]
    elif scheme == '3d':
        source_mask = ROOT / f'{stem}.dir' / f'{stem}_%03d.{suffix}'
        indices = [(z + 1,) for z in range(shape[0])]
    elif scheme == '4d-one-index':
        source_mask = ROOT / f'{stem}_1.dir' / f'{stem}_%03d.{suffix}'
        indices = [(z + 1,) for z in range(shape[0] * shape[1])]
    else:
        source_mask = ROOT / f'{stem}_2.dir' / f'{stem}_%03d_%03d.{suffix}'
        indices = [(a + 1, z + 1) for a in range(shape[0]) for z in range(shape[1])]
    target_mask = str(tmp_path / source_mask.name)
    expected_parts = []
    source_bytes = {}
    for index in indices:
        source = Path(str(source_mask) % index) if index else source_mask
        content = source.read_bytes()
        source_bytes[source] = content
        words = np.frombuffer(content, dtype='<f4')
        assert words[2] == np.float32(2.345)
        path = Path(target_mask % index) if index else Path(target_mask)
        path.write_bytes(content if byteorder == '<' else words.byteswap().tobytes())
        part_shape = shape[-2:] if index else shape
        stored_shape = part_shape[:-1] + (part_shape[-1] * (2 if complex_data else 1),)
        stored = words[512:].reshape(stored_shape)
        part = (stored[..., :part_shape[-1]] + 1j * stored[..., part_shape[-1]:]
                if complex_data else stored)
        expected_parts.append(part)
    expected = np.array(expected_parts).reshape(shape).astype('complex64' if complex_data else 'float32')
    return target_mask, expected, source_bytes


@pytest.mark.parametrize('scheme', SCHEMES)
@pytest.mark.parametrize('complex_data', [False, True])
@pytest.mark.parametrize('byteorder', ['<', '>'])
def test_lowmem_preserves_file_byte_order(tmp_path, scheme, complex_data, byteorder):
    mask, expected, originals = _case(tmp_path, scheme, complex_data, byteorder)
    dic, lazy = pipe.read_lowmem(mask)
    eager_dic, eager = pipe.read(mask)
    assert dic == eager_dic
    assert lazy.shape == expected.shape
    assert lazy.dtype == expected.dtype
    assert lazy.bswap == (byteorder != ('<' if sys.byteorder == 'little' else '>'))
    np.testing.assert_array_equal(eager, expected)
    np.testing.assert_array_equal(lazy[:], expected)
    selection = tuple(slice(None, None, -2) for _ in expected.shape)
    np.testing.assert_array_equal(lazy[selection], expected[selection].squeeze())
    np.testing.assert_array_equal(lazy[(-1,) * expected.ndim], expected[(-1,) * expected.ndim])
    np.testing.assert_array_equal(lazy.transpose()[:], expected.transpose())
    np.testing.assert_array_equal(lazy.swapaxes(0, -1)[:], expected.swapaxes(0, -1))
    if scheme == '3d':
        np.testing.assert_array_equal(pipe.pipe_3d(mask, fcheck=True)[:], expected)
    elif scheme in ('4d-one-index', '4d-two-index'):
        np.testing.assert_array_equal(pipe.pipe_4d(mask, fcheck=True)[:], expected)
    first = mask % ((1,) * mask.count('%')) if '%' in mask else mask
    np.testing.assert_array_equal(pipe.get_fdata(first), pipe.get_fdata(Path(first).read_bytes()))
    output = str(tmp_path / ('roundtrip_' + Path(mask).name))
    pipe.write_lowmem(output, dic, lazy)
    _, restored = pipe.read(output)
    np.testing.assert_array_equal(restored, expected)
    for path, before in originals.items():
        assert path.read_bytes() == before


@pytest.mark.external_software
@pytest.mark.parametrize('complex_data', [False, True])
def test_opposite_endian_fixture_agrees_with_nmrpipe(tmp_path, complex_data):
    binary = shutil.which('nmrPipe')
    if binary is None:
        pytest.skip('NMRPipe executable is not available')
    byteorder = '>' if sys.byteorder == 'little' else '<'
    filename, expected, _ = _case(tmp_path, '2d', complex_data, byteorder)
    output = tmp_path / 'native.dat'
    subprocess.run([binary, '-in', filename, '-fn', 'MULT', '-c', '1',
                    '-out', str(output), '-ov'], check=True, capture_output=True)
    _, native = pipe.read(str(output))
    _, lazy = pipe.read_lowmem(filename)
    np.testing.assert_array_equal(native, expected)
    np.testing.assert_array_equal(lazy[:], native)
