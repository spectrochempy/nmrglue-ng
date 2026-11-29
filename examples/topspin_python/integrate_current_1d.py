"""Use nmrglue-ng to read and integrate the spectrum displayed in TopSpin."""
import argparse
import json
from pathlib import Path

import nmrglue as ng
import numpy as np


def analyze_saved_1d(pdata, limits):
    pdata = Path(pdata).resolve()
    if not (pdata / '1r').is_file():
        raise ValueError('Open a processed 1D spectrum containing a 1r file')
    parameters, spectrum = ng.bruker.read_pdata(str(pdata), bin_files=['1r'])
    if spectrum.ndim != 1 or spectrum.size < 2 or not np.isfinite(spectrum).all():
        raise ValueError('This example requires a finite full 1D real spectrum')
    procs = parameters['procs']
    for key in ('OFFSET', 'SW_p', 'SF', 'SI'):
        if key not in procs or not np.isfinite(float(procs[key])):
            raise ValueError('Missing or non-finite processed-axis parameter: {}'.format(key))
    if procs['SF'] <= 0 or procs['SW_p'] <= 0 or procs['SI'] != spectrum.size:
        raise ValueError('Require a full processed axis with positive SF and SW_p')
    if procs.get('STSR', 0) != 0 or procs.get('STSI', 0) not in (0, spectrum.size):
        raise ValueError('Extracted strips require a separate workflow')
    carrier_hz = procs['OFFSET'] * procs['SF'] - procs['SW_p'] / 2
    conversion = ng.fileiobase.unit_conversion(
        spectrum.size, False, procs['SW_p'], procs['SF'], carrier_hz)
    with np.errstate(over='ignore', invalid='ignore'):
        ppm = conversion.ppm_scale()
    if not np.isfinite(ppm).all() or not np.all(np.diff(ppm) < 0):
        raise ValueError('Processed parameters must define a finite descending ppm grid')
    limits = sorted(limits)
    low, high = sorted(conversion.ppm_limits())
    if not np.isfinite(limits).all() or not low <= limits[0] < limits[1] <= high:
        raise ValueError('Choose two distinct finite ppm limits within the stored spectrum')
    first, stop = sorted(conversion(value, 'ppm') for value in limits)
    if first == stop:
        raise ValueError('Choose an interval containing at least one bin')
    with np.errstate(over='ignore', invalid='ignore'):
        area = ng.integration.integrate(spectrum, conversion, limits, unit='ppm')[0]
    if not np.isfinite(area):
        raise ValueError('The integral must be finite; check the spectrum scale')
    return {
        'dataset': str(pdata),
        'nmrglue_version': ng.__version__,
        'points': int(spectrum.size),
        'ppm_first_last': [float(ppm[0]), float(ppm[-1])],
        'requested_limits_ppm': limits,
        'index_window_half_open': [first, stop],
        'selected_points': stop - first,
        'ppm_bin_width': float(abs(ppm[1] - ppm[0])),
        'signed_area_intensity_ppm': float(area),
        'normalization': 'none',
        'phase_and_baseline': 'stored 1r, no additional correction',
    }


def main():
    from bruker.api.topspin import Topspin

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--limits', nargs=2, type=float, required=True, metavar=('LOW', 'HIGH'))
    args = parser.parse_args()
    top = Topspin()
    identifier = top.getDataProvider().getCurrentDatasetIdentifier()
    if identifier is None:
        raise RuntimeError('Open a processed 1D spectrum in TopSpin')
    pdata = Path(identifier).resolve()
    if not pdata.is_dir():
        raise ValueError('The displayed dataset is not accessible locally')
    output = Path(args.output_dir).resolve()
    experiment = pdata.parent.parent
    if output == experiment or experiment in output.parents:
        raise ValueError('Choose an output directory outside the source experiment')
    report = analyze_saved_1d(pdata, args.limits)
    report['topspin_version'] = top.getVersion()
    output.mkdir(parents=True, exist_ok=True)
    (output / 'integral.json').write_text(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
