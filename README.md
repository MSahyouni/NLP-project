# Basir-OSINT

منصة عربية لتحليل الأخبار والبيانات المفتوحة وفق منهجية OSINT، ومطوّرة باستخدام:
- Backend: FastAPI (`apps/api`)
- Frontend: Next.js (`apps/web`)
- واجهة Legacy داخل `apps/web/public/legacy-ui`

## الحالة الحالية

- ✅ المشروع يعمل محليًا عبر سكربتات التشغيل الجاهزة.
- ✅ واجهة الويب تعمل على `http://127.0.0.1:3000`.
- ✅ API يعمل على `http://127.0.0.1:8000`.
- ✅ Swagger على `http://127.0.0.1:8000/docs`.

## نسخ الويب الحالية

القيم أدناه تعكس الحالة الفعلية الحالية في `apps/web/package.json`:

- `next`: `^15.5.10`
- `react`: `^18.3.1`
- `react-dom`: `^18.3.1`
- `typescript`: `^5.0.0`
- `eslint`: `^8.57.1`
- `eslint-config-next`: `^15.5.10`

## التشغيل السريع (موصى به على Windows)

من جذر المشروع:

```powershell
./scripts/start_local.ps1
```

هذا السكربت يقوم بـ:
- إنشاء/استخدام `.venv`
- تثبيت متطلبات API عند الحاجة
- تثبيت متطلبات Web عند الحاجة
- تشغيل API وWeb والتحقق من الصحة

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

## التشغيل اليدوي (بدون السكربتات)

### API

```powershell
cd apps/api
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Web

```powershell
cd apps/web
npm run dev -- -p 3000
```

أوامر Web مفيدة يوميًا:

```powershell
cd apps/web
npm run lint
npm run lint:fix
npm run type-check
npm run build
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
│  └─ web/                  # Next.js
│     ├─ app/
│     ├─ components/
│     └─ public/legacy-ui/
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
python -m pytest tests -v
```

أو من الجذر (Linux/macOS shell):

```bash
bash scripts/run_tests.sh
```

## Docker (اختياري)

يوجد `docker-compose.yml` في الجذر. قبل الاعتماد عليه:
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
