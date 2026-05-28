FROM python:3.12-slim
WORKDIR /app
COPY server.py frontend.html ./
RUN pip install httpx
EXPOSE 8080
CMD ["python", "server.py"]