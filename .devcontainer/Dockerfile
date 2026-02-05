FROM mcr.microsoft.com/devcontainers/python:3.10

RUN apt-get update && export DEBIAN_FRONTEND=noninteractive \
    && apt-get -y install --no-install-recommends postgresql-client

RUN apt-get clean -y && rm -rf /var/lib/apt/lists/*