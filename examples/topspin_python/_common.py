"""Shared helpers for the local TopSpin Python 3 examples."""
from pathlib import Path
import math

import nmrglue as ng
import numpy as np


def current_dataset():
    from bruker.api.topspin import Topspin

    top = Topspin()
    identifier = top.getDataProvider().getCurrentDatasetIdentifier()
    if identifier is None:
        raise RuntimeError('Open a dataset in TopSpin before running this script')
    path = Path(identifier).resolve()
    if not path.is_dir():
        raise ValueError('The displayed dataset is not accessible locally: {}'.format(path))
    return top, path


def output_directory(directory, pdata, *, create=True):
    directory = Path(directory).resolve()
    experiment = pdata.parent.parent
    if directory == experiment or experiment in directory.parents:
        raise ValueError('Choose an output directory outside the source experiment')
    if create:
        directory.mkdir(parents=True, exist_ok=True)
    return directory


def read_current_1d():
    top, pdata = current_dataset()
    pdata, parameters, data, conversion = read_processed_1d(pdata)
    return pdata, data, conversion


def read_processed_1d(pdata):
    pdata = Path(pdata).resolve()
    if not (pdata / '1r').is_file():
        raise ValueError('Open a processed 1D spectrum containing a 1r file')
    parameters, data = ng.bruker.read_pdata(str(pdata), bin_files=['1r'])
    if data.ndim != 1 or data.size < 2:
        raise ValueError('These examples require a processed 1D spectrum with at least two points')
    if not np.isfinite(data).all():
        raise ValueError('These examples require finite spectrum intensities')
    procs = parameters['procs']
    for key in ('OFFSET', 'SW_p', 'SF', 'SI'):
        if key not in procs:
            raise ValueError('Missing processed-axis parameter: {}'.format(key))
        if not math.isfinite(float(procs[key])):
            raise ValueError('Non-finite processed-axis parameter: {}'.format(key))
    if procs['SF'] <= 0 or procs['SW_p'] <= 0 or procs['SI'] != data.size:
        raise ValueError('These examples require a full 1D processed axis with positive SF and SW_p')
    if procs.get('STSR', 0) != 0 or procs.get('STSI', 0) not in (0, data.size):
        raise ValueError('Extracted strips require a separate workflow')
    carrier_hz = procs['OFFSET'] * procs['SF'] - procs['SW_p'] / 2
    conversion = ng.fileiobase.unit_conversion(
        data.size, False, procs['SW_p'], procs['SF'], carrier_hz)
    with np.errstate(over='ignore', invalid='ignore'):
        ppm = conversion.ppm_scale()
    if not np.isfinite(ppm).all() or not np.all(np.diff(ppm) < 0):
        raise ValueError('Processed parameters must define a finite descending ppm grid')
    return pdata, parameters, data, conversion


def measure_interval(data, conversion, limits):
    limits = sorted(limits)
    axis_low, axis_high = sorted(conversion.ppm_limits())
    if not np.isfinite(limits).all() or not axis_low <= limits[0] < limits[1] <= axis_high:
        raise ValueError('Choose two distinct finite ppm limits within the stored spectrum')
    first, stop = sorted(conversion(value, 'ppm') for value in limits)
    if first == stop:
        raise ValueError('The selected interval contains no bins; choose a wider interval')
    with np.errstate(over='ignore', invalid='ignore'):
        area = ng.integration.integrate(data, conversion, limits, unit='ppm')[0]
    if not np.isfinite(area):
        raise ValueError('The integral must be finite; check the spectrum scale')
    ppm = conversion.ppm_scale()
    return {
        'requested_limits_ppm': limits,
        'index_window_half_open': [first, stop],
        'selected_points': stop - first,
        'ppm_bin_width': float(abs(ppm[1] - ppm[0])),
        'signed_area_intensity_ppm': float(area),
    }
