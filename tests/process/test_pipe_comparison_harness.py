from pathlib import Path
import runpy

import numpy as np
import pytest
import nmrglue as ng


@pytest.fixture
def helpers():
    path = Path(__file__).with_name("test_pipe_proc.py")
    return runpy.run_path(str(path))


@pytest.mark.parametrize(
    "glue,pipe",
    [([], []), (["a"], []), ([], ["b"]), (["a", "b"], ["c"]), (["a"], ["b", "c"])],
)
def test_empty_or_mismatched_comparisons_are_rejected_before_scripts(
    helpers, glue, pipe, tmp_path
):
    with pytest.raises(ValueError, match="nonempty.*same length"):
        helpers["_perform_test"](
            str(tmp_path / "missing.py"), "missing.com", glue, pipe
        )


@pytest.mark.parametrize("count", [0, -1])
def test_standard_comparison_requires_positive_count(helpers, count):
    with pytest.raises(ValueError, match="positive"):
        helpers["_standard_args"]("fsh", count)


def test_each_requested_pair_is_compared_and_removed(helpers, tmp_path, monkeypatch):
    script = tmp_path / "generate.py"
    script.write_text("pass\n")
    calls = []
    monkeypatch.setattr(
        helpers["subprocess"], "run", lambda args, check: calls.append((args, check))
    )
    udic = ng.fileiobase.create_blank_udic(1)
    udic[0].update(size=4, complex=False)
    dic = ng.pipe.create_dic(udic)
    glue_files = []
    pipe_files = []
    for index in range(2):
        data = np.array([1, 2, 3, 4], dtype="float32") * (index + 1)
        for target in [glue_files, pipe_files]:
            filename = str(
                tmp_path / (f"{index}.glue" if target is glue_files else f"{index}.dat")
            )
            ng.pipe.write(filename, dic, data, overwrite=True)
            target.append(filename)
    compared = []
    original = ng.misc.pair_similar

    def compare(*args, **kwargs):
        compared.append((args[1].copy(), args[3].copy()))
        return original(*args, **kwargs)

    monkeypatch.setattr(ng.misc, "pair_similar", compare)
    helpers["_perform_test"](str(script), "reference.com", glue_files, pipe_files)
    assert calls == [(["reference.com"], True)]
    assert len(compared) == 2
    for index, (actual, expected) in enumerate(compared):
        np.testing.assert_array_equal(actual, np.array([1, 2, 3, 4]) * (index + 1))
        np.testing.assert_array_equal(actual, expected)
    assert all(not Path(name).exists() for name in glue_files + pipe_files)


def test_development_noop_preserves_header_and_samples():
    header = ng.pipe.create_empty_dic()
    original_header = header.copy()
    data = np.array([[1 + 2j, 3 + 4j], [5 + 6j, 7 + 8j]])
    original = data.copy()
    returned_header, actual = ng.pipe_proc.dev(header, data)
    assert returned_header is header
    assert actual is data
    assert header == original_header
    np.testing.assert_array_equal(actual, original)
