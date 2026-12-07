FROM python:3.12-alpine

WORKDIR /app
COPY traffic_api/app.py /app/app.py
ENV TRAFFIC_API_HOST=0.0.0.0 TRAFFIC_API_PORT=8000
USER 65532:65532
EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]