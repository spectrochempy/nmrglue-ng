"""Block delimiters follow JCAMP-DX label normalization, like other labels."""

import warnings

import numpy as np
import pytest

from nmrglue.fileio import jcampdx


TITLE_LABELS = ["TITLE", "title", "Title", "TI T LE", "ti_tle__", "tI/_t-le"]
SPECTRUM = """##{title}=Primary
##JCAMP-DX=5.0
##DATA TYPE=NMR SPECTRUM
##DATA CLASS=XYDATA
##.OBSERVE FREQUENCY=400
##.OBSERVE NUCLEUS=^1H
##XUNITS=HZ
##YUNITS=ARBITRARY UNITS
##FIRSTX=100
##LASTX=97
##XFACTOR=1
##YFACTOR=2
##NPOINTS=4
##XYDATA=(X++(Y..Y))
100 1 -2 3 -4
##END=
"""


@pytest.mark.parametrize("title", TITLE_LABELS)
@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_normalized_title_opens_a_spectrum(tmp_path, title, newline):
    path = tmp_path / "spectrum.jdx"
    raw = SPECTRUM.format(title=title).replace("\n", newline).encode("ascii")
    path.write_bytes(raw)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        blocks = jcampdx.read_blocks(path, _record_order=True)
        dic, data = jcampdx.read(path)
    assert len(blocks) == 1
    assert blocks[0]["TITLE"] == ["Primary"]
    assert blocks[0]["_parent"] is None
    assert blocks[0]["_records"][0] == "TITLE"
    assert dic["TITLE"] == ["Primary"]
    assert dic["NPOINTS"] == ["4"]
    assert dic[".OBSERVEFREQUENCY"] == ["400"]
    np.testing.assert_array_equal(data, [2, -4, 6, -8])
    np.testing.assert_array_equal(jcampdx.getdataarray(blocks[0]), [2, -4, 6, -8])
    assert path.read_bytes() == raw


@pytest.mark.parametrize("outer", TITLE_LABELS)
@pytest.mark.parametrize("inner", TITLE_LABELS)
def test_normalized_titles_preserve_nested_parentage(tmp_path, outer, inner):
    path = tmp_path / "nested.jdx"
    source = (f"##{outer}=Outer\n##DATA TYPE=LINK\n##BLOCKS=2\n"
              + SPECTRUM.format(title=inner)
              + f"##{inner}=Metadata\n##DATA TYPE=PARAMETERS\n##OWNER=Original\n##END=\n"
              + "##END=\n")
    path.write_text(source, encoding="ascii")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        blocks = jcampdx.read_blocks(path)
        dic, data = jcampdx.read(path)
    assert [b["TITLE"][0] for b in blocks] == ["Outer", "Primary", "Metadata"]
    assert [b["_parent"] for b in blocks] == [None, 0, 0]
    assert "XYDATA" not in blocks[0]
    assert "OWNER" not in blocks[1]
    assert blocks[2]["OWNER"] == ["Original"]
    assert dic["TITLE"] == ["Primary"]
    np.testing.assert_array_equal(data, [2, -4, 6, -8])
    assert path.read_text(encoding="ascii") == source


@pytest.mark.parametrize("label", ["TITLEEXTRA", "TITLE2", "TITLECOMMENT"])
def test_title_prefix_does_not_open_another_block(tmp_path, label):
    path = tmp_path / "prefix.jdx"
    source = SPECTRUM.format(title="TITLE").replace(
        "##DATA TYPE=", f"##{label}=Kept in the same block\n##DATA TYPE=", 1)
    path.write_text(source, encoding="ascii")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        blocks = jcampdx.read_blocks(path)
        dic, data = jcampdx.read(path)
    assert len(blocks) == 1
    assert blocks[0]["TITLE"] == ["Primary"]
    assert blocks[0][label] == ["Kept in the same block"]
    assert dic["TITLE"] == ["Primary"]
    np.testing.assert_array_equal(data, [2, -4, 6, -8])
