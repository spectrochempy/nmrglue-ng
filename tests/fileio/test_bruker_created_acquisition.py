"""Generated real acquisition metadata must declare single-channel QF.

Bruker XWIN-NMR Acquisition Reference, H9775A3 (10 April 2002),
section 2.2/Table 2.1 (A-10) and AQ_mod (A-12): QF=0, QSIM=1,
QSEQ=2, DQD=3; QF is single-channel and QSIM simultaneous quadrature.
https://www2.chem.wisc.edu/~cic/nmr/Guides/Bruker_AVANCE_manuals/Acquisition%20Reference%20XwinNMR%20%28April%202002%29%20-%20acqref.pdf

Only aligned direct traces are used for file inference. Padding, pulse-program
interpretation and native multidimensional quadrature are separate contracts.
"""

from copy import deepcopy
import itertools
import struct

import numpy as np
import pytest

from nmrglue.fileio import bruker, fileiobase


@pytest.mark.parametrize('cplex', [False, True])
@pytest.mark.parametrize('direct,size,real_td,complex_td', [
    (True, 256, 256, 512), (True, 512, 512, 1024),
    (False, 3, 3, 3), (False, 8, 8, 8),
])
def test_created_axis_declares_qf_for_real_samples(cplex, direct, size, real_td, complex_td):
    axis = fileiobase.create_blank_udic(1)[0]
    axis.update(size=size, complex=cplex)
    before = deepcopy(axis)
    header = bruker.create_acqus_dic(axis, direct=direct)
    assert header['AQ_mod'] == (3 if cplex else 0)
    assert header['TD'] == (complex_td if cplex else real_td)
    assert axis == before


AXIS_MODES = [modes for ndim in range(1, 5)
              for modes in itertools.product([False, True], repeat=ndim)]


@pytest.mark.parametrize('modes', AXIS_MODES)
def test_created_dictionary_maps_each_axis_without_mutating_udic(modes):
    ndim = len(modes)
    udic = fileiobase.create_blank_udic(ndim)
    shape = [2 * (axis + 1) for axis in range(ndim - 1)] + [256]
    for axis, mode in enumerate(modes):
        udic[axis].update(size=shape[axis], complex=mode)
    before = deepcopy(udic)
    header = bruker.create_dic(udic)
    for offset, axis in enumerate(reversed(range(ndim)), 1):
        key = 'acqus' if offset == 1 else f'acqu{offset}s'
        assert header[key]['AQ_mod'] == (3 if modes[axis] else 0)
        assert header[key]['TD'] == (512 if offset == 1 and modes[axis] else shape[axis])
    words = int(np.prod(shape)) * (2 if modes[-1] else 1)
    assert header['FILE_SIZE'] == 4 * words
    assert udic == before


@pytest.mark.parametrize('reader', [bruker.read, bruker.read_lowmem])
@pytest.mark.parametrize('writer', [bruker.write, bruker.write_lowmem])
@pytest.mark.parametrize('ndim', [1, 2])
@pytest.mark.parametrize('big,isfloat,cplex', list(itertools.product([False, True], repeat=3)))
def test_created_raw_directory_keeps_real_points_and_complex_controls(
        tmp_path, reader, writer, ndim, big, isfloat, cplex):
    shape = (256,) if ndim == 1 else (4, 256)
    udic = fileiobase.create_blank_udic(ndim)
    for axis, size in enumerate(shape):
        udic[axis]['size'] = size
    udic[ndim - 1]['complex'] = cplex
    header = bruker.create_dic(udic)
    values = np.arange(np.prod(shape)).reshape(shape) - 128
    if isfloat:
        values = values / 8
    data = values + 1j * (3 * values + 1) if cplex else values
    words = []
    for value in data.flat:
        words.append(float(value.real) if isfloat else int(value.real))
        if cplex:
            words.append(float(value.imag) if isfloat else int(value.imag))
    raw = struct.pack(('>' if big else '<') + ('d' if isfloat else 'i') * len(words), *words)
    header['acqus'].update(BYTORDA=int(big), DTYPA=2 if isfloat else 0)
    header['FILE_SIZE'] = len(raw)
    original = data.copy()
    data.setflags(write=False)
    first = tmp_path / 'first'
    writer(str(first), header, data, write_prog=False)
    name = 'fid' if ndim == 1 else 'ser'
    assert (first / name).read_bytes() == raw
    parsed, result = reader(str(first), read_pulseprogram=False, read_procs=False)
    assert result.shape == shape
    np.testing.assert_array_equal(result[:], data)
    assert result.dtype.kind == ('c' if cplex else 'f' if isfloat else 'i')
    assert result.dtype.itemsize == (16 if cplex else 8 if isfloat else 4)
    assert parsed['acqus']['AQ_mod'] == (3 if cplex else 0)
    second = tmp_path / 'second'
    writer(str(second), parsed, result, write_prog=False)
    assert (second / name).read_bytes() == raw
    _, reopened = reader(str(second), read_pulseprogram=False, read_procs=False)
    np.testing.assert_array_equal(reopened[:], data)
    np.testing.assert_array_equal(data, original)
