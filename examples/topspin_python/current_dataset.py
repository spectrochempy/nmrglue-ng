"""Save the dataset currently displayed in TopSpin as a JSON report."""
import argparse
from importlib.metadata import version
import json
import sys

from _common import current_dataset, output_directory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args()
    top, pdata = current_dataset()
    output = output_directory(args.output_dir, pdata)
    report = {
        'dataset': str(pdata),
        'topspin_version': top.getVersion(),
        'python': sys.version,
        'python_executable': sys.executable,
        'nmrglue_ng_version': version('nmrglue-ng'),
    }
    (output / 'current_dataset.json').write_text(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
