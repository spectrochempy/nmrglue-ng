"""Synthetic conversion contracts, not general instrument/vendor equivalence.

The channel factors and indirect sign convention follow the documented
converter/udata_nd interface. Expected arrays use index parity and independent
real/imaginary arithmetic, rather than conversion helpers or round trips alone.
https://nmrglue.readthedocs.io/en/latest/reference/convert.html
"""

import copy
import datetime

import numpy as np
import pytest

from nmrglue.fileio import convert, fileiobase, pipe


class ArraySource(fileiobase.data_nd):
    """A slice-only backend exposing the same contract as low-memory readers."""
    def __init__(self, data, order=None):
        self.data = data
        self.fshape = data.shape
        self.order = tuple(range(data.ndim)) if order is None else order
        self.dtype = data.dtype
        self.__setdimandshape__()

    def __fgetitem__(self, slices):
        return self.data[slices].copy()

    def __fcopy__(self, order):
        return ArraySource(self.data, order)


def _input(ndim, complex_data=True):
    shape = (4, 6, 8)[-ndim:]
    values = np.arange(np.prod(shape), dtype=np.float64).reshape(shape)/8
    data = values + 1j*(10+2*values) if complex_data else values
    udic = fileiobase.create_blank_udic(ndim)
    for axis, size in enumerate(shape):
        udic[axis].update(size=size, complex=complex_data, time=complex_data,
                          freq=not complex_data, encoding='states', sw=800.+axis*200,
                          obs=400.-axis*100, car=1200.-axis*350,
                          label=['1H', '13C', '15N'][axis])
    return udic, data


def _convention(data, alternating=False, conjugate=False):
    parity = np.indices(data.shape)[:-1].sum(axis=0) % 2
    sign = 1-2*parity if alternating else np.ones(data.shape)
    imag_sign = -1 if conjugate else 1
    return sign*(data.real + 1j*imag_sign*data.imag) if np.iscomplexobj(data) else sign*data


SOURCES = ['universal', 'pipe', 'bruker', 'varian', 'rnmrtk', 'rnmrtk_agilent']
TARGETS = ['universal', 'pipe', 'bruker', 'varian', 'rnmrtk', 'rnmrtk_agilent']
DTYPES = {'universal': np.complex128, 'pipe': np.complex64, 'bruker': np.complex128,
          'varian': np.complex64, 'rnmrtk': np.complex64, 'rnmrtk_agilent': np.complex64}


@pytest.mark.parametrize('ndim', [1, 2, 3])
@pytest.mark.parametrize('source', SOURCES)
@pytest.mark.parametrize('target', TARGETS)
@pytest.mark.parametrize('lazy', [False, True])
def test_time_domain_conversion_channel_signs_dtype_and_slices(ndim, source, target, lazy):
    udic, canonical = _input(ndim)
    encoded = _convention(canonical, source in ('varian', 'rnmrtk_agilent'),
                           source in ('varian', 'rnmrtk_agilent'))
    before = encoded.copy()
    original_udic = copy.deepcopy(udic)
    values = ArraySource(encoded) if lazy else encoded
    conversion = convert.converter()
    name = source.replace('_agilent', '')
    if source == 'universal':
        conversion.from_universal(udic, values)
    else:
        kwargs = {'udic': udic}
        if source == 'rnmrtk_agilent':
            kwargs['agilent_compatible'] = True
        getattr(conversion, 'from_'+name)({}, values, **kwargs)
    kwargs = {'agilent_compatible': True} if target == 'rnmrtk_agilent' else {}
    _, output = getattr(conversion, 'to_'+target.replace('_agilent', ''))(**kwargs)
    expected = _convention(canonical, target in ('varian', 'rnmrtk_agilent'),
                            target in ('varian', 'rnmrtk_agilent')).astype(DTYPES[target])
    assert np.dtype(output.dtype) == expected.dtype
    assert output.shape == canonical.shape
    selections = [Ellipsis, (slice(1, None, 2),)*ndim, (slice(None, None, -1),)*ndim,
                  (0,)+(slice(None),)*(ndim-1), (slice(0, 0),)*ndim]
    for selection in selections:
        np.testing.assert_array_equal(output[selection], expected[selection])
    if lazy:
        order = tuple(reversed(range(ndim)))
        np.testing.assert_array_equal(output.transpose(order)[...], expected.transpose(order))
        np.testing.assert_array_equal(output.swapaxes(0, -1)[...], expected.swapaxes(0, -1))
    np.testing.assert_array_equal(encoded, before)
    assert udic == original_udic


@pytest.mark.parametrize('ndim', [1, 2, 3])
@pytest.mark.parametrize('lazy', [False, True])
def test_tppi_input_conjugates_without_indirect_sign_alternation(ndim, lazy):
    udic, data = _input(ndim)
    udic[0]['encoding'] = 'tppi'
    conversion = convert.converter()
    conversion.from_varian({}, ArraySource(data) if lazy else data, udic=udic)
    _, output = conversion.to_universal()
    np.testing.assert_array_equal(output[...], data.real-1j*data.imag)


@pytest.mark.parametrize('ndim', [1, 2, 3])
@pytest.mark.parametrize('source', ['universal', 'pipe', 'sparky'])
@pytest.mark.parametrize('target', ['universal', 'pipe', 'sparky'])
@pytest.mark.parametrize('lazy', [False, True])
def test_real_frequency_domain_conversion(ndim, source, target, lazy):
    udic, data = _input(ndim, False)
    values = ArraySource(data) if lazy else data
    conversion = convert.converter()
    if source == 'universal':
        conversion.from_universal(udic, values)
    else:
        getattr(conversion, 'from_'+source)({}, values, udic=udic)
    kwargs = {'datetimeobj': datetime.datetime(2020, 1, 2)} if target in ('pipe', 'sparky') else {}
    _, output = getattr(conversion, 'to_'+target)(**kwargs)
    expected = data if target == 'universal' else data.astype('float32')
    np.testing.assert_array_equal(output[...], expected)
    assert np.dtype(output.dtype) == expected.dtype
    np.testing.assert_array_equal(data, _input(ndim, False)[1])


@pytest.mark.parametrize('input_sign,output_sign', [(False, False), (True, False), (False, True), (True, True)])
@pytest.mark.parametrize('complex_data', [False, True])
def test_low_memory_channel_scaling_and_parity(input_sign, output_sign, complex_data):
    _, data = _input(3, complex_data)
    iproc, oproc = {'realfactor': 2.}, {'realfactor': -.5}
    if complex_data:
        iproc['imagfactor'], oproc['imagfactor'] = -3., .25
    if input_sign:
        iproc['alt_id_sign'] = True
    if output_sign:
        oproc['alt_id_sign'] = True
    expected = _convention(data, input_sign != output_sign)
    expected = -expected.real - .75j*expected.imag if complex_data else -expected
    dtype = 'complex64' if complex_data else 'float32'
    wrapped = convert.udata_nd(ArraySource(data), iproc, oproc, dtype, (0, 1, 2))
    for selection in [Ellipsis, (slice(1, None, 2), slice(None, None, -1), slice(2, 7, 2))]:
        np.testing.assert_array_equal(wrapped[selection], expected[selection].astype(dtype))


@pytest.mark.parametrize('ndim', [2, 3])
@pytest.mark.parametrize('source', ['pipe', 'rnmrtk', 'sparky'])
def test_inferred_native_metadata_matches_independent_spectral_parameters(ndim, source):
    from nmrglue.fileio import rnmrtk, sparky

    udic, data = _input(ndim, source != 'sparky')
    module = {'pipe': pipe, 'rnmrtk': rnmrtk, 'sparky': sparky}[source]
    header = module.create_dic(udic)
    conversion = convert.converter()
    getattr(conversion, 'from_'+source)(header, data)
    guessed, output = conversion.to_universal()
    np.testing.assert_array_equal(output, data)
    for axis in range(ndim):
        for key in ('size', 'sw', 'obs', 'car', 'complex', 'time', 'freq'):
            assert guessed[axis][key] == pytest.approx(udic[axis][key])


@pytest.mark.parametrize('complex_data', [False, True])
@pytest.mark.parametrize('lazy', [False, True])
def test_pipe_file_backend_preserves_delay_and_can_be_reused(tmp_path, complex_data, lazy):
    udic, data = _input(2, complex_data)
    data = data.astype('complex64' if complex_data else 'float32')
    header = pipe.create_dic(udic)
    header['FDDMXVAL'] = 12.5
    filename = tmp_path/'synthetic.fid'
    pipe.write(str(filename), header, data)
    original_file = filename.read_bytes()
    parsed, source = (pipe.read_lowmem if lazy else pipe.read)(str(filename))
    conversion = convert.converter()
    conversion.from_pipe(parsed, source)
    _, canonical = conversion.to_universal()
    np.testing.assert_array_equal(canonical[...], data)
    output_header, output = conversion.to_pipe()
    assert output_header['FDDMXVAL'] == 12.5
    np.testing.assert_array_equal(output[1::2, ::-2], data[1::2, ::-2])
    destination = tmp_path/'converted.fid'
    pipe.write(str(destination), output_header, np.asarray(output[...]))
    reread_header, reread = pipe.read(str(destination))
    assert reread_header['FDDMXVAL'] == 12.5
    np.testing.assert_array_equal(reread, data)
    conversion.from_universal(udic, data)
    clean_header, _ = conversion.to_pipe()
    assert clean_header['FDDMXVAL'] == 0.
    assert filename.read_bytes() == original_file


@pytest.mark.parametrize('ndim', [1, 2, 3])
def test_eager_channel_scaling_preserves_source(ndim):
    udic, data = _input(ndim)
    conversion = convert.converter()
    conversion.from_universal(udic, data)
    conversion._iproc = {'realfactor': 2., 'imagfactor': -.5}
    _, output = conversion.to_universal()
    np.testing.assert_array_equal(output, 2*data.real-.5j*data.imag)
    np.testing.assert_array_equal(data, _input(ndim)[1])


def test_default_conversion_timestamp_is_taken_at_call_time(monkeypatch):
    known = datetime.datetime(2030, 8, 24, 13, 42, 17)
    explicit = datetime.datetime(2001, 2, 3, 4, 5, 6)

    class Clock(datetime.datetime):
        @classmethod
        def now(cls):
            return known

    monkeypatch.setattr(datetime, "datetime", Clock)
    udic, data = _input(2, complex_data=False)
    converter = convert.converter()
    converter.from_universal(udic, data)

    assert pipe.dic2datetime(converter.to_pipe()[0]) == known
    assert converter.to_sparky()[0]["date"] == known.ctime()
    assert pipe.dic2datetime(converter.to_pipe(explicit)[0]) == explicit
    assert converter.to_sparky(explicit)[0]["date"] == explicit.ctime()
