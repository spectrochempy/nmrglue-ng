from enum import IntEnum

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
        FLAGS=np.array([True, False]), ZERO_DIM=np.array(8),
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
    assert restored["acqus"]["FLAGS"][0] is True
    assert restored["acqus"]["FLAGS"][1] is False
    assert restored["acqus"]["ZERO_DIM"] == 8
    np.testing.assert_array_equal(restored_data, data)


@pytest.mark.parametrize("value", [object(), np.array([[1, 2]]), np.empty((0, 2)),
                                   [np.complex64(1j)], np.float32(np.nan),
                                   np.array([np.nan], dtype="float32"), ("a\nb",),
                                   np.datetime64("2027-01-02", "ns"),
                                   np.timedelta64(5, "ns"), np.array([5], dtype="m8[ns]")])
def test_bruker_rejects_unrepresentable_parameters(tmp_path, value):
    dic = {"_coreheader": [], "_comments": [], "BAD": value}
    with pytest.raises(TypeError, match="BAD"):
        bruker.write_jcamp(dic, tmp_path / "acqus")


def test_jcamp_array_uses_angle_brackets_for_boolean_text(tmp_path):
    dic = {"_coreheader": [], "_comments": [], "TEXT": ["yes", "no", True, False]}
    filename = tmp_path / "acqus"
    bruker.write_jcamp(dic, filename)

    assert "<yes> <no> yes no" in filename.read_text()
    assert bruker.read_jcamp(filename)["TEXT"] == ["yes", "no", True, False]


def test_jcamp_refuses_lossy_extended_precision(tmp_path):
    value = np.nextafter(np.longdouble(1), np.longdouble(2))
    if value == float(value):
        pytest.skip("platform longdouble has no additional precision")
    dic = {"_coreheader": [], "_comments": [], "PRECISE": value}
    with pytest.raises(TypeError, match="PRECISE"):
        bruker.write_jcamp(dic, tmp_path / "acqus")


@pytest.mark.parametrize("value", [("",), np.array([""])])
def test_bruker_empty_array_text_is_representable(tmp_path, value):
    dic = {"_coreheader": [], "_comments": [], "TEXT": value}
    filename = tmp_path / "acqus"
    bruker.write_jcamp(dic, filename)
    assert bruker.read_jcamp(filename)["TEXT"] == [""]


def test_bruker_validates_values_before_overwriting(tmp_path):
    destination = tmp_path / "acqus"
    original = b"##TITLE= original\n##$A= 12\n##END=\n"
    destination.write_bytes(original)
    nested = np.empty((), dtype=object)
    nested[()] = [1, 2]
    for unsupported in ([object()], nested):
        dic = {"_coreheader": [], "_comments": [], "A": 42, "Z": unsupported}
        with pytest.raises(TypeError, match="Z"):
            bruker.write_jcamp(dic, destination, overwrite=True)
        assert destination.read_bytes() == original


def test_jcamp_encoding_error_does_not_overwrite_existing_file(tmp_path):
    destination = tmp_path / "acqus"
    original = b"##TITLE= original\n##END=\n"
    destination.write_bytes(original)
    dic = {"_coreheader": [], "_comments": [], "K": np.array([chr(0xdcff)])}

    with pytest.raises(UnicodeEncodeError):
        bruker.write_jcamp(dic, destination, overwrite=True)

    assert destination.read_bytes() == original


def test_jcamp_rejects_ambiguous_multiline_numpy_scalar(tmp_path):
    dic = {"_coreheader": [], "_comments": [], "K": np.array("a>b\nc")}

    with pytest.raises(TypeError, match="K"):
        bruker.write_jcamp(dic, tmp_path / "acqus")


@pytest.mark.parametrize("value", [(float("nan"),), np.array([float("nan")], dtype=object),
                                   np.array(float("nan"), dtype=object)])
def test_jcamp_new_sequence_types_reject_native_nan(tmp_path, value):
    dic = {"_coreheader": [], "_comments": [], "K": value}

    with pytest.raises(TypeError, match="K"):
        bruker.write_jcamp(dic, tmp_path / "acqus")


def test_jcamp_new_sequences_serialize_numeric_subclasses(tmp_path):
    class Mode(IntEnum):
        REAL = 0

    dic = {"_coreheader": [], "_comments": [], "VALUES": (Mode.REAL, 4)}
    filename = tmp_path / "acqus"
    bruker.write_jcamp(dic, filename)

    assert bruker.read_jcamp(filename)["VALUES"] == [0, 4]


@pytest.mark.parametrize("sequence", [list, tuple, np.array])
def test_jcamp_roundtrips_array_strings_with_spaces(tmp_path, sequence):
    filename = tmp_path / "acqus"
    labels = ["first peak", "13C->1H", "a<b", "a>", "yes"]
    parameters = {"_coreheader": [], "_comments": [], "LABELS": sequence(labels)}
    bruker.write_jcamp(parameters, filename)
    assert bruker.read_jcamp(filename)["LABELS"] == labels


def test_parenthesized_parameter_label_is_not_an_array(tmp_path):
    filename = tmp_path / "acqus"
    filename.write_text("##$LABEL= (<a..b>, 1)\n##END=\n")
    assert bruker.read_jcamp(filename)["LABEL"] == "<a..b>, 1"
