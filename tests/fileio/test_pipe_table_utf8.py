"""NMRPipe table reads must use the UTF-8 contract already used by writes."""

import builtins

import numpy as np
import pytest

from nmrglue.fileio import pipe


LABEL_NAMES = ['LABEL', 'étiquette', '測定']


def roundtrip(tmp_path, name, rows):
    names = ('INDEX', name, 'VOLUME')
    labels = ['α', 'écho', '雪'][:rows]
    comments = ['REMARK café δ 雪\n']
    formats = ['%d', '%s', '%.17e']
    text = 'VARS ' + ' '.join(names) + '\nFORMAT ' + ' '.join(formats) + '\n' + comments[0]
    text += ''.join(f'{i + 1} {label} {i / 8 - 0.5}\n' for i, label in enumerate(labels))
    source = tmp_path / 'source.tab'
    source.write_bytes(text.encode('utf-8'))
    before = source.read_bytes()
    actual_comments, actual_formats, data = pipe.read_table(source)
    assert actual_comments == comments
    assert actual_formats == formats
    assert data.dtype.names == names
    np.testing.assert_array_equal(data['INDEX'], np.arange(1, rows + 1))
    np.testing.assert_array_equal(data[name], [s.encode('utf-8') for s in labels])
    np.testing.assert_array_equal(data['VOLUME'], np.arange(rows) / 8 - 0.5)
    output = tmp_path / 'roundtrip.tab'
    pipe.write_table(output, actual_comments, actual_formats, data)
    again_comments, again_formats, again = pipe.read_table(output)
    assert again_comments == comments
    assert again_formats == formats
    np.testing.assert_array_equal(again, data)
    assert source.read_bytes() == before


@pytest.mark.parametrize('encoding', ['ascii', 'cp1252', 'latin-1'])
@pytest.mark.parametrize('name', LABEL_NAMES)
@pytest.mark.parametrize('rows', [1, 3])
def test_reading_matches_writer_under_non_utf8_locale(tmp_path, monkeypatch, encoding, name, rows):
    def locale_open(path, mode='r', *args, **kwargs):
        if 'b' not in mode and 'encoding' not in kwargs:
            kwargs['encoding'] = encoding
        return builtins.open(path, mode, *args, **kwargs)
    monkeypatch.setattr(pipe, 'open', locale_open, raising=False)
    roundtrip(tmp_path, name, rows)


@pytest.mark.parametrize('name', LABEL_NAMES)
@pytest.mark.parametrize('rows', [1, 3])
def test_real_default_locale_roundtrip(tmp_path, name, rows):
    roundtrip(tmp_path, name, rows)
