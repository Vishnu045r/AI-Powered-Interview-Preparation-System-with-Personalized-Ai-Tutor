FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 nodejs openjdk-17-jdk-headless g++ && rm -rf /var/lib/apt/lists/*
COPY judge_worker.py /opt/judge_worker.py
WORKDIR /tmp
USER 65534:65534
ENTRYPOINT ["python3","-I","/opt/judge_worker.py"]
