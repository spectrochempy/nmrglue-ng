"""Measure named ppm regions across saved 1D TopSpin spectra."""
import argparse
import csv
from importlib.metadata import version
import json
from pathlib import Path

import numpy as np

from _common import measure_interval, output_directory, read_processed_1d


def read_rows(path, fields):
    with Path(path).open(newline='', encoding='utf-8') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or len(reader.fieldnames) != len(fields) or set(reader.fieldnames) != set(fields):
            raise ValueError('CSV columns must be: {}'.format(','.join(fields)))
        rows = list(reader)
    if not rows:
        raise ValueError('CSV must contain at least one row')
    for row in rows:
        if set(row) != set(fields) or any(not row[name] or not row[name].strip() for name in fields):
            raise ValueError('CSV rows must contain nonempty values for every column')
        for name in fields:
            row[name] = row[name].strip()
    return rows


def read_samples(manifest):
    manifest = Path(manifest).resolve()
    samples = read_rows(manifest, ('sample', 'pdata', 'condition'))
    for row in samples:
        path = Path(row['pdata'])
        row['pdata'] = (manifest.parent / path).resolve() if not path.is_absolute() else path.resolve()
        row['condition'] = float(row['condition'])
        if not np.isfinite(row['condition']):
            raise ValueError('Sample conditions must be finite numbers')
    if len({row['sample'] for row in samples}) != len(samples):
        raise ValueError('Sample identifiers must be unique')
    if len({row['pdata'] for row in samples}) != len(samples):
        raise ValueError('Each sample must refer to a distinct processed dataset')
    return samples


def read_regions(path):
    regions = read_rows(path, ('region', 'low_ppm', 'high_ppm'))
    if len({row['region'] for row in regions}) != len(regions):
        raise ValueError('Region names must be unique')
    for row in regions:
        row['limits'] = sorted((float(row['low_ppm']), float(row['high_ppm'])))
        if not np.isfinite(row['limits']).all() or row['limits'][0] == row['limits'][1]:
            raise ValueError('Region limits must be distinct finite numbers')
    return regions


def acquisition_value(parameters, field):
    value = parameters.get('acqus', {}).get(field)
    if value is None:
        return None
    value = float(value)
    if not np.isfinite(value) or value <= 0 or (field == 'NS' and not value.is_integer()):
        raise ValueError('Acquisition {} must be positive and finite (NS must be an integer)'.format(field))
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--regions', required=True)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--condition-label', default='Condition (user-supplied units)')
    parser.add_argument('--plot', action='store_true')
    args = parser.parse_args()
    samples = read_samples(args.manifest)
    regions = read_regions(args.regions)
    for sample in samples:
        output_directory(args.output_dir, sample['pdata'], create=False)
    if args.plot:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt

    rows = []
    acquisition = []
    for sample in samples:
        pdata, parameters, data, conversion = read_processed_1d(sample['pdata'])
        settings = {field: acquisition_value(parameters, field) for field in ('NS', 'RG')}
        acquisition.append({'sample': sample['sample'], **settings})
        for region in regions:
            measurement = measure_interval(data, conversion, region['limits'])
            first, stop = measurement['index_window_half_open']
            rows.append({
                'sample': sample['sample'], 'condition': sample['condition'],
                'pdata': str(pdata), 'region': region['region'],
                'low_ppm': region['limits'][0], 'high_ppm': region['limits'][1],
                'first_index': first, 'stop_index_excluded': stop,
                'selected_points': stop - first,
                'ppm_bin_width': measurement['ppm_bin_width'],
                'area_intensity_ppm': measurement['signed_area_intensity_ppm'],
                **settings,
            })
    for field in ('NS', 'RG'):
        if any(settings[field] != acquisition[0][field] for settings in acquisition):
            raise ValueError('All inputs must have matching {} metadata, including missing values'.format(field))
    summary = {
        'nmrglue_ng_version': version('nmrglue-ng'),
        'manifest': str(Path(args.manifest).resolve()),
        'regions': str(Path(args.regions).resolve()),
        'condition_label': args.condition_label,
        'sample_count': len(samples), 'region_count': len(regions),
        'acquisition_settings': acquisition,
        'normalization': 'none; stored intensities with NC_proc scaling',
        'preprocessing': 'none; saved full real 1D spectra',
        'alignment': 'none; each interval uses its own processed ppm grid',
    }
    output = output_directory(args.output_dir, samples[0]['pdata'])
    with (output / 'region_areas.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (output / 'series_summary.json').write_text(json.dumps(summary, indent=2, allow_nan=False))
    if args.plot:
        fig, ax = plt.subplots(figsize=(8, 4))
        for region in regions:
            values = sorted((row['condition'], row['area_intensity_ppm'])
                            for row in rows if row['region'] == region['region'])
            x, y = zip(*values)
            ax.plot(x, y, 'o-', label=region['region'])
        ax.set(xlabel=args.condition_label, ylabel='Signed area (intensity × ppm)')
        ax.legend()
        fig.tight_layout()
        fig.savefig(output / 'region_trends.png', dpi=160)
        plt.close(fig)


if __name__ == '__main__':
    main()
