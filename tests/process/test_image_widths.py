import numpy as np
import pytest
import nmrglue as ng

KINDS = ['median', 'min', 'max', 'amin', 'amax', 'range', 'avg', 'dev']


def _reference(data, kind, shape):
    result = np.empty_like(data)
    for row, col in np.ndindex(data.shape):
        samples = [data[(row + i - shape[0] // 2) % data.shape[0],
                        (col + j - shape[1] // 2) % data.shape[1]]
                   for i in range(shape[0]) for j in range(shape[1])]
        channels = [np.real(samples)]
        if np.iscomplexobj(data):
            channels.append(np.imag(samples))
        values = []
        for channel in channels:
            ordered = sorted(channel)
            mean = sum(channel) / len(channel)
            values.append({'median': lambda: ordered[len(ordered)//2],
                           'min': lambda: ordered[0], 'max': lambda: ordered[-1],
                           'amin': lambda: min(channel, key=abs),
                           'amax': lambda: max(channel, key=abs),
                           'range': lambda: ordered[-1] - ordered[0],
                           'avg': lambda: mean,
                           'dev': lambda: (sum((x-mean)**2 for x in channel)/len(channel))**.5}[kind]())
        result[row, col] = values[0] if len(values)==1 else values[0] + 1j*values[1]
    return result


@pytest.mark.parametrize('kind', KINDS)
@pytest.mark.parametrize('dtype', ['float32','float64','complex64','complex128'])
@pytest.mark.parametrize('widths,shape', [({},(3,3)), ({'dx':0.,'dy':1.},(3,1)),
                                        ({'dx':2.,'dy':0.},(1,5)),
                                        ({'dx':.5,'dy':1.5},(4,2))])
def test_image_widths_define_discrete_neighborhood(kind,dtype,widths,shape):
    data = np.array([[1,-3,5,-7,11],[-13,17,-19,23,-29],[31,-37,41,-43,47]],dtype=dtype)
    if np.iscomplexobj(data):
        data.imag = data.real[::-1, ::-1]/2
    expected = _reference(data,kind,shape)
    header, actual = ng.pipe_proc.img(ng.pipe.create_empty_dic(),data,kind,**widths)
    assert actual.dtype == np.dtype(dtype)
    tol = 4e-6 if dtype in ['float32','complex64'] else 1e-12
    np.testing.assert_allclose(actual,expected,rtol=tol,atol=tol)
    assert header['FDMIN'] == pytest.approx(expected.real.min(),rel=tol)
    assert header['FDMAX'] == pytest.approx(expected.real.max(),rel=tol)
