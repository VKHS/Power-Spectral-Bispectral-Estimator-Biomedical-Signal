# The frozen environment in which this repository is reproduced:
#
#   make reproduce-container                  # builds this image, runs make reproduce in it, writes reproduction/report.md
#   make reproduce-container PARTS=all        # with the simulations, the hardware runs and the recordings
#
# Three things are fixed: the base image by its digest, every Ubuntu package by the day of the archive (snapshot.ubuntu.com serves the
# archive as it was then), and every Python package by its version and SHA-256 (requirements.lock).  The image holds no file of the
# repository; that is mounted at /repository, read-only.
#
# The base image is Ubuntu 24.04 of 14 December 2026 for x86-64.  It must not be younger than the day of the archive below.
FROM ubuntu:noble-20261214@sha256:2cdbdced2e493da98397988c0b9d4da21e8d4e4294a9bda51ee17d2df95e246a

# The day of the archive; environment.json names it, too.  Certificates come first, because the snapshots are served over https.
ARG ARCHIVE=20261215T000000Z
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates \
 && printf 'APT::Snapshot "%s";\n' "$ARCHIVE" > /etc/apt/apt.conf.d/50snapshot \
 && apt-get update \
 && apt-get install -y --no-install-recommends \
      make git g++ python3 python3-venv fontconfig fonts-inter nodejs iverilog verilator yosys nextpnr-ecp5 \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.lock /opt/btpsd/
RUN python3 -m venv /opt/btpsd/python \
 && /opt/btpsd/python/bin/pip install --no-cache-dir --require-hashes --only-binary :all: -r /opt/btpsd/requirements.lock

# HOME: the container runs under the number of the user who starts it, who has no folder here.  The other settings are those of
# python/scripts/_environment.py, for work in the container without reproduce.py: the same instructions on every processor, one thread.
ENV PATH=/opt/btpsd/python/bin:$PATH HOME=/tmp LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 PSBE_RECORDINGS=/recordings \
    NPY_DISABLE_CPU_FEATURES="X86_V4 AVX512_ICL AVX512_SPR" OPENBLAS_CORETYPE=Haswell OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1

WORKDIR /repository
ENTRYPOINT ["python", "python/scripts/reproduce.py", "--out", "/reproduction"]
CMD ["--parts", "model"]
