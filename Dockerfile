FROM python:3.12.16-slim

# ffmpeg écrit les vidéos ; libgl1 et libglib2.0-0 sont demandés par OpenCV.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    SAM2_BUILD_CUDA=0 \
    RF_HOME=/poids/rfdetr \
    TORCH_HOME=/poids/torch \
    REID_CACHE_DIR=/poids/reid

# PyTorch pour processeur par défaut : l'image est bien plus légère. compose.gpu.yaml change cette adresse.
ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu
COPY requirements.txt requirements-torch.txt ./
RUN pip install --no-cache-dir --index-url ${TORCH_INDEX} -r requirements-torch.txt \
    && pip install --no-cache-dir --extra-index-url ${TORCH_INDEX} -r requirements.txt

# Les poids sont dans l'image : une fois construite, elle fonctionne sans Internet.
COPY suivi_joueur suivi_joueur
COPY scripts scripts
RUN python scripts/telecharger_poids.py

COPY configs configs
# Les quatre extraits libres de droits que traitent les configurations d'exemple, et le modèle de la page du rendu.
COPY vitrine vitrine

ENTRYPOINT ["python", "-m", "suivi_joueur"]
CMD ["lancer", "configs/football.yaml", "configs/basketball.yaml", "configs/handball.yaml", "configs/rugby.yaml"]
