from pathlib import Path

import numpy as np
import pytest

from nmrglue.fileio import pipe


ROOT = Path(__file__).parents[1] / 'fixtures' / 'fileio' / 'data'
CASES = [
    ('nmrpipe_2d_time.fid', (4, 8), True),
    ('nmrpipe_2d_freq.ft2', (2, 8), False),
    ('nmrpipe_2d_time_tp.fid', (16, 2), True),
    ('nmrpipe_2d_freq_tp.ft2', (8, 2), False),
    ('nmrpipe_3d_time.dir/nmrpipe_3d_time_001.fid', (6, 8), True),
    ('nmrpipe_3d_freq.dir/nmrpipe_3d_freq_001.ft3', (3, 8), False),
    ('nmrpipe_4d_time_1.dir/nmrpipe_4d_time_001.fid', (8, 5), True),
    ('nmrpipe_4d_freq_1.dir/nmrpipe_4d_freq_001.ft4', (4, 5), False),
    ('nmrpipe_3d_time.fid', (4, 6, 8), True),
    ('nmrpipe_3d_freq.ft3', (2, 3, 8), False),
    ('nmrpipe_4d_time.fid', (4, 6, 8, 5), True),
    ('nmrpipe_4d_freq.ft4', (2, 3, 4, 5), False),
]


@pytest.mark.parametrize('filename,shape,complex_data', CASES)
@pytest.mark.parametrize('reader', [pipe.read_lowmem, pipe.read_lowmem_2D])
def test_lowmem_distinguishes_individual_planes_from_streams(filename, shape, complex_data, reader):
    path = ROOT / filename
    before = path.read_bytes()
    stored_shape = shape[:-1] + (shape[-1] * (2 if complex_data else 1),)
    stored = np.frombuffer(before, dtype='float32', offset=2048).reshape(stored_shape)
    expected = (stored[..., :shape[-1]] + 1j * stored[..., shape[-1]:]
                if complex_data else stored)
    dic, actual = reader(str(path))
    eager_dic, eager = pipe.read(str(path))
    assert actual.shape == shape
    assert actual.ndim == len(shape)
    assert actual.dtype == expected.dtype
    assert dic == eager_dic
    np.testing.assert_array_equal(actual[:], expected)
    np.testing.assert_array_equal(eager, expected)
    selection = tuple(slice(None, None, -2) for _ in shape)
    np.testing.assert_array_equal(actual[selection], expected[selection].squeeze())
    np.testing.assert_array_equal(actual[(-1,) * len(shape)], expected[(-1,) * len(shape)])
    np.testing.assert_array_equal(actual.transpose()[:], expected.transpose())
    np.testing.assert_array_equal(actual.swapaxes(0, -1)[:], expected.swapaxes(0, -1))
    assert path.read_bytes() == before


def test_read_lowmem_accepts_path_objects():
    path = ROOT / "nmrpipe_2d_freq.ft2"
    _, expected = pipe.read(path)
    _, actual = pipe.read_lowmem(path)
    np.testing.assert_array_equal(actual[:], expected)
