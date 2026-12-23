# Lecteur de numéros

`parseq_maillots.safetensors` (48 Mo, demi-précision) est lu par `suivi_joueur/lecteur.py`.

- Modèle de départ : [PARSeq](https://github.com/baudm/parseq), de Darwin Bautista et Rowel Atienza, [licence Apache 2.0](LICENCE-Apache-2.0.txt).
- Poids modifiés : ils ont été affinés avec `scripts/entrainer_lecteur.py` sur [E-BARD JerseyNumberRecognition](https://huggingface.co/datasets/GabrieleGiudici/E-BARD-JerseyNumberRecognition), de Gabriele Giudici, licence CC BY 4.0.
- SHA-256 : `9e4f6e7f22b1213bbcc0e0145d5cbd781a3c28b0e1e413a914fe8501ae917695`
