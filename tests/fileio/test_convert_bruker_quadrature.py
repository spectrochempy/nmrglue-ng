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


@pytest.mark.parametrize("lowmem", [False, True])
def test_export_real_bruker_binary_preserves_signed_samples(tmp_path, lowmem):
    source = tmp_path / "source"
    source.mkdir()
    original = np.arange(512, dtype="<i4") - 260
    raw = original.astype("<i4").tobytes()
    (source / "fid").write_bytes(raw)
    (source / "acqus").write_text(
        "##TITLE= synthetic real acquisition\n"
        "##$AQ_mod= 0\n##$TD= 512\n##$BYTORDA= 0\n##$DTYPA= 0\n##END=\n"
    )
    read = bruker.read_lowmem if lowmem else bruker.read
    dic, acquired = read(source, read_pulseprogram=False)
    udic = fileiobase.create_blank_udic(1)
    udic[0].update(size=512, complex=False, time=True, freq=False)
    converter = convert.converter()
    converter.from_bruker(dic, acquired, udic=udic)

    with pytest.warns(UserWarning, match="Incompatible dtypes"):
        output_dic, output = converter.to_bruker()

    destination = tmp_path / "export"
    write = bruker.write_lowmem if lowmem else bruker.write
    write(destination, output_dic, output, write_prog=False)
    assert (destination / "fid").read_bytes() == raw
    _, restored = read(destination, read_pulseprogram=False)
    assert restored.shape == original.shape
    assert restored.dtype == original.dtype
    np.testing.assert_array_equal(restored[:], original)
