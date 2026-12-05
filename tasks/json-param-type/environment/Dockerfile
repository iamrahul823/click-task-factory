FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN apt-get update && apt-get install -y --no-install-recommends git less \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
# pallets/click at the recorded base commit (tag 8.5.1)
RUN git init -q . && git remote add origin https://github.com/pallets/click.git \
    && git fetch -q --depth 1 origin cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 && git checkout -q FETCH_HEAD \
    && git config user.email task@factory.local && git config user.name task-factory
RUN pip install --no-cache-dir -e . pytest==9.0.2 iniconfig==2.3.0 packaging==26.0 \
    pluggy==1.6.0 pygments==2.20.0
