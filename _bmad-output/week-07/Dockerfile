FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY helpdesk.py durable.py tracing.py alerts.py releases.json ./
RUN useradd --create-home agent && mkdir /data && chown agent /data && chown agent /app/releases.json
USER agent
ENV STATE_DIR=/data
ENTRYPOINT ["python", "durable.py"]
CMD ["list"]
