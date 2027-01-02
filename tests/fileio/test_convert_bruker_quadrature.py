import numpy as np
import pytest

from nmrglue.fileio import bruker, convert, fileiobase


@pytest.mark.parametrize("complex_data", [False, True])
def test_bruker_conversion_stores_the_direct_quadrature(tmp_path, complex_data):
    udic = fileiobase.create_blank_udic(1)
    udic[0].update(size=512, complex=complex_data, time=True, freq=False)
    data = np.arange(512, dtype="float64") - 150
    if complex_data:
        data = data + 1j * (-data - 3)
    converter = convert.converter()
    converter.from_universal(udic, data)

    dic, converted = converter.to_bruker()
    assert dic["acqus"]["AQ_mod"] == (3 if complex_data else 0)
    assert converted.dtype == data.dtype
    np.testing.assert_array_equal(converted, data)

    bruker.write(tmp_path, dic, converted, write_prog=False)
    _, restored = bruker.read(tmp_path, read_pulseprogram=False)
    assert restored.shape == data.shape
    assert np.iscomplexobj(restored) == complex_data
    np.testing.assert_array_equal(restored, data)
