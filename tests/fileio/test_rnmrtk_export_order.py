from copy import deepcopy
from itertools import permutations

import numpy as np
import pytest

import nmrglue as ng


_ORDERS = [(ndim, None) for ndim in range(1, 5)] + [
    (ndim, order) for ndim in range(1, 5) for order in permutations(range(ndim))]


@pytest.mark.parametrize('ndim, order', _ORDERS)
@pytest.mark.parametrize('profile', ['real', 'direct', 'indirect', 'mixed'])
@pytest.mark.parametrize('converter', [False, True])
def test_export_order_preserves_array_axes(tmp_path, ndim, order, profile, converter):
    udic = ng.fileiobase.create_blank_udic(ndim)
    for axis in range(ndim):
        complex_axis = {'real': False, 'direct': axis == ndim - 1,
                        'indirect': axis != ndim - 1, 'mixed': axis % 2 == 0}[profile]
        obs = [400., 100., 50., 200.][axis]
        ppm = [4.5, 50., 20., -3.][axis]
        udic[axis].update(size=5 if axis == ndim - 1 else 2 * (axis + 2),
                          complex=complex_axis, obs=obs, car=ppm * obs,
                          sw=[8000., 6000., 2000., 4000.][axis],
                          freq=axis % 2 == 0, time=axis % 2 != 0, encoding='states')
    before = deepcopy(udic)
    shape = tuple(udic[a]['size'] for a in range(ndim))
    data = np.arange(np.prod(shape), dtype=np.float32).reshape(shape)
    if udic[ndim - 1]['complex']:
        data = (data - 2j * (data + .25)).astype(np.complex64)
    if converter:
        conversion = ng.convert.converter()
        conversion.from_universal(udic, data)
        dic, output = conversion.to_rnmrtk(dim_order=order)
    else:
        dic, output = ng.rnmrtk.create_dic(udic, dim_order=order), data
    assert udic == before
    np.testing.assert_array_equal(output, data)
    numbering = list(range(ndim)) if order is None else list(order)
    labels = [('T' if udic[a]['time'] else 'F') + str(numbering.index(a) + 1)
              for a in range(ndim)]
    raw_shape = list(shape)
    if udic[ndim - 1]['complex']:
        raw_shape[-1] *= 2
    assert dic['layout'] == (raw_shape, labels)
    assert dic['sf'] == [udic[a]['obs'] for a in numbering]
    assert dic['nptype'] == ['C' if udic[a]['complex'] else 'R' for a in numbering]
    assert dic['npts'] == [udic[a]['size'] // (2 if a != ndim - 1 and udic[a]['complex'] else 1)
                           for a in numbering]
    path = tmp_path / 'export.sec'
    ng.rnmrtk.write(str(path), dic, output)
    raw = output.view(np.float32) if np.iscomplexobj(output) else output
    assert path.read_bytes() == raw.astype(dic['format']).tobytes()
    readers = (ng.rnmrtk.read,) if ndim == 1 else (ng.rnmrtk.read, ng.rnmrtk.read_lowmem)
    for reader in readers:
        parsed, values = reader(str(path))
        np.testing.assert_array_equal(values[...], data)
        slices = (slice(None, None, 2),) * ndim
        np.testing.assert_array_equal(values[slices], data[slices])
        guessed = ng.rnmrtk.guess_udic(parsed, values)
        for axis in range(ndim):
            for key in ['obs', 'car', 'sw', 'size', 'complex', 'time', 'freq', 'encoding']:
                assert guessed[axis][key] == udic[axis][key]
            assert guessed[axis]['label'] == labels[axis]
            u = udic[axis]
            ppm = (u['car'] + u['sw'] / 2 - np.arange(shape[axis]) * u['sw'] / shape[axis]) / u['obs']
            np.testing.assert_allclose(ng.rnmrtk.make_uc(parsed, values, axis).ppm_scale(), ppm,
                                       rtol=0, atol=1e-12)


@pytest.mark.parametrize("order", [(0, 0), (1, 1), (0,), (0, 1, 2), (-1, 0), (0, 2)])
@pytest.mark.parametrize("converter", [False, True])
def test_invalid_export_order_is_rejected(order, converter):
    udic = ng.fileiobase.create_blank_udic(2)
    for axis in range(2):
        udic[axis].update(size=2, complex=False)
    if converter:
        conversion = ng.convert.converter()
        conversion.from_universal(udic, np.zeros((2, 2), np.float32))
        call = conversion.to_rnmrtk
    else:
        call = lambda **kwargs: ng.rnmrtk.create_dic(udic, **kwargs)
    with pytest.raises(ValueError, match="dim_order must be a permutation"):
        call(dim_order=order)
