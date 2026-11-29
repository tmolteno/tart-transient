FROM debian:bookworm
RUN apt-get update && apt-get install -y python3-venv libhdf5-dev && rm -rf /var/lib/apt/lists/*

ENV TARGET=mu-udm
ENV THRESHOLD=0.2
RUN python3 -m venv /venv

ENV VIRTUAL_ENV=/venv
ENV PATH=/venv/bin:$PATH

WORKDIR /app
RUN pip install poetry

COPY pyproject.toml .
RUN poetry install --no-root

COPY tart_transient tart_transient
COPY README.md .

RUN poetry install
ENV PYTHONUNBUFFERED=1

CMD ["transient_search"]
