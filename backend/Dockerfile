# ---------------------------------------------------------------------------
# Dockerfile for the FastAPI backend — targets Hugging Face Spaces (Docker SDK).
#
# Hugging Face Spaces gives 16 GB RAM on the free CPU tier, which is what this
# ML-heavy service (torch + sentence-transformers + spaCy + scikit-learn) needs.
# The container listens on port 7860, which is the port HF Spaces expects.
# ---------------------------------------------------------------------------
FROM python:3.11-slim

# System build tools needed by a few wheels; removed afterwards to keep it lean.
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
    && rm -rf /var/lib/apt/lists/*

# HF Spaces runs containers as a non-root user (UID 1000). Creating it ourselves
# keeps model caches writable and avoids permission errors at runtime.
RUN useradd -m -u 1000 user
USER user

ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    # Send all model/tokenizer downloads to a writable cache directory.
    HF_HOME=/home/user/.cache/huggingface \
    SENTENCE_TRANSFORMERS_HOME=/home/user/.cache/sentence-transformers

WORKDIR /home/user/app

# Install the CPU-only build of torch FIRST. This avoids pip pulling the ~2.5 GB
# CUDA build that sentence-transformers would otherwise drag in.
RUN pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

# Python dependencies.
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# spaCy English model (used by the resume parser).
RUN python -m spacy download en_core_web_sm

# Pre-download the sentence-transformers embedding model so the first real
# request is fast instead of stalling on a ~90 MB download.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

# Application code.
COPY --chown=user . .

EXPOSE 7860
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "7860"]
