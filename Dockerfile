FROM python:3.12-slim
WORKDIR /app
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY ml/ ml/
COPY api/ api/
RUN python api/get_fonts.py
COPY models/ models/
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]