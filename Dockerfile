FROM python:3.15.3-trixie

WORKDIR /usr/src/app

COPY requirements.txt ./

RUN python3 -m venv /venv && /venv/bin/pip install --no-cache-dir -r requirements.txt

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
 && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL https://deno.land/install.sh -o deno-install.sh
RUN bash deno-install.sh -y
RUN rm deno-install.sh

ENV PATH="/root/.deno/bin:${PATH}"
RUN deno --version

COPY . .

CMD ["/venv/bin/python", "main.py"]