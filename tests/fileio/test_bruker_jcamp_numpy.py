import numpy as np
import pytest

from nmrglue.fileio import bruker, fileiobase


def test_bruker_parameters_accept_numpy_values(tmp_path):
    udic = fileiobase.create_blank_udic(1)
    udic[0].update(size=256, complex=False)
    dic = bruker.create_dic(udic)
    dic["acqus"].update(
        TD=np.int64(256), SW_h=np.float64(5000.5), FLOAT=np.float32(0.25),
        ACTIVE=np.bool_(True), VALUES=np.array([1.5, 2.5], dtype="float32"),
        MIXED=(np.int32(2), np.float16(0.5), "label"),
        FLAGS=np.array([True, False]),
    )
    data = np.arange(256, dtype="int32")

    bruker.write(tmp_path, dic, data, write_prog=False)
    restored, restored_data = bruker.read(tmp_path, read_pulseprogram=False)

    assert restored["acqus"]["TD"] == 256
    assert restored["acqus"]["SW_h"] == 5000.5
    assert restored["acqus"]["FLOAT"] == 0.25
    assert restored["acqus"]["ACTIVE"] is True
    assert restored["acqus"]["VALUES"] == [1.5, 2.5]
    assert restored["acqus"]["MIXED"] == [2, 0.5, "label"]
    assert restored["acqus"]["FLAGS"] == [True, False]
    np.testing.assert_array_equal(restored_data, data)


@pytest.mark.parametrize("value", [object(), np.array([[1, 2]]), [np.complex64(1j)]])
def test_bruker_rejects_unrepresentable_parameters(tmp_path, value):
    dic = {"_coreheader": [], "_comments": [], "BAD": value}
    with pytest.raises(TypeError, match="BAD"):
        bruker.write_jcamp(dic, tmp_path / "acqus")
