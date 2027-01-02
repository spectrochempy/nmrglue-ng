import struct

import numpy as np
import pytest

from nmrglue.fileio import spinsolve


@pytest.mark.parametrize('value', [
    '1', '-2.5', '', '""', '"a=b"', 'a=b=c', '=leading', 'trailing=',
    '"first = second = third"', 'https://example.test/?a=1&b=2',
])
@pytest.mark.parametrize('filename', ['data.1d', 'fid.1d', 'spectrum.1d', 'spectrum_processed.1d'])
@pytest.mark.parametrize('explicit', [False, True])
def test_processing_values_keep_equals_and_string_types(tmp_path, value, filename, explicit):
    axis = [0., .5, 1., 1.5]
    real, imag = [1., -2., 3., -4.], [.25, -.5, .75, -1.]
    interleaved = [component for pair in zip(real, imag) for component in pair]
    raw = struct.pack('<8I12f', 0, 0, 0, 0, 4, 1, 1, 1, *axis, *interleaved)
    (tmp_path / filename).write_bytes(raw)
    (tmp_path / 'acqu.par').write_text('unused = \n\nlabel = a=b\n')
    procname = 'custom.par' if explicit else 'proc.par'
    text = f' first = 1\r\n label = {value}\r\n\r\nlast = -3.5\r\n'
    (tmp_path / procname).write_bytes(text.encode('ascii'))
    kwargs = dict(specfile=filename, procpar=procname) if explicit else {}
    dic, data = spinsolve.read(tmp_path, **kwargs)
    assert dic['acqu'] == {'unused': '', 'label': 'a=b'}
    assert dic['proc'] == {'first': '1', 'label': value, 'last': '-3.5'}
    assert all(isinstance(v, str) for v in dic['proc'].values())
    np.testing.assert_array_equal(data, np.array(real) + 1j * np.array(imag))
    np.testing.assert_array_equal(dic['spectrum']['xaxis'], axis)
    assert dic['spectrum']['filename'] == filename
    assert (tmp_path / filename).read_bytes() == raw
    assert (tmp_path / procname).read_bytes() == text.encode('ascii')
