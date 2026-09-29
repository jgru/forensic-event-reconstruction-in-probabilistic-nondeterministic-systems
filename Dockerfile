# Reproduction image for the Section 5 evidential-likelihood-ratio artifact.
# The base image already ships stormpy 1.14.0 (bundling Storm 1.14.0 + Spot),
# so nothing is compiled here.
#
#   docker build -t pec .
#   docker run --rm pec            # full battery, prints REPRODUCTION OK
#   docker run --rm pec --smoke    # fast toolchain check
FROM movesrwth/stormpy:1.14.0

WORKDIR /artifact
COPY . /artifact

# Recreate the interpreter path the notebooks reference (../.venv/bin/python),
# backed by the image's pre-built stormpy via --system-site-packages so the
# version pin is verified without recompiling anything.
RUN python3 -m venv --system-site-packages .venv \
 && .venv/bin/pip install --no-cache-dir -r requirements.txt \
 && chmod +x reproduce.sh

ENTRYPOINT ["./reproduce.sh"]
