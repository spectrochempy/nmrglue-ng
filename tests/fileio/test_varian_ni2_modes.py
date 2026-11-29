"""NI2 mode positions follow OpenVnmrJ data.h, not a shifted fourth nibble.

Reference: OpenVnmrJ/OpenVnmrJ at 0f6b0a4664def0cdf2ee9eb37cb2df7369f38ca3,
src/vnmr/data.h. PH/AV/PWR for NI2 use bits 11,12,13 (0x800,0x1000,0x2000).
Unrepresented phase-angle modes remain outside the repacking contract here.
"""

import struct

import numpy as np
import pytest

from nmrglue.fileio import varian


MASKS = {
    'NP_PHMODE': 0x1, 'NP_AVMODE': 0x2, 'NP_PWRMODE': 0x4,
    'NF_PHMODE': 0x10, 'NF_AVMODE': 0x20, 'NF_PWRMODE': 0x40,
    'NI_PHMODE': 0x100, 'NI_AVMODE': 0x200, 'NI_PWRMODE': 0x400,
    'NI2_PHMODE': 0x800, 'NI2_AVMODE': 0x1000, 'NI2_PWRMODE': 0x2000,
}
BACKGROUNDS = [0, 1, 2, 4, 0x10, 0x20, 0x40, 0x100, 0x200, 0x400, 0x421, 0x777]


@pytest.mark.parametrize('ni2', [0, 0x800, 0x1000, 0x2000])
@pytest.mark.parametrize('background', BACKGROUNDS)
@pytest.mark.parametrize('direction', ['decode', 'encode', 'roundtrip'])
def test_supported_mode_fields_use_disjoint_protocol_bits(ni2, background, direction):
    word = ni2 | background
    fields = (0, 0x19, 1, word, 3, .25, -.5, .125, -.75)
    expected = {name: int(bool(word & mask)) for name, mask in MASKS.items()}
    if direction == 'decode':
        result = varian.blockheader2dic(struct.unpack('>4hi4f', struct.pack('>4hi4f', *fields)))
        assert {key: result[key] for key in MASKS} == expected
    elif direction == 'encode':
        header = varian.make_blockheader()
        header.update(expected)
        assert varian.repack_blockheader(header)['mode'] == word
    else:
        header = varian.blockheader2dic(fields)
        assert varian.repack_blockheader(header)['mode'] == word
        assert varian.dic2blockheader(header) == list(fields)


@pytest.mark.parametrize('word', [0x8, 0x80, 0x4000, -32768])
def test_unrepresented_phase_angle_bits_are_not_mislabeled_as_ni2_power(word):
    header = varian.blockheader2dic((0, 0, 1, word, 1, 0., 0., 0., 0.))
    assert [header[k] for k in ('NI2_PHMODE', 'NI2_AVMODE', 'NI2_PWRMODE')] == [0, 0, 0]


@pytest.mark.parametrize('writer', [varian.write_fid, varian.write_fid_lowmem])
@pytest.mark.parametrize('dtype,status', [('>i2', 0x11), ('>i4', 0x15), ('>f4', 0x19)])
def test_writers_encode_ni2_modes_and_preserve_sample_bytes(tmp_path, writer, dtype, status):
    dtype = np.dtype(dtype)
    tbytes = 8*dtype.itemsize
    file_fields = (3, 1, 8, dtype.itemsize, tbytes, 28+tbytes, 0, status, 1)
    header = varian.fileheader2dic(file_fields)
    modes = [0x801, 0x1020, 0x2400]
    headers = []
    for index, mode in enumerate(modes, 1):
        block = varian.make_blockheader(header, index)
        block.update({name: int(bool(mode & mask)) for name, mask in MASKS.items()})
        block['mode'] = 0
        headers.append(block)
    header['blockheader'] = headers
    values = np.arange(12).reshape(3, 4)
    data = (values-3+1j*(2*values+1)).astype('complex128')
    path = tmp_path/'modes.fid'
    writer(path, header, data, repack=True)
    content = path.read_bytes()
    assert struct.unpack('>6ihhi', content[:32]) == file_fields
    for block, mode in enumerate(modes):
        offset = 32+block*(28+tbytes)
        fields = struct.unpack('>4hi4f', content[offset:offset+28])
        assert fields[2:4] == (block+1, mode)
        samples = np.frombuffer(content[offset+28:offset+28+tbytes], dtype=dtype)
        np.testing.assert_array_equal(samples[::2], data[block].real)
        np.testing.assert_array_equal(samples[1::2], data[block].imag)
    parsed, result = varian.read_fid(path, shape=data.shape, read_blockhead=True)
    np.testing.assert_array_equal(result, data)
    for block, mode in zip(parsed['blockheader'], modes):
        assert {name: block[name] for name in MASKS} == {name: int(bool(mode & mask)) for name, mask in MASKS.items()}
