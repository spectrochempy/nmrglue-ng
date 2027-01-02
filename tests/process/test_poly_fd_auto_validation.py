"""Known-truth qualification for automatic 1D polynomial baseline selection."""

import numpy as np
import pytest
from scipy.integrate import trapezoid

from nmrglue import proc_bl


# Reserve disjoint random draws for method development and qualification.
CALIBRATION_SEEDS = range(201, 213)
QUALIFICATION_SEEDS = range(901, 921)
SIZES = (1024, 2048, 4096)
NOMINAL_NOISE_SIGMA = 0.01
FAMILIES = {
    "white_noise": (),
    "signed": ((-0.56, 0.10, 14), (-0.17, 0.08, -12), (0.50, 0.07, 9)),
    "weak_and_broad": ((-0.56, 0.23, -5), (0.22, 0.22, 6), (0.65, 0.07, 5)),
    "solvent_excluded": ((-0.55, 0.10, -13), (0.42, 0.09, 12), (0.65, 0.07, -7)),
}


def _nominal_case(size, family, seed):
    """Build the nominal 1D fixture shared by both qualifications."""
    grid = np.linspace(-1, 1, size)
    spacing = grid[1] - grid[0]
    window = 2 * round(0.03 / spacing) + 1
    degree = seed % 4
    noise_sigma = NOMINAL_NOISE_SIGMA
    noise = np.random.default_rng(seed).normal(scale=noise_sigma, size=size)
    background = sum(coeff * grid**power for power, coeff in enumerate(
        (0.20, -0.10, 0.06, 0.04)[:degree + 1],
    ))
    signal = np.zeros(size)
    peak_windows = []
    for center, width, snr in FAMILIES[family]:
        offset = abs(grid - center) / width
        signal += snr * noise_sigma * np.maximum(0, 1 - offset)**2
        peak_windows.append(offset <= 1)

    holdout = (abs(grid) >= 0.83) & (abs(grid) <= 0.89)
    excluded = holdout.copy()
    if family == "solvent_excluded":
        offset = abs(grid - 0.02) / 0.10
        signal += 50 * noise_sigma * np.maximum(0, 1 - offset)**2
        excluded |= offset <= 1.4
    return degree, window, spacing, excluded, holdout, background, signal, noise, peak_windows


def nominal_metrics(size, family, seed):
    """Compare B2, B1 on the known support, and the uncorrected spectrum."""
    degree, window, spacing, excluded, holdout, background, signal, noise, peak_windows = (
        _nominal_case(size, family, seed)
    )
    data = background + signal + noise
    noise_sigma = NOMINAL_NOISE_SIGMA

    truth = (signal == 0) & ~excluded
    significant = (abs(signal) >= 3 * noise_sigma) & ~excluded
    b1_corrected, b1_baseline = proc_bl.poly_fd(
        data, degree=degree, baseline_mask=truth, return_baseline=True,
    )
    corrected, baseline, mask = proc_bl.poly_fd_auto(
        data, degree=degree, window=window, exclude_mask=excluded,
    )

    residuals = [corrected, b1_corrected, data]
    backgrounds = [baseline, b1_baseline, np.zeros_like(data)]
    rmse = [np.sqrt(np.mean((fit - background)**2)) for fit in backgrounds]
    holdout_rms = [np.sqrt(np.mean(trace[holdout]**2)) for trace in residuals]
    areas = [
        [trapezoid((trace - signal - noise)[peak], dx=spacing) for peak in peak_windows]
        for trace in residuals
    ]
    limits = []
    for peak, b1_area in zip(peak_windows, areas[1]):
        true_area = trapezoid(signal[peak], dx=spacing)
        # Trapezoidal weights are dx in the interior and dx/2 at each endpoint.
        sigma_area = noise_sigma * spacing * np.sqrt(np.count_nonzero(peak) - 1.5)
        limits.append(max(0.05 * abs(true_area), 2 * sigma_area, 2 * abs(b1_area)))
    retention = np.count_nonzero(mask & truth) / np.count_nonzero(truth)
    contamination = np.count_nonzero(mask & significant) / max(1, np.count_nonzero(significant))
    rmse_limit = max(2 * rmse[1], 0.25 * noise_sigma)
    passed = (
        retention >= 0.60 and contamination <= 0.02 and rmse[0] <= rmse_limit
        and np.all(np.abs(areas[0]) <= limits)
    )
    return passed, retention, contamination, rmse, holdout_rms, areas, limits


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("family", FAMILIES)
def test_nominal_qualification(size, family):
    failed = []
    for seed in QUALIFICATION_SEEDS:
        try:
            metrics = nominal_metrics(size, family, seed)
        except ValueError as exc:
            failed.append((seed, str(exc)))
        else:
            if not metrics[0]:
                failed.append((seed, metrics[1:]))
    # Require at least 90% acceptance separately for each family and grid.
    assert len(failed) <= 2, failed


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("family", FAMILIES)
def test_nominal_2d_batches_replay_1d_results(size, family):
    # Batch traces of the same degree. Reuse all 240 qualification traces and
    # their exclusions without introducing a separate success threshold for 2D.
    for degree in range(4):
        axis = degree % 2
        traces = []
        exclusions = []
        expected = []
        rejected = []
        for seed in QUALIFICATION_SEEDS:
            if seed % 4 != degree:
                continue
            _, window, _, excluded, _, background, signal, noise, _ = _nominal_case(
                size, family, seed,
            )
            data = background + signal + noise
            traces.append(data)
            exclusions.append(excluded)
            try:
                expected.append(proc_bl.poly_fd_auto(
                    data, degree=degree, window=window, exclude_mask=excluded,
                ))
            except ValueError as exc:
                rejected.append((len(traces) - 1, str(exc)))
        matrix = np.moveaxis(np.stack(traces), -1, axis)
        masks = np.moveaxis(np.stack(exclusions), -1, axis)
        if rejected:
            with pytest.raises(ValueError) as error:
                proc_bl.poly_fd_auto(
                    matrix, degree=degree, window=window, exclude_mask=masks, axis=axis,
                )
            index, reason = rejected[0]
            message = f"axis {axis}, trace {index}: {reason}"
            if len(rejected) > 1:
                indices = ", ".join(str(failed) for failed, _ in rejected)
                message += f" (first error; {len(rejected)} traces failed: {indices})"
            assert str(error.value) == message
            keep = np.ones(len(traces), dtype=bool)
            keep[[index for index, _ in rejected]] = False
            matrix = np.compress(keep, matrix, axis=1 - axis)
            masks = np.compress(keep, masks, axis=1 - axis)
        result = proc_bl.poly_fd_auto(
            matrix, degree=degree, window=window, exclude_mask=masks, axis=axis,
        )
        for output, reference in zip(result, zip(*expected)):
            np.testing.assert_array_equal(np.moveaxis(output, axis, -1), reference)


STRESS_FAMILIES = ("dense", "correlated_noise", "long_tails", "broad_subnoise")


def stress_case(size, family, seed):
    """Return synthetic stress data and its known components in normalized units."""
    grid = np.linspace(-1, 1, size)
    rng = np.random.default_rng(seed)
    sigma = 0.01
    noise = rng.normal(0, sigma, size)
    background = 0.20 - 0.10 * grid + 0.06 * grid**2
    if family == "dense":
        peaks = [(pos, 0.095, 8 * (-1)**i) for i, pos in enumerate(np.linspace(-0.88, 0.88, 13))]
    elif family == "long_tails":
        peaks = [(-0.48, 0.05, 14), (0.32, 0.08, -12)]
    elif family == "broad_subnoise":
        peaks = [(-0.36, 0.53, 0.8), (0.43, 0.35, -0.5)]
    else:
        # Stationary AR(1) with the same marginal variance as white noise.
        rho = 0.7
        for index in range(1, size):
            noise[index] = rho * noise[index - 1] + np.sqrt(1 - rho**2) * noise[index]
        peaks = list(FAMILIES["signed"])
    signal = np.zeros(size)
    peak_windows = []
    for center, width, snr in peaks:
        offset = abs(grid - center) / width
        if family == "long_tails":
            signal += sigma * snr / (1 + offset**2)
        else:
            signal += sigma * snr * np.maximum(0, 1 - offset)**2
        peak_windows.append(offset <= 1)
    return grid, sigma, background, signal, noise, peak_windows


@pytest.mark.parametrize("family", STRESS_FAMILIES)
def test_characterization_returns_a_mask_or_rejects_support(family):
    """Stress cases exercise the contract without requiring correct identification."""
    grid, sigma, background, signal, noise, _ = stress_case(2048, family, 701)
    data = background + signal + noise
    try:
        corrected, baseline, mask = proc_bl.poly_fd_auto(data, degree=2, window=61)
    except ValueError as exc:
        # Ambiguous stress spectra can be rejected by the support checks.
        assert "baseline support" in str(exc)
    else:
        expected = proc_bl.poly_fd(data, degree=2, baseline_mask=mask, return_baseline=True)
        np.testing.assert_array_equal(corrected, expected[0])
        np.testing.assert_array_equal(baseline, expected[1])
