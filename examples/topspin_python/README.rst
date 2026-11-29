Python 3 analyses launched from TopSpin
=======================================

See ``doc/source/tutorials/topspin-python.rst`` for setup, commands and scope.
Start with the standalone ``integrate_current_1d.py`` to see the explicit
TopSpin-to-nmrglue calculation. The batch, information and export examples
share ``_common.py`` and should be kept with that helper.

``integrate_series.py`` is the worked complementary analysis: after preparing
spectra in TopSpin, measure named ppm regions across an explicit sample list,
join them to an experimental condition and export a table and optional trend
plot. Edit ``series.csv`` and ``regions.csv`` for your inputs. This is not an
automatic kinetic fit or a quantitative NMR calibration.

``integrate_current_1d.py`` is a standalone, explicit TopSpin-to-nmrglue
analysis: Bruker API selection, ``ng.bruker.read_pdata``, processed ppm
conversion and ``ng.integration.integrate``. It needs no shared helper.
``current_dataset.py`` and ``export_current_1d.py`` are connection/export checks.
Use absolute output paths outside every source experiment. Only full finite
1D real processed spectra are supported. Nothing is written back to TopSpin
or to the source experiments.
