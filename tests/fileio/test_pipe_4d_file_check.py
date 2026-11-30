from pathlib import Path

import numpy as np
import pytest

from nmrglue.fileio import pipe


ROOT = Path(__file__).parents[1] / 'fixtures' / 'fileio' / 'data'


@pytest.mark.parametrize('complex_data', [False, True])
@pytest.mark.parametrize('two_indices', [False, True])
@pytest.mark.parametrize('byteorder', ['<', '>'])
@pytest.mark.parametrize('missing', [None, 'first', 'middle', 'last'])
def test_4d_file_check_uses_exact_one_based_plane_numbers(
        tmp_path, complex_data, two_indices, byteorder, missing):
    tmp_path = tmp_path / r'planes\set'
    tmp_path.mkdir(parents=True)
    kind, suffix = ('time', 'fid') if complex_data else ('freq', 'ft4')
    shape = (4, 6, 8, 5) if complex_data else (2, 3, 4, 5)
    stem = f'nmrpipe_4d_{kind}'
    directory = ROOT / f'{stem}_{2 if two_indices else 1}.dir'
    name = f'{stem}_%03d_%03d.{suffix}' if two_indices else f'{stem}_%03d.{suffix}'
    source_mask = str(directory / name)
    mask = str(tmp_path / name)
    indices = [(a + 1, z + 1) if two_indices else (a * shape[1] + z + 1,)
               for a in range(shape[0]) for z in range(shape[1])]
    omitted = {None: None, 'first': 0, 'middle': len(indices) // 2,
               'last': len(indices) - 1}[missing]
    expected_parts, original_bytes = [], {}
    for number, index in enumerate(indices):
        source = Path(source_mask % index)
        content = source.read_bytes()
        original_bytes[source] = content
        words = np.frombuffer(content, dtype='<f4')
        assert words[2] == np.float32(2.345)
        if number != omitted:
            Path(mask % index).write_bytes(content if byteorder == '<' else words.byteswap().tobytes())
        stored = words[512:].reshape(shape[2], shape[3] * (2 if complex_data else 1))
        expected_parts.append(stored[:, :shape[3]] + 1j * stored[:, shape[3]:]
                              if complex_data else stored)
    if omitted is not None:
        missing_path = mask % indices[omitted]
        with pytest.raises(OSError) as caught:
            pipe.pipe_4d(mask, fcheck=True)
        if caught.value.filename is not None:
            assert Path(caught.value.filename) == Path(missing_path)
        else:
            assert str(caught.value) == 'File not found: ' + missing_path
        if missing != 'first':
            unchecked = pipe.pipe_4d(mask, fcheck=False)
            assert unchecked.shape == shape
    else:
        expected = np.array(expected_parts).reshape(shape).astype('complex64' if complex_data else 'float32')
        checked = pipe.pipe_4d(mask, fcheck=True)
        np.testing.assert_array_equal(checked[:], expected)
        _, eager = pipe.read(mask)
        np.testing.assert_array_equal(eager, expected)
        checked_transposed = pipe.pipe_4d(mask, order=(1, 0, 3, 2), fcheck=True)
        np.testing.assert_array_equal(checked_transposed[:], expected.transpose(1, 0, 3, 2))
    for source, before in original_bytes.items():
        assert source.read_bytes() == before
