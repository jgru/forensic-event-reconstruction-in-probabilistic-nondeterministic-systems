# Reproduction image, based on the stormpy 1.14.0 image.
#
#   docker build -t pec .
#   docker run --rm pec            # full run, prints REPRODUCTION OK
#   docker run --rm pec --smoke    # fast toolchain check
FROM movesrwth/stormpy:1.14.0

WORKDIR /artifact
COPY . /artifact

# The notebooks use ../.venv/bin/python. The venv reuses the image's stormpy
# through --system-site-packages.
RUN python3 -m venv --system-site-packages .venv \
 && .venv/bin/pip install --no-cache-dir -r requirements.txt \
 && chmod +x reproduce.sh

ENTRYPOINT ["./reproduce.sh"]
