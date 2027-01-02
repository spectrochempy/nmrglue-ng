"""Autonomous raw-word contracts, independent of vendor acquisition semantics.

Binary fixtures use struct, explicit shapes and interleaved real/imaginary
words. Directory inference cases use exactly 1024 bytes per trace, the
alignment documented in bruker.guess_shape's acquisition-manual reference.
These fixtures do not qualify quadrature or pulse-program interpretation.
"""

import builtins
import itertools
import os
import struct

import numpy as np
import pytest

from nmrglue.fileio import bruker


SHAPES = [(7,), (3, 7), (2, 3, 7), (2, 3, 4, 7)]


def _samples(shape, cplex, isfloat):
    values = np.arange(np.prod(shape)).reshape(shape) - 17
    if isfloat:
        values = values / 8
    return values + 1j * (3 * values + .5) if cplex and isfloat else (
        values + 1j * (3 * values + 1) if cplex else values)


def _raw_bytes(data, big, isfloat):
    values = []
    for value in data.flat:
        values.append(float(value.real) if isfloat else int(value.real))
        if np.iscomplexobj(data):
            values.append(float(value.imag) if isfloat else int(value.imag))
    return struct.pack(('>' if big else '<') + ('d' if isfloat else 'i') * len(values), *values)


@pytest.mark.parametrize('shape', SHAPES)
@pytest.mark.parametrize('big,isfloat,cplex', list(itertools.product([False, True], repeat=3)))
def test_binary_readers_partial_reads_and_axes(tmp_path, shape, big, isfloat, cplex):
    expected = _samples(shape, cplex, isfloat)
    raw = _raw_bytes(expected, big, isfloat)
    path = tmp_path / 'input'
    path.write_bytes(raw)
    metadata, result = bruker.read_binary(path, shape, cplex, big, isfloat)
    assert metadata == {'FILE_SIZE': len(raw)}
    np.testing.assert_array_equal(result, expected)
    metadata, lazy = bruker.read_binary_lowmem(path, shape, cplex, big, isfloat)
    assert metadata == {'FILE_SIZE': len(raw)}
    assert lazy.shape == shape
    assert lazy.dtype == np.dtype('complex128' if cplex else 'float64' if isfloat else 'int32')
    np.testing.assert_array_equal(lazy[:], expected)
    slices = tuple(slice(None, None, -1) for _ in shape[:-1]) + (slice(1, None, 2),)
    np.testing.assert_array_equal(lazy[slices], expected[slices])
    np.testing.assert_array_equal(lazy[(0,) * len(shape)], expected[(0,) * len(shape)])
    np.testing.assert_array_equal(lazy[..., :0], expected[..., :0])
    axes = tuple(reversed(range(len(shape))))
    np.testing.assert_array_equal(lazy.transpose(*axes)[:], expected.transpose(axes))
    np.testing.assert_array_equal(lazy.swapaxes(0, -1)[:], expected.swapaxes(0, -1))
    assert path.read_bytes() == raw


@pytest.mark.parametrize('shape', SHAPES)
@pytest.mark.parametrize('big,isfloat,cplex', list(itertools.product([False, True], repeat=3)))
@pytest.mark.parametrize('kind', ['array', 'list', 'lowmem'])
def test_binary_writers_match_independent_words(tmp_path, shape, big, isfloat, cplex, kind):
    expected = _samples(shape, cplex, isfloat)
    raw = _raw_bytes(expected, big, isfloat)
    source = tmp_path / 'source'
    source.write_bytes(raw)
    _, lazy = bruker.read_binary_lowmem(source, shape, cplex, big, isfloat)
    output = tmp_path / 'output'
    writer = bruker.write_binary_lowmem if kind == 'lowmem' else bruker.write_binary
    argument = lazy if kind == 'lowmem' else expected.tolist() if kind == 'list' else expected
    writer(output, {}, argument, big=big, isfloat=isfloat)
    assert output.read_bytes() == raw
    _, result = bruker.read_binary(output, shape, cplex, big, isfloat)
    np.testing.assert_array_equal(result, expected)
    with pytest.raises(OSError):
        writer(output, {}, argument, big=big, isfloat=isfloat)
    assert output.read_bytes() == raw
    writer(output, {}, argument, overwrite=True, big=big, isfloat=isfloat)
    assert output.read_bytes() == raw
    assert source.read_bytes() == raw


@pytest.mark.parametrize('ndim', [1, 2])
@pytest.mark.parametrize('big,isfloat,cplex', list(itertools.product([False, True], repeat=3)))
@pytest.mark.parametrize('lowmem', [False, True])
def test_directory_inference_and_writers(tmp_path, ndim, big, isfloat, cplex, lowmem):
    words = 128 if isfloat else 256
    points = words // 2 if cplex else words
    shape = (points,) if ndim == 1 else (3, points)
    expected = _samples(shape, cplex, isfloat)
    raw = _raw_bytes(expected, big, isfloat)
    source = tmp_path / 'source'
    source.mkdir()
    name = 'fid' if ndim == 1 else 'ser'
    (source / name).write_bytes(raw)
    acqus = (f'##TITLE= synthetic raw contract\n##$TD= {words}\n'
             f'##$AQ_mod= {3 if cplex else 0}\n##$BYTORDA= {int(big)}\n'
             f'##$DTYPA= {2 if isfloat else 0}\n##$PARMODE= {ndim-1}\n##END=\n')
    (source / 'acqus').write_text(acqus)
    if ndim == 2:
        (source / 'acqu2s').write_text('##TITLE= synthetic indirect\n##$TD= 3\n##END=\n')
    reader = bruker.read_lowmem if lowmem else bruker.read
    writer = bruker.write_lowmem if lowmem else bruker.write
    header, result = reader(str(source), read_pulseprogram=False, read_procs=False)
    np.testing.assert_array_equal(result[:] if lowmem else result, expected)
    assert header['FILE_SIZE'] == len(raw)
    assert header['acqus']['BYTORDA'] == int(big)
    assert header['acqus']['DTYPA'] == (2 if isfloat else 0)
    output = tmp_path / 'output'
    writer(str(output), header, result, write_prog=False)
    assert (output / name).read_bytes() == raw
    assert bruker.read_jcamp(output / 'acqus') == header['acqus']
    _, reopened = reader(str(output), read_pulseprogram=False, read_procs=False)
    np.testing.assert_array_equal(reopened[:] if lowmem else reopened, expected)
    assert (source / name).read_bytes() == raw
    assert (source / 'acqus').read_text() == acqus


@pytest.mark.parametrize('lowmem', [False, True])
def test_explicit_binary_without_metadata_and_from_pdata(tmp_path, lowmem):
    expected = np.array([[1., -3., .25], [2., .5, -8.]])
    path = tmp_path / 'custom'
    raw = _raw_bytes(expected, False, True)
    path.write_bytes(raw)
    reader = bruker.read_lowmem if lowmem else bruker.read
    header, result = reader(str(tmp_path), bin_file='custom', shape=(2, 3),
                            cplex=False, big=False, isfloat=True, read_acqus=False,
                            read_procs=False, read_pulseprogram=False)
    assert header == {'FILE_SIZE': len(raw)}
    np.testing.assert_array_equal(result[:] if lowmem else result, expected)
    path.rename(tmp_path / 'ser')
    pdata = tmp_path / 'pdata' / '1'
    pdata.mkdir(parents=True)
    _, result = reader(str(pdata), shape=(2, 3), cplex=False, big=False,
                       isfloat=True, read_acqus=False, read_procs=False,
                       read_pulseprogram=False)
    np.testing.assert_array_equal(result[:] if lowmem else result, expected)


@pytest.mark.parametrize('reader', [bruker.read, bruker.read_lowmem])
def test_missing_directories_and_binary_files(tmp_path, reader):
    with pytest.raises(OSError, match='does not exist'):
        reader(str(tmp_path / 'absent'))
    empty = tmp_path / 'experiment' / 'pdata' / '1'
    empty.mkdir(parents=True)
    with pytest.raises(OSError, match='No Bruker binary'):
        reader(str(empty), read_procs=False)


@pytest.mark.parametrize('cplex', [False, True])
def test_declared_shape_mismatch_and_lazy_size_guard(tmp_path, cplex):
    expected = _samples((3, 7), cplex, False)
    path = tmp_path / 'input'
    path.write_bytes(_raw_bytes(expected, True, False))
    with pytest.warns(UserWarning, match='cannot be shaped'):
        _, flat = bruker.read_binary(path, (2, 7), cplex, recover_shape=False)
    np.testing.assert_array_equal(flat, expected.ravel())
    with pytest.warns(UserWarning, match='partially acquired'):
        _, recovered = bruker.read_binary(path, (2, 2, 7), cplex, estimated_dims=3)
    np.testing.assert_array_equal(recovered, expected)
    with pytest.warns(UserWarning, match='consistent 2D'):
        _, flat = bruker.read_binary(path, (2, 8), cplex)
    np.testing.assert_array_equal(flat, expected.ravel())
    with pytest.raises(ValueError, match='shape does not agree'):
        bruker.read_binary_lowmem(path, (2, 7), cplex)


@pytest.mark.parametrize('path_form', ['absolute', 'trailing_slash', 'relative', 'cwd'])
def test_read_pdata_finds_acqus_for_equivalent_paths(tmp_path, monkeypatch, path_form):
    experiment = tmp_path / 'exp'
    processing = experiment / 'pdata' / '1'
    processing.mkdir(parents=True)
    (experiment / 'acqus').write_text('##$SFO1= 400.25\n##END=\n')
    (processing / '1r').write_bytes(struct.pack('<2i', 11, -7))
    monkeypatch.chdir(processing if path_form == 'cwd' else tmp_path)
    processed_path = {'absolute': processing, 'trailing_slash': str(processing) + '/',
                      'relative': 'exp/pdata/1', 'cwd': '.'}[path_form]

    metadata, data = bruker.read_pdata(processed_path, read_procs=False,
                                      shape=(2,), submatrix_shape=(2,),
                                      scale_data=False)

    assert metadata['acqus']['SFO1'] == 400.25
    np.testing.assert_array_equal(data, [11, -7])


def _make_directory_symlink(link, target):
    try:
        link.symlink_to(target, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("directory symlinks are unavailable")


@pytest.mark.skipif(os.name != "posix", reason="requires POSIX symlink/.. path semantics")
@pytest.mark.parametrize("linked_processing", [False, True])
def test_read_pdata_symlink_parent_selects_matching_acqus(
        tmp_path, monkeypatch, linked_processing):
    actual = tmp_path / "actual"
    (actual / "nested").mkdir(parents=True)
    experiment = actual / "exp"
    processed = experiment / "pdata" / "1"
    if linked_processing:
        storage = tmp_path / "other" / "pdata" / "1"
        storage.mkdir(parents=True)
        (storage.parent.parent / "acqus").write_text("##$SFO1= 800\n##END=\n")
        processed.parent.mkdir(parents=True)
        _make_directory_symlink(processed, storage)
    else:
        processed.mkdir(parents=True)
    (processed / "1r").write_bytes(struct.pack("<2i", 11, -7))
    (experiment / "acqus").write_text("##$SFO1= 400.25\n##END=\n")
    decoy = tmp_path / "exp"
    (decoy / "pdata" / "1").mkdir(parents=True)
    (decoy / "acqus").write_text("##$SFO1= 900\n##END=\n")
    _make_directory_symlink(tmp_path / "link", actual / "nested")
    monkeypatch.chdir(tmp_path)

    metadata, data = bruker.read_pdata("link/../exp/pdata/1", read_procs=False,
                                      shape=(2,), submatrix_shape=(2,),
                                      scale_data=False)

    assert metadata["acqus"]["SFO1"] == 400.25
    np.testing.assert_array_equal(data, [11, -7])


def test_read_pdata_preserves_acqus_next_to_symlinked_processing(tmp_path):
    experiment = tmp_path / "exp"
    pdata = experiment / "pdata"
    pdata.mkdir(parents=True)
    storage = tmp_path / "storage"
    storage.mkdir()
    (experiment / "acqus").write_text("##$SFO1= 400.25\n##END=\n")
    (storage / "1r").write_bytes(struct.pack("<2i", 11, -7))
    processed = pdata / "1"
    _make_directory_symlink(processed, storage)

    metadata, data = bruker.read_pdata(processed, read_procs=False,
                                      shape=(2,), submatrix_shape=(2,),
                                      scale_data=False)

    assert metadata["acqus"]["SFO1"] == 400.25
    np.testing.assert_array_equal(data, [11, -7])


@pytest.mark.parametrize('reader', [bruker.read, bruker.read_lowmem])
def test_read_raw_with_empty_pdata(tmp_path, reader):
    (tmp_path / 'pdata').mkdir()
    (tmp_path / 'fid').write_bytes(struct.pack('<2i', 11, -7))

    metadata, data = reader(tmp_path, shape=(2,), cplex=False,
                            read_acqus=False, read_pulseprogram=False)

    assert 'procs' not in metadata
    np.testing.assert_array_equal(data[:], [11, -7])


@pytest.mark.parametrize('reader', [bruker.read, bruker.read_lowmem])
@pytest.mark.parametrize('pulseprogram', [None, b'lo malformed\n', b'\xff'])
def test_read_raw_with_unavailable_pulseprogram(tmp_path, monkeypatch, reader, pulseprogram):
    (tmp_path / 'fid').write_bytes(struct.pack('<2i', 11, -7))
    if pulseprogram is not None:
        (tmp_path / 'pulseprogram').write_bytes(pulseprogram)

    if pulseprogram == b'\xff':
        def open_with_ascii(path, mode='r', *args, **kwargs):
            if 'b' not in mode:
                kwargs.setdefault('encoding', 'ascii')
            return builtins.open(path, mode, *args, **kwargs)

        monkeypatch.setattr(bruker, 'open', open_with_ascii, raising=False)

    with pytest.warns(UserWarning, match='Error reading the pulse program'):
        metadata, data = reader(tmp_path, shape=(2,), cplex=False,
                                read_acqus=False, read_procs=False)

    assert 'pprog' not in metadata
    np.testing.assert_array_equal(data[:], [11, -7])


def test_bruker_list_readers_ignore_empty_lines(tmp_path):
    (tmp_path / "vdlist").write_text("1e-3s\n\n 2 ms \n3u\n5ns\n6\n")
    (tmp_path / "nuslist").write_text("0 1\n\n  2 3 \n")

    assert bruker.read_vdlist(tmp_path) == pytest.approx([.001, .002, 3e-6, 5e-9, 6])
    assert bruker.read_nuslist(tmp_path) == [(0, 1), (2, 3)]
