"""Autonomous checks for the numerical and output contracts of xpy3 examples."""
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType
from types import SimpleNamespace

import numpy as np
import pytest

EXAMPLES = Path(__file__).resolve().parents[2] / 'examples/topspin_python'


def load_example(name):
    spec = importlib.util.spec_from_file_location(name, EXAMPLES / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def example(monkeypatch, tmp_path):
    common = load_example('_common')
    monkeypatch.setitem(sys.modules, '_common', common)
    pdata = tmp_path / 'source/sample/1/pdata/1'
    pdata.mkdir(parents=True)
    procs = {'OFFSET': 10, 'SW_p': 800, 'SF': 100, 'SI': 4,
             'XDIM': 4, 'BYTORDP': 0, 'DTYPP': 0, 'NC_proc': 0, 'PPARMOD': 0}
    text = '##TITLE= Synthetic example\n##JCAMPDX= 5.00\n'
    text += ''.join('##${}= {}\n'.format(key, value) for key, value in procs.items())
    (pdata / 'procs').write_text(text + '##END=\n')
    (pdata.parent.parent / 'acqus').write_text(
        '##TITLE= Deliberately different acquisition axis\n##JCAMPDX= 5.00\n'
        '##$SW_h= 4000\n##$SW= 10\n##$SFO1= 400\n##$O1= 0\n'
        '##$NUC1= <1H>\n##$AQ_mod= 3\n##END=\n')
    np.array([0, 1, 3, 0], dtype='<i4').tofile(pdata / '1r')
    monkeypatch.setattr(common, 'current_dataset', lambda: (
        SimpleNamespace(getVersion=lambda: 'test'), pdata))
    provider = SimpleNamespace(getCurrentDatasetIdentifier=lambda: str(pdata))
    top = SimpleNamespace(getDataProvider=lambda: provider, getVersion=lambda: 'test')
    for name in ['bruker', 'bruker.api', 'bruker.api.topspin']:
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    sys.modules['bruker.api.topspin'].Topspin = lambda: top
    return common, pdata, tmp_path / 'reports'


def test_processed_axis_uses_procs_despite_acquisition_disagreement(example):
    common, pdata, output = example
    path, data, conversion = common.read_current_1d()
    assert path == pdata
    np.testing.assert_array_equal(data, [0, 1, 3, 0])
    np.testing.assert_allclose(conversion.ppm_scale(), [10, 8, 6, 4], atol=1e-12, rtol=0)


@pytest.mark.parametrize('values, area', [([0, 1, 3, 0], 8),
                                          ([0, -1, -3, 0], -8),
                                          ([2, 2, 2, 2], 8)])
@pytest.mark.parametrize('limits', [('4', '8'), ('8', '4')])
def test_integration_independent_half_open_bin_oracle(example, monkeypatch, values, area, limits):
    common, pdata, output = example
    np.asarray(values, dtype='<i4').tofile(pdata / '1r')
    script = load_example('integrate_current_1d')
    monkeypatch.setattr(sys, 'argv', ['integrate', '--output-dir', str(output),
                                    '--limits', *limits])
    script.main()
    result = json.loads((output / 'integral.json').read_text())
    assert result['signed_area_intensity_ppm'] == pytest.approx(area, abs=1e-12)
    assert result['index_window_half_open'] == [1, 3]
    assert result['selected_points'] == 2
    assert result['ppm_bin_width'] == pytest.approx(2, abs=1e-12)
    assert result['normalization'] == 'none'


@pytest.mark.parametrize('limits', [('0', '8'), ('8', '11'), ('nan', '8'),
                                    ('4', 'inf'), ('6', '6'), ('6', '6.01')])
def test_invalid_integration_window_does_not_publish_report(example, monkeypatch, limits):
    common, pdata, output = example
    script = load_example('integrate_current_1d')
    monkeypatch.setattr(sys, 'argv', ['integrate', '--output-dir', str(output),
                                    '--limits', *limits])
    with pytest.raises(ValueError):
        script.main()
    assert not output.exists()


@pytest.mark.parametrize('destination', ['experiment', 'pdata', 'descendant'])
def test_refuse_output_in_source_experiment(example, destination):
    common, pdata, output = example
    target = {'experiment': pdata.parent.parent, 'pdata': pdata,
              'descendant': pdata / 'reports'}[destination]
    before = (pdata / '1r').read_bytes()
    with pytest.raises(ValueError, match='outside the source experiment'):
        common.output_directory(target, pdata)
    assert (pdata / '1r').read_bytes() == before


def test_refuse_unprocessed_data(example):
    common, pdata, output = example
    (pdata / '1r').unlink()
    with pytest.raises(ValueError, match='processed 1D'):
        common.read_current_1d()


def test_refuse_extracted_or_invalid_axis(example):
    common, pdata, output = example
    original = (pdata / 'procs').read_text()
    for key, value, replacement in [('SI', '4', '8'), ('SF', '100', '0'),
                                     ('SW_p', '800', '-800')]:
        (pdata / 'procs').write_text(original.replace(
            '##${}= {}\n'.format(key, value), '##${}= {}\n'.format(key, replacement)))
        with pytest.raises(ValueError):
            common.read_current_1d()


def test_current_dataset_report(example, monkeypatch):
    common, pdata, output = example
    script = load_example('current_dataset')
    monkeypatch.setattr(sys, 'argv', ['info', '--output-dir', str(output)])
    script.main()
    result = json.loads((output / 'current_dataset.json').read_text())
    assert result['dataset'] == str(pdata)
    assert result['topspin_version'] == 'test'
    assert result['python_executable'] == sys.executable


@pytest.mark.parametrize('parameter', ['##$OFFSET= nan', '##$SF= inf',
                                      '##$STSR= 1', '##$STSI= 2'])
def test_refuse_nonfinite_or_extracted_axes(example, parameter):
    common, pdata, output = example
    text = (pdata / 'procs').read_text()
    key = parameter.split('=')[0]
    lines = [line for line in text.splitlines() if not line.startswith(key + '=')]
    text = '\n'.join(lines) + '\n'
    (pdata / 'procs').write_text(text.replace('##END=', parameter + '\n##END='))
    with pytest.raises(ValueError):
        common.read_current_1d()


@pytest.mark.parametrize('state', ['absent', 'inaccessible', 'valid'])
def test_current_dataset_api_guards(monkeypatch, tmp_path, state):
    common = load_example('_common')
    identifier = {'absent': None, 'inaccessible': str(tmp_path / 'absent'),
                  'valid': str(tmp_path)}[state]
    provider = SimpleNamespace(getCurrentDatasetIdentifier=lambda: identifier)
    top = SimpleNamespace(getDataProvider=lambda: provider)
    for name in ['bruker', 'bruker.api', 'bruker.api.topspin']:
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    sys.modules['bruker.api.topspin'].Topspin = lambda: top
    if state == 'absent':
        with pytest.raises(RuntimeError, match='Open a dataset'):
            common.current_dataset()
    elif state == 'inaccessible':
        with pytest.raises(ValueError, match='not accessible locally'):
            common.current_dataset()
    else:
        assert common.current_dataset() == (top, tmp_path)


@pytest.mark.optional_dependency
def test_export_csv_values_and_png(example, monkeypatch):
    pytest.importorskip('matplotlib', reason='plot export example requires matplotlib')
    common, pdata, output = example
    script = load_example('export_current_1d')
    monkeypatch.setattr(sys, 'argv', ['export', '--output-dir', str(output)])
    script.main()
    table = np.loadtxt(output / 'spectrum.csv', delimiter=',', skiprows=1)
    np.testing.assert_allclose(table, [[10, 0], [8, 1], [6, 3], [4, 0]], atol=1e-12, rtol=0)
    assert (output / 'spectrum.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n')


def test_axis_without_acquisition_or_nucleus_metadata(example):
    common, pdata, output = example
    (pdata.parent.parent / 'acqus').unlink()
    _, _, conversion = common.read_current_1d()
    np.testing.assert_allclose(conversion.ppm_scale(), [10, 8, 6, 4], atol=1e-12, rtol=0)


@pytest.mark.parametrize('value', [np.nan, np.inf, -np.inf])
def test_nonfinite_intensities_do_not_publish_integral(example, monkeypatch, value):
    common, pdata, output = example
    text = (pdata / 'procs').read_text().replace('##$DTYPP= 0', '##$DTYPP= 2')
    (pdata / 'procs').write_text(text)
    np.asarray([0, value, 3, 0], dtype='<f8').tofile(pdata / '1r')
    script = load_example('integrate_current_1d')
    monkeypatch.setattr(sys, 'argv', ['integrate', '--output-dir', str(output), '--limits', '4', '8'])
    with pytest.raises(ValueError, match='finite'):
        script.main()
    assert not output.exists()


def test_overflow_does_not_publish_integral(example, monkeypatch):
    common, pdata, output = example
    text = (pdata / 'procs').read_text().replace('##$DTYPP= 0', '##$DTYPP= 2')
    (pdata / 'procs').write_text(text)
    np.asarray([0, 1e308, 1e308, 0], dtype='<f8').tofile(pdata / '1r')
    script = load_example('integrate_current_1d')
    monkeypatch.setattr(sys, 'argv', ['integrate', '--output-dir', str(output), '--limits', '4', '8'])
    with pytest.raises(ValueError, match='finite'):
        script.main()
    assert not output.exists()


def test_standalone_current_analysis_without_acquisition_metadata(example):
    common, pdata, output = example
    (pdata.parent.parent / 'acqus').unlink()
    script = load_example('integrate_current_1d')
    report = script.analyze_saved_1d(pdata, [4, 8])
    assert report['points'] == 4
    np.testing.assert_allclose(report['ppm_first_last'], [10, 4], rtol=0, atol=1e-12)
    assert report['signed_area_intensity_ppm'] == pytest.approx(8, abs=1e-12)


@pytest.mark.parametrize('key', ['OFFSET', 'SW_p', 'SF', 'SI'])
def test_standalone_rejects_missing_axis_metadata(example, key):
    common, pdata, output = example
    lines=(pdata / 'procs').read_text().splitlines()
    (pdata / 'procs').write_text('\n'.join(line for line in lines if not line.startswith('##$' + key + '=')) + '\n')
    script = load_example('integrate_current_1d')
    if key == 'SI':
        with pytest.warns(UserWarning, match='shape not defined'):
            with pytest.raises(ValueError):
                script.analyze_saved_1d(pdata, [4, 8])
        return
    with pytest.raises(ValueError):
        script.analyze_saved_1d(pdata, [4, 8])


def test_standalone_rejects_source_output_directory(example, monkeypatch):
    common, pdata, output = example
    script = load_example('integrate_current_1d')
    before = (pdata / '1r').read_bytes()
    monkeypatch.setattr(sys, 'argv', ['integrate', '--output-dir', str(pdata), '--limits', '4', '8'])
    with pytest.raises(ValueError, match='outside the source experiment'):
        script.main()
    assert not (pdata / 'integral.json').exists()
    assert (pdata / '1r').read_bytes() == before


@pytest.fixture
def series_inputs(example, tmp_path):
    import csv
    import shutil

    common, pdata, output = example
    experiment = pdata.parent.parent
    acqus = experiment / 'acqus'
    acqus.write_text(acqus.read_text().replace('##END=', '##$NS= 4\n##$RG= 2\n##END='))
    paths = [pdata]
    for number, scale in [(1, 2), (2, 3)]:
        destination = tmp_path / 'source' / ('sample' + str(number)) / '1'
        shutil.copytree(experiment, destination)
        np.asarray([0, scale, 3 * scale, 0], dtype='<i4').tofile(destination / 'pdata/1/1r')
        paths.append(destination / 'pdata/1')
    manifest = tmp_path / 'series.csv'
    with manifest.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['sample', 'pdata', 'condition'])
        for i, path in enumerate(paths):
            writer.writerow(['s' + str(i), str(path.relative_to(tmp_path)), i * 5])
    regions = tmp_path / 'regions.csv'
    regions.write_text('region,low_ppm,high_ppm\nsignal,4,8\nsecond,6,10\n')
    return common, paths, manifest, regions, output


def run_series(monkeypatch, manifest, regions, output, *extra):
    script = load_example('integrate_series')
    monkeypatch.setattr(sys, 'argv', ['series', '--manifest', str(manifest),
                                    '--regions', str(regions), '--output-dir', str(output), *extra])
    script.main()


def test_series_named_regions_conditions_and_independent_areas(series_inputs, monkeypatch):
    import csv

    common, paths, manifest, regions, output = series_inputs
    def no_current_dataset():
        raise AssertionError('File-based batch analysis must not query TopSpin')
    monkeypatch.setattr(common, 'current_dataset', no_current_dataset)
    before = [(path / '1r').read_bytes() for path in paths]
    run_series(monkeypatch, manifest, regions, output)
    with (output / 'region_areas.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 6
    signal = [row for row in rows if row['region'] == 'signal']
    second = [row for row in rows if row['region'] == 'second']
    assert [float(row['condition']) for row in signal] == [0, 5, 10]
    np.testing.assert_allclose([float(row['area_intensity_ppm']) for row in signal], [8, 16, 24], rtol=0, atol=1e-12)
    np.testing.assert_allclose([float(row['area_intensity_ppm']) for row in second], [2, 4, 6], rtol=0, atol=1e-12)
    assert all(row['first_index'] == '1' and row['stop_index_excluded'] == '3' for row in signal)
    summary = json.loads((output / 'series_summary.json').read_text())
    assert summary['sample_count'] == 3 and summary['region_count'] == 2
    assert all(row['NS'] == 4 and row['RG'] == 2 for row in summary['acquisition_settings'])
    assert summary['normalization'].startswith('none')
    assert [(path / '1r').read_bytes() for path in paths] == before


def test_series_each_spectrum_uses_its_own_ppm_grid(series_inputs, monkeypatch):
    import csv

    common, paths, manifest, regions, output = series_inputs
    procs = paths[1] / 'procs'
    procs.write_text(procs.read_text().replace('##$SI= 4', '##$SI= 8').replace('##$XDIM= 4', '##$XDIM= 8'))
    np.full(8, 2, dtype='<i4').tofile(paths[1] / '1r')
    run_series(monkeypatch, manifest, regions, output)
    with (output / 'region_areas.csv').open() as stream:
        row = next(row for row in csv.DictReader(stream) if row['sample'] == 's1' and row['region'] == 'signal')
    assert float(row['area_intensity_ppm']) == pytest.approx(8, abs=1e-12)
    assert row['selected_points'] == '4' and float(row['ppm_bin_width']) == pytest.approx(1)


@pytest.mark.parametrize('field', ['NS', 'RG'])
def test_series_rejects_mismatched_acquisition_settings(series_inputs, monkeypatch, field):
    common, paths, manifest, regions, output = series_inputs
    acqus = paths[1].parent.parent / 'acqus'
    original = '4' if field == 'NS' else '2'
    acqus.write_text(acqus.read_text().replace('##${}= {}'.format(field, original), '##${}= 8'.format(field)))
    with pytest.raises(ValueError, match='matching ' + field):
        run_series(monkeypatch, manifest, regions, output)
    assert not output.exists()


def test_series_rejects_mixed_missing_acquisition_metadata(series_inputs, monkeypatch):
    common, paths, manifest, regions, output = series_inputs
    acqus = paths[1].parent.parent / 'acqus'
    acqus.write_text(acqus.read_text().replace('##$RG= 2\n', ''))
    with pytest.raises(ValueError, match='matching RG'):
        run_series(monkeypatch, manifest, regions, output)
    assert not output.exists()


def test_series_preserves_unknown_metadata_when_all_missing(series_inputs, monkeypatch):
    common, paths, manifest, regions, output = series_inputs
    for path in paths:
        acqus = path.parent.parent / 'acqus'
        acqus.write_text(acqus.read_text().replace('##$RG= 2\n', ''))
    run_series(monkeypatch, manifest, regions, output)
    report = json.loads((output / 'series_summary.json').read_text())
    assert all(row['RG'] is None for row in report['acquisition_settings'])


@pytest.mark.parametrize('case', ['duplicate_sample', 'duplicate_path', 'nonfinite_condition',
                                  'missing_column', 'empty_manifest', 'duplicate_region', 'outside_region'])
def test_series_invalid_lists_do_not_publish_reports(series_inputs, monkeypatch, case):
    common, paths, manifest, regions, output = series_inputs
    text = manifest.read_text()
    if case == 'duplicate_sample':
        manifest.write_text(text.replace('s1,', 's0,'))
    elif case == 'duplicate_path':
        manifest.write_text(text.replace(str(paths[1].relative_to(manifest.parent)), str(paths[0].relative_to(manifest.parent))))
    elif case == 'nonfinite_condition':
        manifest.write_text(text.replace(',5\n', ',nan\n'))
    elif case == 'missing_column':
        manifest.write_text(text.replace('condition', 'other'))
    elif case == 'empty_manifest':
        manifest.write_text(text.splitlines()[0] + '\n')
    elif case == 'duplicate_region':
        regions.write_text(regions.read_text().replace('second,', 'signal,'))
    else:
        regions.write_text(regions.read_text().replace('signal,4,8', 'signal,0,8'))
    with pytest.raises(ValueError):
        run_series(monkeypatch, manifest, regions, output)
    assert not output.exists()


def test_series_refuses_output_inside_any_input(series_inputs, monkeypatch):
    common, paths, manifest, regions, output = series_inputs
    forbidden = paths[-1] / 'reports'
    with pytest.raises(ValueError, match='outside the source experiment'):
        run_series(monkeypatch, manifest, regions, forbidden)
    assert not forbidden.exists()


@pytest.mark.optional_dependency
def test_series_optional_trend_plot(series_inputs, monkeypatch):
    pytest.importorskip('matplotlib', reason='trend plot requires matplotlib')
    common, paths, manifest, regions, output = series_inputs
    run_series(monkeypatch, manifest, regions, output, '--plot', '--condition-label', 'Controlled scale')
    assert (output / 'region_trends.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
