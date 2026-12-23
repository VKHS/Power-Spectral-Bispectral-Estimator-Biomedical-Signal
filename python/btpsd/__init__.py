"""btpsd - power spectrum and bispectrum estimator for biomedical signals, bit for bit as in hardware.

    from btpsd import analyse
    s = analyse(x, fs=250)      # s.f, s.psd, s.b2, s.pairs(): see btpsd/analysis.py

Python golden models for the memory-based-FFT PSD/bispectrum estimator of
A. Khalili Sadaghiani and B. Forouzandeh, Integration, the VLSI Journal 99 (2024) 102241.
The bit-accurate models define the contract that the RTL in ``rtl/`` implements.
"""

__version__ = "1.0.0"

from .analysis import Spectra, analyse  # noqa: E402

__all__ = ["Spectra", "analyse", "__version__"]
