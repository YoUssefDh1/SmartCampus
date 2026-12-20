# Export vers Ollama : `smartcampus-translator` (A6)

Chaîne : adaptateur LoRA → **fusion** dans Qwen2.5-1.5B-Instruct (fp16) → GGUF f16 (llama.cpp) → **Q4_K_M** → Ollama.

Pourquoi la fusion ? La documentation Ollama ne liste, pour `ADAPTER`, que les architectures Llama, Mistral et Gemma
(Qwen n'y figure pas), et un retour de la communauté indique que les versions récentes refusent toute ligne `ADAPTER`.
Importer un GGUF complet (`FROM ./fichier.gguf`) marche dans tous les cas.

## Reconstruire depuis zéro (rien d'autre à lire)

1. Ouvrir `training/lora/train.ipynb` dans Colab (GPU T4), exécuter la **partie A** (ou charger l'adaptateur déjà entraîné
   dans `runs/<run>/adapter`), puis la **partie B** (cellules 11 à 13). Elle écrit :
   `smartcampus-translator-q4_k_m.gguf` (≈ 1 Go), `template_check.json`, `llama_cpp_commit.txt` (version exacte de llama.cpp).
2. Copier ces fichiers depuis Google Drive : le `.gguf` dans **ce dossier** (`training/lora/export/`),
   `template_check.json` n'importe où.
3. Créer le modèle (Ollama installé et lancé) :
   ```bash
   cd training/lora/export
   ollama create smartcampus-translator -f Modelfile
   ollama run smartcampus-translator "Message: 9adech el frais?\nQuery:"
   ```
4. Vérifier :
   ```bash
   cd backend    # venv du projet
   python ../training/lora/export/check_ollama.py --reference <chemin>/template_check.json
   ```
   Doit afficher `Test 1 : N/N identiques` et `VERDICT : OK`. Si ECHEC : le `TEMPLATE` du Modelfile ne correspond pas à l'entraînement.
5. Mesurer mémoire et latence (A7) : `python ../training/lora/export/measure_ollama.py --models mistral:latest smartcampus-translator`

## Lien de téléchargement du .gguf
`À REMPLIR : lien Google Drive du fichier smartcampus-translator-q4_k_m.gguf`

## Problèmes fréquents
| Symptôme | Cause probable |
|---|---|
| `Test 1` échoue | TEMPLATE du Modelfile différent du ChatML d'entraînement |
| Réponses qui continuent à parler / ne s'arrêtent pas | ligne `PARAMETER stop "<|im_end|>"` manquante |
| `Error: ... no such file` à `ollama create` | le `.gguf` n'est pas dans le même dossier que `Modelfile` |
| Beaucoup d'écarts avec le notebook (Test 2) | quantification trop forte : essayer `QUANT = "Q8_0"` dans le notebook |
