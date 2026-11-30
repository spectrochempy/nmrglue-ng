"""Synthetic save-file contracts; no native Sparky session is qualified here.

The Sparky manual defines save files as annotations for an individual spectrum:
https://www.cgl.ucsf.edu/home/sparky/manual/files.html
UCSF bytes follow its documented header and big-endian float layout.
"""

from copy import deepcopy
import struct

import numpy as np
import pytest

from nmrglue.fileio import sparky


def _write_ucsf(path, offset=0):
    header = bytearray(436)
    header[:8] = b"UCSF NMR"
    header[10], header[11], header[13] = 2, 1, 2
    struct.pack_into(">i", header, 132, 460)
    for axis, size in enumerate((2, 3)):
        start = 180 + 128 * axis
        header[start:start + 2] = b"1H"
        struct.pack_into(">IIIfff", header, start + 8,
                         size, size, size, 500.0, 1000.0, 4.5)
    values = [offset + x / 4 for x in range(6)]
    payload = bytes(header) + struct.pack(">6f", *values)
    path.write_bytes(payload)
    return np.array(values, dtype=np.float32).reshape(2, 3), payload


def _save_text(name, spectrum, views=1):
    text = (f"<sparky save file>\n<version 3.115>\n<user>\n"
            f"owner name {name}\n<end user>\n<spectrum>\nname {name}\n"
            f"pathname {spectrum.name}\nabspathname {spectrum}\n")
    for i in range(views):
        text += (f"<view>\nname {name}-{i}\n"
                 "<params>\ncontour-levels 1 2\n<end params>\n"
                 "<params>\ncontour-levels -1 -2\n<end params>\n<end view>\n")
    return text + "<end spectrum>\n"


@pytest.mark.parametrize("path_mode", ["explicit", "relative", "absolute"])
def test_savefile_results_remain_independent_between_reads(tmp_path, path_mode):
    sources = []
    for name, offset, views in [("first", 0, 2), ("second", 10, 1)]:
        spectrum = tmp_path / f"{name}.ucsf"
        expected, binary = _write_ucsf(spectrum, offset)
        save = tmp_path / f"{name}.save"
        text = _save_text(name, spectrum, views)
        if path_mode == "relative":
            text = text.replace(f"abspathname {spectrum}\n", "")
        save.write_text(text)
        sources.append((save, spectrum, expected, binary, text))

    def read(index):
        save, spectrum, _, _, _ = sources[index]
        args = {"spectrum_file": str(spectrum)} if path_mode == "explicit" else {}
        return sparky.read_savefile(str(save), **args)

    first, first_data = read(0)
    snapshot = deepcopy(first)
    second, second_data = read(1)

    assert first == snapshot
    assert first["spectrum"]["name"] == "first"
    assert first["user"] == {"owner_name": "first"}
    assert second["spectrum"]["name"] == "second"
    assert second["user"] == {"owner_name": "second"}
    assert set(first["view"]) == {0, 1}
    assert set(second["view"]) == {0}
    assert first["view"][0]["params"] == [
        {"contour_levels": [1.0, 2.0]}, {"contour_levels": [-1.0, -2.0]}]
    for section in ("spectrum", "user", "view", "ornament"):
        assert first[section] is not second[section]
    again, again_data = read(0)
    assert again == snapshot
    assert second["spectrum"]["name"] == "second"
    for actual, source in zip((first_data, second_data, again_data),
                              (sources[0], sources[1], sources[0])):
        np.testing.assert_array_equal(actual, source[2])
    for save, spectrum, _, binary, text in sources:
        assert spectrum.read_bytes() == binary
        assert save.read_text() == text


@pytest.mark.parametrize("convert_charrefs", [True, False])
def test_save_parser_instances_own_their_initial_state(convert_charrefs):
    first = sparky.SparkySaveParser(convert_charrefs=convert_charrefs)
    second = sparky.SparkySaveParser(convert_charrefs=convert_charrefs)
    assert first.convert_charrefs is second.convert_charrefs is convert_charrefs
    for section in ("user", "spectrum", "view", "ornament"):
        a, b = getattr(first, section), getattr(second, section)
        assert a == b == {}
        assert a is not b
        a["sentinel"] = 1
        assert b == {}
    assert first.viewnum == second.viewnum == -1
    assert first.curtag is second.curtag is None
    assert first.curdict is second.curdict is None


@pytest.mark.parametrize("count", [1, 2, 3])
@pytest.mark.parametrize("labelled", [False, True])
@pytest.mark.parametrize("trailing", ["", "\n\n"])
def test_savefile_preserves_every_peak(tmp_path, count, labelled, trailing):
    spectrum = tmp_path / "peaks.ucsf"
    expected_data, binary = _write_ucsf(spectrum)
    save = tmp_path / "peaks.save"
    blocks, expected = [], {}
    for peak_id, height in [(17, 1.25), (23, -2.5), (41, 0.0)][:count]:
        block = (f"type peak\nid {peak_id}\nheight {height}\n"
                 "pos 8.25 123.5\nvolume 7\n")
        peak = {"type": "peak", "id": float(peak_id), "height": height,
                "pos": [8.25, 123.5], "volume": 7.0}
        if labelled:
            block += f"[\ntype label\ntext peak-{peak_id}\nxy 1,2 3,4\n]\n"
            peak.update(text=[f"peak-{peak_id}"], xy=[[1.0, 2.0], [3.0, 4.0]])
        blocks.append(block.rstrip("\n"))
        expected[peak_id] = peak
    ornaments = "\n".join(blocks) + trailing
    text = _save_text("peaks", spectrum).replace(
        "<end spectrum>", f"<ornament>\n{ornaments}<end ornament>\n<end spectrum>")
    save.write_text(text)

    dic, actual = sparky.read_savefile(str(save))

    assert dic["ornament"] == expected
    np.testing.assert_array_equal(actual, expected_data)
    assert save.read_text() == text
    assert spectrum.read_bytes() == binary


@pytest.mark.parametrize("ornaments", ["", "\n\n"])
def test_savefile_without_peaks_has_no_ornaments(tmp_path, ornaments):
    spectrum = tmp_path / "empty.ucsf"
    expected, binary = _write_ucsf(spectrum)
    save = tmp_path / "empty.save"
    text = _save_text("empty", spectrum).replace(
        "<end spectrum>", f"<ornament>{ornaments}<end ornament>\n<end spectrum>")
    save.write_text(text)

    dic, actual = sparky.read_savefile(str(save))

    assert dic["ornament"] == {}
    np.testing.assert_array_equal(actual, expected)
    assert save.read_text() == text
    assert spectrum.read_bytes() == binary


@pytest.mark.parametrize("user", ["absent", "empty", "populated"])
@pytest.mark.parametrize("views", [0, 1, 2])
@pytest.mark.parametrize("ornaments", [False, True])
def test_savefile_routes_each_section_independently(tmp_path, user, views, ornaments):
    spectrum = tmp_path / "sections.ucsf"
    expected, binary = _write_ucsf(spectrum)
    save = tmp_path / "sections.save"
    text = _save_text("sections", spectrum, views=0)
    if user == "absent":
        text = text.replace("<user>\nowner name sections\n<end user>\n", "")
    elif user == "empty":
        text = text.replace("owner name sections\n", "")
    sections = ""
    for i in range(views):
        sections += f"<view>\nzoom {i + 1} {i + 2}\n<end view>\n"
    if ornaments:
        sections += "<ornament>\ntype peak\nid 19\nheight -3.5\n<end ornament>\n"
    text = text.replace("<end spectrum>", sections + "<end spectrum>")
    save.write_text(text)

    dic, actual = sparky.read_savefile(str(save))

    assert dic["user"] == ({"owner_name": "sections"} if user == "populated" else {})
    assert dic["view"] == {i: {"zoom": [float(i + 1), float(i + 2)]}
                           for i in range(views)}
    assert dic["ornament"] == (
        {19: {"type": "peak", "id": 19.0, "height": -3.5}} if ornaments else {})
    assert dic["spectrum"]["name"] == "sections"
    np.testing.assert_array_equal(actual, expected)
    assert save.read_text() == text
    assert spectrum.read_bytes() == binary
