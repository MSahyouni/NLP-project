# Basir-OSINT

منصة عربية لتحليل الأخبار والبيانات المفتوحة وفق منهجية OSINT، ومطوّرة باستخدام:
- Backend: FastAPI (`apps/api`)
- Frontend Seed: Next.js (`apps/web`)

## الحالة الحالية

- ✅ المشروع يعمل محليًا عبر سكربتات التشغيل الجاهزة.
- ✅ API يعمل على `http://127.0.0.1:8000`.
- ✅ Web يعمل على `http://127.0.0.1:3000`.
- ✅ Swagger على `http://127.0.0.1:8000/docs`.
- ✅ نواة فرونت اند جديدة متاحة في `apps/web`.

## التشغيل السريع (موصى به على Windows)

من جذر المشروع:

```powershell
./scripts/start_local.ps1
```

هذا السكربت يقوم بـ:
- إنشاء/استخدام `.venv`
- تثبيت متطلبات API عند الحاجة
- تثبيت متطلبات Web عند الحاجة
- تشغيل API + Web والتحقق من الصحة

لتشغيل API فقط:

```powershell
./scripts/start_local.ps1 -ApiOnly
```

للتشخيص أثناء الإقلاع (إظهار حالة الجاهزية كل دورة):

```powershell
./scripts/start_local.ps1 -VerboseStatus
```

للتشغيل بدون مراقبة حية للـ logs:

```powershell
./scripts/start_local.ps1 -NoMonitor -OpenBrowser:$false
```

إيقاف الخدمات:

```powershell
./scripts/stop_local.ps1
```

اختصارات Batch:

```bat
start_local.bat
stop_local.bat
```

## تغذية المعطيات بسرعة (زر واحد)

بعد تشغيل الخدمات، يمكنك تنفيذ دورة جلب RSS كاملة مع متابعة الحالة تلقائياً:

```powershell
./scripts/refresh_and_wait.ps1
```

خيارات مفيدة:

```powershell
# API base مختلف
./scripts/refresh_and_wait.ps1 -ApiBase http://127.0.0.1:8000

# تغيير زمن الانتظار بين كل فحص حالة
./scripts/refresh_and_wait.ps1 -PollSeconds 2 -TimeoutSeconds 1200
```

## التشغيل اليدوي (بدون السكربتات)

مهم: يجب دائماً استخدام البيئة الافتراضية `.venv` وعدم تثبيت الحزم على Python العام.

### سياسة البيئة الافتراضية للسكربتات

- سكربتات التشغيل اليومي (ingest/refresh/scheduler/checks) مفعّل عليها حارس runtime (`require_venv`) وتفشل مباشرة إذا لم تعمل داخل `.venv`.
- سكربتات `migration/setup/reporting` غير مغطاة حالياً بالحارس runtime بشكل مقصود لتفادي تعطيل مسارات الصيانة، لكن يجب تشغيلها أيضاً عبر Python داخل `.venv`.

### API

```powershell
# من جذر المشروع
if (!(Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python -m pip install -r apps/api/requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8000
```

### Frontend Seed

```powershell
cd apps/web
npm install
npm run dev
```

واجهة الويب تعمل على: `http://127.0.0.1:3000`

## Docker (اختياري)

يشمل الآن:
- `api` على `8000`
- `web` على `3000`
- `postgres`, `redis`, `milvus`, `worker`

تشغيل:

```powershell
docker compose up --build
```

## فحص الصحة

```powershell
python -c "import requests; print(requests.get('http://127.0.0.1:8000/health', timeout=30).status_code)"
```

المتوقع: `200`

## بنية المشروع (مختصرة)

```text
Basir-OSINT/
├─ apps/
│  ├─ api/                  # FastAPI + منطق التحليل
│  │  ├─ api/routes/        # المسارات (documents, events, ai, ...)
│  │  ├─ core/              # ingestion, nlp, events, storage, ...
│  │  ├─ configs/settings.py
│  │  └─ tests/
├─ scripts/
│  ├─ start_local.ps1
│  └─ stop_local.ps1
├─ docs/
└─ docker-compose.yml
```

## الإعدادات المهمة (`.env`)

أهم المتغيرات التي قد تحتاج تعديلها:
- `DATABASE_URL` (الافتراضي SQLite محلي)
- `AUTH_DISABLED` (افتراضيًا `true` للتطوير)
- `JWT_SECRET_KEY`
- `AI_PROVIDER`, `AI_BASE_URL`, `AI_MODEL`
- `OPENAI_API_KEY` (فقط إذا اخترت مزود OpenAI)

## قاعدة البيانات

- الوضع المحلي الافتراضي يستخدم SQLite (`basir.db`).
- عند استخدام PostgreSQL، يقوم التطبيق بتطبيق migrations تلقائيًا أثناء الإقلاع.

## الاختبارات

من `apps/api`:

```powershell
# من جذر المشروع
if (!(Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python -m pip install -r apps/api/requirements.txt
.\.venv\Scripts\python -m pytest apps/api/tests -v
```

أو من الجذر (Linux/macOS shell):

```bash
bash scripts/run_tests.sh
```

قبل الاعتماد على Docker في بيئة إنتاجية:
- راجع القيم الافتراضية (DB/Redis/LLM)
- عدّلها بما يناسب بيئتك

## الوثائق

- [QUICKSTART.md](QUICKSTART.md)
- [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md)
- [docs/DOCKER_SETUP_GUIDE.md](docs/DOCKER_SETUP_GUIDE.md)
- [docs/SQLITE_SETUP_GUIDE.md](docs/SQLITE_SETUP_GUIDE.md)
- [docs/PGADMIN_GUIDE.md](docs/PGADMIN_GUIDE.md)
- [docs/api.md](docs/api.md)
- [docs/architecture.md](docs/architecture.md)
- [docs/ai-design.md](docs/ai-design.md)

## الترخيص

MIT — راجع [LICENSE](LICENSE)
