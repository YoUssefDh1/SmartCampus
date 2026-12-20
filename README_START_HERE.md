# حزمة Member 2 — SmartCampus (LoRA للـ query rewriting)

## شنوة فما في الـ zip
```
apply_backend_patch.py                  ← يضيف build_rewrite_messages() (A7)
backend/tests/test_rewrite_messages.py  ← tests جديدة
training/lora/
   prepare_data.py   check_data.py      ← تحضير + فحص الـ data
   train.ipynb                          ← الـ notebook متاع Colab (A5 + merge + GGUF)
   TRAINING.md   requirements.txt   compare_runs.py
   data/                                ← train_chat.jsonl, validation_chat.jsonl, meta.json (جاهزين)
   export/  Modelfile  README.md  check_ollama.py  measure_ollama.py   (A6/A7)
docs/lora-translator-report.md          ← template متاع التقرير (A8)
```

## الخطوات (كل أمر من جذر الـ repo، يعني الدوسي اللي فيه backend/)

**1) فك الضغط داخل الـ repo**
```
cd SmartCampus
git checkout feature/ai-lora-member2
unzip member2_lora_package.zip -d .        # (Windows: كليك يمين → Extract All… داخل SmartCampus)
```
تأكد أنو `apply_backend_patch.py` و `training/` ظاهرين جنب `backend/`.

**2) الـ patch متاع الـ backend**
```
python apply_backend_patch.py
cd backend
python -m pytest tests/test_query_rewriter.py tests/test_rewrite_messages.py -q
```
لازم كل شي passed (والـ tests متاع الـ data skipped لين تعمل الخطوة 3).

**3) فحص + تحضير الـ data** (بالـ venv متاع الـ backend)
```
python ../training/lora/check_data.py
python ../training/lora/prepare_data.py
python -m pytest tests/test_rewrite_messages.py -q
```

**4) Colab — التجربة الصغيرة (tiny)**
1. colab.research.google.com → Upload `training/lora/train.ipynb` → Runtime → Change runtime type → **T4 GPU**.
2. ارفع على `/content/data/` الـ 3 ملفات: `train_chat.jsonl`, `validation_chat.jsonl`, `meta.json`.
3. خلي `MODE = "tiny"` وشغّل الـ cells من فوق لتحت (وصولا للـ cell 13).
4. لازم تشوف: `OK : le chat template Qwen == render_chatml` و `VERDICT : OK, la loss baisse`.

**5) Ollama — تجربة الـ pipeline كاملة**
```
# حط ملف .gguf (من Google Drive) داخل training/lora/export/
cd training/lora/export
ollama create smartcampus-translator -f Modelfile
cd ../../../backend
python ../training/lora/export/check_ollama.py --reference <المسار>/template_check.json
```
لازم `VERDICT : OK`. (النتيجة متاع الـ tiny model ضعيفة، المهم الـ pipeline يخدم.)

**6) التدريب الحقيقي** — في Colab بدّل `MODE = "full"` وعاود. ثم عاود مرة ثانية بـ `SEED = 43`، وبعد:
```
python training/lora/compare_runs.py <run42>/metrics.json <run43>/metrics.json
```

**7) A7 — الـ integration** : في `backend/.env` حط `RAG_REWRITE_MODEL=smartcampus-translator` ثم
```
python ../training/lora/export/measure_ollama.py --models mistral:latest smartcampus-translator
```
**8) A8** — راجع آخر `docs/lora-translator-report.md`.

## قواعد مهمة
- `test.jsonl` ما نستعملوه كان للقياس النهائي. ما تنسخ حتى جملة منو للـ train.
- ملفات `.gguf` ما تتعملش commit (فيها `.gitignore`)؛ تتشارك برابط.
