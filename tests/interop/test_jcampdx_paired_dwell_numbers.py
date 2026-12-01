"""Paired physical dwell accepts representable Real values consistently."""

from copy import deepcopy
from fractions import Fraction

import numpy as np
import pytest

from nmrglue import interop
from test_jcampdx_echo_antiecho import _fid


MODES = [('echo-antiecho', 'Echo-Antiecho'), ('states', 'States'), ('states-tppi', 'States-TPPI')]


def read_pairs(tmp_path, mode, label):
    text, expected = _fid()
    path = tmp_path / (mode + '.dx')
    path.write_text(text.replace('Echo-Antiecho', label))
    return interop.read(path, profile='jcampdx-fid-2d'), expected, path


@pytest.mark.parametrize('mode,label', MODES)
@pytest.mark.parametrize('sign', ['none', 'conjugate'])
@pytest.mark.parametrize('dwell,expected_time,expected_width', [
    (.003, .003, 333.3333333333333),
    (Fraction(3, 1000), .003, 333.3333333333333),
    (10**20, 1e20, 1e-20),
    (np.int64(1), 1., 1.),
])
def test_representable_real_dwell_preserves_channels_and_calibration(
        tmp_path, mode, label, sign, dwell, expected_time, expected_width):
    raw, expected, path = read_pairs(tmp_path, mode, label)
    saved = deepcopy(dict(raw.metadata))
    source = path.read_bytes()
    result = interop.normalize(raw, quadrature=mode, conjugation=sign,
                               confirm_adjacent_pairs=True, indirect_dwell_s=dwell)
    values = expected.conj() if sign == 'conjugate' else expected
    if mode == 'echo-antiecho':
        np.testing.assert_array_equal(result.data[0], values[[0, 2]])
        np.testing.assert_array_equal(result.data[1], values[[1, 3]])
    else:
        for plane, channel in zip(result.data, [values[[0, 2]].real, values[[0, 2]].imag,
                                               values[[1, 3]].real, values[[1, 3]].imag]):
            np.testing.assert_array_equal(plane, channel)
    np.testing.assert_array_equal(result.axes[0].values, [0, expected_time])
    np.testing.assert_array_equal(result.axes[1].values, [0, .001, .002])
    assert result.acquisition['dwell_time_s'] == (expected_time, .001)
    assert result.acquisition['spectral_width_hz'][0] == pytest.approx(expected_width, rel=1e-15, abs=0)
    assert result.acquisition['indirect_dwell_source'] == 'caller'
    assert result.applied_operations[0]['conjugation'] == sign
    np.testing.assert_array_equal(raw.data, expected)
    np.testing.assert_array_equal(raw.axes[0].values, [0, .002, .004, .006])
    assert raw.metadata == saved
    assert path.read_bytes() == source


@pytest.mark.parametrize('mode,label', MODES)
@pytest.mark.parametrize('dwell', [Fraction(0), Fraction(-3, 1000), Fraction(1, 10**1000),
                                  10**1000, Fraction(10**1000)])
def test_nonpositive_or_unrepresentable_real_dwell_is_rejected(tmp_path, mode, label, dwell):
    raw, expected, path = read_pairs(tmp_path, mode, label)
    source = path.read_bytes()
    with pytest.raises(ValueError, match='indirect_dwell_s'):
        interop.normalize(raw, quadrature=mode, conjugation='none',
                          confirm_adjacent_pairs=True, indirect_dwell_s=dwell)
    np.testing.assert_array_equal(raw.data, expected)
    assert path.read_bytes() == source
