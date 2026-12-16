FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 BI_DATA=/tmp/ledger
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY ledger ./ledger
COPY static ./static
USER 10001
CMD ["python","-m","ledger","--docker"]
