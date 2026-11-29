FROM debian:bookworm
RUN apt-get update && apt-get install -y python3-venv libhdf5-dev && rm -rf /var/lib/apt/lists/*

ENV TARGET=mu-udm

RUN python3 -m venv /venv

ENV VIRTUAL_ENV=/venv
ENV PATH=/venv/bin:$PATH

WORKDIR /app
RUN pip install tart_tools

CMD tart_download_data --dir /data_dir --vis --api https://api.elec.ac.nz/tart/$TARGET
