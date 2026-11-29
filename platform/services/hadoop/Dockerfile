
FROM apache/hadoop:3.4.3

USER root

# Python 3.10 для Spark на YARN
RUN curl -fL --retry 5 \
    https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh \
    -o /tmp/miniforge.sh \
    && bash /tmp/miniforge.sh -b -p /opt/conda \
    && /opt/conda/bin/conda create -y -p /opt/py310 python=3.10 pip \
    && ln -s /opt/py310/bin/python3 /usr/local/bin/python3 \
    && rm -f /tmp/miniforge.sh
    
ENV PATH="/opt/py310/bin:/opt/conda/bin:${PATH}"

RUN mkdir -p \
    /data/dfs/name \
    /data/dfs/data \
    /data/yarn/local \
    /data/yarn/logs \
    && chown -R hadoop:users /data \
    && chmod 755 /data \
    && chmod 700 /data/dfs/name /data/dfs/data \
    && chmod 755 /data/yarn \
    && chmod 755 /data/yarn/local /data/yarn/logs

USER hadoop
