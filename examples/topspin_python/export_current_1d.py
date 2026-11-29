"""Export the displayed processed 1D spectrum to a CSV table and PNG plot."""
import argparse

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from _common import output_directory, read_current_1d


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args()
    pdata, data, conversion = read_current_1d()
    output = output_directory(args.output_dir, pdata)
    ppm = conversion.ppm_scale()
    np.savetxt(output / 'spectrum.csv', np.column_stack((ppm, data)),
               delimiter=',', header='ppm,intensity', comments='')
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(ppm, data, linewidth=0.7)
    ax.set(xlabel='Chemical shift (ppm)', ylabel='Intensity (a.u.)',
           xlim=conversion.ppm_limits(),
           title='{} / {} / {}'.format(pdata.parents[2].name,
                                      pdata.parents[1].name, pdata.name))
    fig.tight_layout()
    fig.savefig(output / 'spectrum.png', dpi=160)
    plt.close(fig)


if __name__ == '__main__':
    main()
