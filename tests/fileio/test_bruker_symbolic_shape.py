"""Shape inference resolves symbolic loops without consuming caller metadata."""

from copy import deepcopy

import pytest

from nmrglue.fileio import bruker


@pytest.mark.parametrize("legacy", [False, True])
@pytest.mark.parametrize("dtype,words", [(0, 256), (2, 128)])
@pytest.mark.parametrize("mode,complex_data", [(0, False), (1, True), (2, False), (3, True)])
def test_shape_reuses_symbolic_loop_with_updated_acquisition_size(legacy, dtype, words, mode, complex_data):
    metadata = {
        "acqus": {"TD": 8, "DTYPA": dtype, "AQ_mod": mode},
        "acqu2s": {"TD": 6}, "FILE_SIZE": 6 * 1024,
        "pprog": {"loop": ["td2"], "incr": [[1]]},
    }
    original = deepcopy(metadata)
    assert bruker.guess_shape(metadata, legacy_layout=legacy) == ((6, words), complex_data)
    assert metadata == original
    metadata["acqu2s"]["TD"] = 8
    metadata["FILE_SIZE"] = 8 * 1024
    updated = deepcopy(metadata)
    assert bruker.guess_shape(metadata, legacy_layout=legacy) == ((8, words), complex_data)
    assert metadata == updated
    assert bruker.guess_shape(deepcopy(updated), legacy_layout=legacy) == ((8, words), complex_data)


@pytest.mark.parametrize("loops,increments", [
    (["td2", "unresolved"], [[1], []]),
    ([2, "td2", "unresolved"], [[], [1], []]),
])
def test_shape_fallback_also_preserves_symbolic_loop_metadata(loops, increments):
    metadata = {"acqus": {"TD": 8, "DTYPA": 0, "AQ_mod": 3},
                "acqu2s": {"TD": 6}, "FILE_SIZE": 6 * 1024,
                "pprog": {"loop": loops, "incr": increments}}
    original = deepcopy(metadata)
    assert bruker.guess_shape(metadata) == ((6, 256), True)
    assert metadata == original


def test_shape_inference_keeps_symbolic_pulse_program_roundtrip(tmp_path):
    metadata = {"acqus": {"TD": 8, "DTYPA": 0, "AQ_mod": 3},
                "acqu2s": {"TD": 6}, "FILE_SIZE": 6 * 1024,
                "pprog": {"var": {}, "loop": ["td2"], "incr": [[1]],
                          "phase": [[]], "ph_extra": [[]]}}
    assert bruker.guess_shape(metadata) == ((6, 256), True)
    path = tmp_path / "pulseprogram"
    bruker.write_pprog(path, metadata["pprog"])
    assert "lo to 0 times td2" in path.read_text()
    assert bruker.read_pprog(path)["loop"] == ["td2"]
