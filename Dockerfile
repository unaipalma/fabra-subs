# fabra-subs en un contenidor: no cal instal·lar res més que Docker.
#   docker build -t fabra-subs .
#   docker run --rm -v "$PWD:/dades" -v fabra-models:/models fabra-subs video.mp4 -f srt,vtt
FROM python:3.12-slim

# ffmpeg ve amb el paquet imageio-ffmpeg; no cal instal·lar-lo amb apt
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir .

# Els models es baixen el primer cop i es guarden al volum /models
ENV HF_HOME=/models
WORKDIR /dades
ENTRYPOINT ["fabra-subs"]
CMD ["--help"]
