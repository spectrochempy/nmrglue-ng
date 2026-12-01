"""Scalar storage fixtures follow OpenVnmrJ data.h, commit 0f6b0a4664def0cdf2ee9eb37cb2df7369f38ca3."""

import struct

import numpy as np
import pytest

from nmrglue import interop


FORMATS = [(">i2", 0x11), (">i4", 0x15), (">f4", 0x19)]
PROFILES = [("states", 1), ("tppi", 1), ("series", 1), ("series", 2)]


def _fixture(path, profile, traces=1, dtype=">i4", status=0x15, headers=1):
    blocks, words = (2 if profile == "series" else 4), 6
    parameters = {"np": [words], "arraydim": [blocks]}
    if profile == "series":
        parameters["nf"] = [traces]
    else:
        parameters.update(ni=[2 if profile == "states" else 4],
                          phase=[1, 2] if profile == "states" else [3])
    text = "".join(
        f"{name} 1 1 1e9 -1e9 0 0 0 0 1 64\n"
        f"{len(values)} {' '.join(map(str, values))}\n0\n"
        for name, values in parameters.items()
    )
    if profile == "states":
        text += 'array 1 2 0 0 0 0 0 0 1 64\n1 "phase"\n0\n'
    (path / "procpar").write_text(text)
    dtype = np.dtype(dtype)
    samples = np.arange(blocks * traces * words).reshape(blocks * traces, words) - 13
    if dtype.kind == "f":
        samples = samples / 4
    samples = samples.astype(dtype)
    tbytes = words * dtype.itemsize
    bbytes = 28 * headers + traces * tbytes
    payload = struct.pack(">6i2hi", blocks, traces, words, dtype.itemsize, tbytes, bbytes, 3, status, headers)
    for block in range(blocks):
        payload += struct.pack(">4hi4f", 0, status, block + 1, 0, block + 3, .25, -.5, 0, 0)
        if headers == 2:
            payload += struct.pack(">4hi4f", 7, 0, 8, 9, 123, block + 1.25, -2.5, 0, 0)
        payload += samples[block * traces:(block + 1) * traces].tobytes()
    (path / "fid").write_bytes(payload)
    return samples


@pytest.mark.parametrize("profile,traces", PROFILES)
@pytest.mark.parametrize("dtype,status", FORMATS)
@pytest.mark.parametrize("headers", [1, 2])
def test_explicit_profiles_decode_scalar_rows_and_headers(tmp_path, profile, traces, dtype, status, headers):
    samples = _fixture(tmp_path, profile, traces, dtype, status, headers)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    result = interop.read_agilent_fid_storage(tmp_path, **{profile + "_only": True})
    np.testing.assert_array_equal(result.data, samples)
    assert result.data.dtype == np.dtype(dtype)
    assert result.domains == ("unknown", "unknown")
    assert result.axes[0].values is result.axes[1].values is None
    assert result.dimensions["traces_per_block"] == traces
    assert result.dimensions["blocks"] == len(samples) // traces
    assert result.applied_corrections == {}
    assert not result.data.flags.writeable
    assert result.metadata["procpar"]["np"]["values"] == ["6"]
    for block, header in enumerate(result.metadata["blockheader"]):
        assert header["index"] == block + 1
        assert header["ctcount"] == block + 3
        if headers == 2:
            assert header["hyperhead"]["lpval1"] == block + 1.25
        else:
            assert "hyperhead" not in header
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


@pytest.mark.parametrize("profile", ["states", "tppi", "series"])
@pytest.mark.parametrize("cut", [0, 1, 31])
def test_profiles_reject_truncated_binary_header(tmp_path, profile, cut):
    _fixture(tmp_path, profile)
    path = tmp_path / "fid"
    path.write_bytes(path.read_bytes()[:cut])
    with pytest.raises(ValueError, match="complete file header"):
        interop.read_agilent_fid_storage(tmp_path, **{profile + "_only": True})


@pytest.mark.parametrize("profile", ["states", "tppi", "series"])
@pytest.mark.parametrize("field,value", [("nblocks", 3), ("np", 8), ("ebytes", 2),
                                        ("tbytes", 1), ("bbytes", 1), ("nbheaders", 3)])
def test_profiles_reject_inconsistent_binary_geometry(tmp_path, profile, field, value):
    _fixture(tmp_path, profile)
    path = tmp_path / "fid"
    payload = bytearray(path.read_bytes())
    offset = {"nblocks": 0, "np": 8, "ebytes": 12, "tbytes": 16, "bbytes": 20, "nbheaders": 28}[field]
    struct.pack_into(">i", payload, offset, value)
    path.write_bytes(payload)
    message = "flat trace layout" if (profile, field) == ("series", "nblocks") else "block (dimensions|geometry)"
    with pytest.raises(ValueError, match=message):
        interop.read_agilent_fid_storage(tmp_path, **{profile + "_only": True})


@pytest.mark.parametrize("status", [0x05, 0x17, 0x35])
def test_series_rejects_noncomplex_or_processed_status(tmp_path, status):
    _fixture(tmp_path, "series", status=status)
    with pytest.raises(ValueError, match="binary block dimensions"):
        interop.read_agilent_fid_storage(tmp_path, series_only=True)


def test_sampling_schedule_is_preserved_without_profile_and_rejected_for_series(tmp_path):
    _fixture(tmp_path, "series")
    (tmp_path / "sampling.sch").write_text("0\n3\n")
    result = interop.read_agilent_fid_storage(tmp_path)
    assert result.metadata["sampling_schedule_present"] is True
    with pytest.raises(ValueError, match="sampling schedule"):
        interop.read_agilent_fid_storage(tmp_path, series_only=True)


def test_only_one_storage_profile_can_be_selected(tmp_path):
    with pytest.raises(ValueError, match="only one"):
        interop.read_agilent_fid_storage(tmp_path, states_only=True, series_only=True)


@pytest.mark.parametrize("profile", ["states", "tppi", "series"])
@pytest.mark.parametrize("headers", [1, 2])
@pytest.mark.parametrize("extra", [-1, 1])
def test_profiles_reject_incomplete_or_extra_payload(tmp_path, profile, headers, extra):
    _fixture(tmp_path, profile, headers=headers)
    path = tmp_path / "fid"
    raw = path.read_bytes()
    path.write_bytes(raw[:-1] if extra < 0 else raw + b"\0")
    with pytest.raises(ValueError, match="block geometry"):
        interop.read_agilent_fid_storage(tmp_path, **{profile + "_only": True})
