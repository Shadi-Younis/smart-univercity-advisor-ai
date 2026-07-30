# HANDOFF — External boundary hardening

> ⚠️ **مدموج بالكامل — لا تنسخ من هذا الملف بعد الآن.** المقاطع الخمسة كلها موجودة
> الآن في `README.md`. هذا الملف باقٍ للمراجعة فقط ويمكن حذفه.
>
> **المقطع 1 لم يُنقل حرفياً وعمداً:** كان يقول إن PostgreSQL منشور على `5432`،
> والمنفذ صار **5434**؛ وكان يقترح `gunicorn` للتشغيل المحلي المباشر، وgunicorn
> لا يعمل على ويندوز لأنه يستورد `fcntl`. النسخة في README تستخدم `flask run`
> للمسار المحلي وتقصر gunicorn على الحاوية. أُخذت منه إضافة `down -v` كما هي.
> كذلك `py -3.13` استُبدل بـ `python` في كل المقاطع.

**ملف مؤقت.** المقاطع أدناه جاهزة للنسخ إلى `README.md` (بالإنجليزية لتطابق لغة الملف)، ثم يُحذف هذا الملف.

الأقسام المقترحة في README:
- المقطع 1 → استبدل أمر التشغيل في **Setup › Run backend and PostgreSQL**
- المقطع 2 → قسم جديد **Production server** بعد Architecture
- المقطع 3 → قسم جديد **Error responses** بعد API endpoints
- المقطع 4 → أضف إلى **Environment variables**

---

## المقطع 1 — أمر التشغيل

````markdown
### Run backend and PostgreSQL

From the repository root:

```sh
docker compose up -d --build
```

Flask is served by gunicorn at `http://localhost:5000`; PostgreSQL is exposed
on port 5432.

After changing `schema.sql` or `seed.sql`, the PostgreSQL init scripts only run
on an empty volume, so the volume must be dropped first. This deletes all data:

```sh
docker compose down -v && docker compose up -d --build
```

To run the backend directly instead of Docker:

```sh
py -3.13 -m pip install -r requirements.txt
py -3.13 -m gunicorn --config gunicorn.conf.py app.main:app
```

The Flask development server is no longer used for either path.
````

> ⚠️ لاحظ أن هذا المقطع يضيف أمر `down -v` الذي كان ناقصاً في README (كان مذكوراً كقيد بلا أمر).

---

## المقطع 2 — لماذا preload و post_fork

````markdown
## Production server

The container runs gunicorn with the configuration in
[`gunicorn.conf.py`](gunicorn.conf.py) rather than the Flask development
server. Two settings there resolve a conflict that is specific to this
application, and both are required together.

**`preload_app = True` keeps JWTs valid.** Every backend process generates one
random boot ID at startup, and a token signed under a different boot ID is
rejected. If each worker imported the application separately, each would hold a
different boot ID, and one valid token would be accepted or rejected depending
on which worker answered the request. Preloading imports the application once
in the master process, so all workers inherit a single boot ID through `fork()`.

**The `post_fork` hook keeps database connections safe.** Preloading means the
application object is built in the master. A connection pool opened there would
be inherited by every worker as the *same* operating-system sockets, and
concurrent workers would interleave traffic on one connection and corrupt each
other's results. The master is therefore kept connection-free, and each worker
opens its own pool in `post_fork`, after the fork boundary. `worker_exit`
returns those connections when a worker stops, because workers are normally
terminated by a signal and cannot rely on `atexit`.

Where the pool is opened, per run mode:

| Run mode | Master process | Each worker |
|---|---|---|
| `gunicorn --config gunicorn.conf.py app.main:app` | no pool | `post_fork` opens one |
| `flask run` / `python -m app.main` (single process) | `create_app()` opens one | n/a |

The switch between the two is the `ADVISOR_DEFER_POOL_INIT` environment
variable, which `gunicorn.conf.py` sets before gunicorn imports the
application. `create_app()` also accepts an explicit `initialize_pool`
argument, which tests use to build an application without a database.

Opening the pool during startup rather than lazily on first use means a bad
`DATABASE_URL` fails the boot immediately instead of surfacing as a 500 for
whoever sends the first request.
````

---

## المقطع 3 — سلوك معالجات الأخطاء

````markdown
## Error responses

Every error the API returns is JSON, using the same shape the services already
use for their own errors:

```json
{ "error": "Resource not found" }
```

| Situation | Status | Body |
|---|---|---|
| Unknown path | `404` | `{"error": "Resource not found"}` |
| Wrong HTTP method for a real path | `405` | `{"error": "Method not allowed"}` |
| `abort(4xx)` or a routing error | original code | the exception's own description |
| Unhandled exception | `500` | `{"error": "Internal server error"}` |

Flask renders HTML for these by default, which the frontend cannot parse; it
would fall back to a generic "Something went wrong" message instead of the real
reason.

The catch-all handler is registered for `Exception`, which Flask also consults
for `HTTPException` subclasses because `Exception` is in their inheritance
chain. Treating those as unexpected crashes would rewrite every deliberate
`400`, `401`, `403`, and `409` into a `500`, so `HTTPException` is detected and
passed through with its own status code and description intact. Only a genuine
unhandled exception becomes a `500`.

Unhandled exceptions are written to the application log with a full traceback.
The client receives only the fixed message above: no traceback, no SQL, and no
table names.
````

---

## المقطع 4 — شرط طول JWT_SECRET

````markdown
| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Direct local backend/PostgreSQL connection |
| `GEMINI_API_KEY` | Google Gemini credential |
| `GEMINI_MODEL` | Gemini model name |
| `JWT_SECRET` | JWT signing secret; **at least 32 characters** |
| `FLASK_ENV` | Flask environment label |
| `GUNICORN_WORKERS` | Optional worker count; defaults to `4` |

`JWT_SECRET` must be at least 32 characters. HS256 derives a SHA-256 HMAC key
from it, so a shorter secret weakens the signature, and PyJWT emits an
`InsecureKeyLengthWarning` on every encode and decode. The application rejects
a short secret at startup rather than logging a warning on every request.

Generate one with:

```sh
openssl rand -hex 32
```

If `openssl` is unavailable (a plain Windows shell, for example):

```sh
python -c "import secrets; print(secrets.token_hex(32))"
```
````

---

## ما تغيّر فعلياً (مرجع للمراجعة)

| الملف | التغيير |
|---|---|
| `app/main.py` | معالجات أخطاء JSON + تهيئة/إغلاق الـ pool + معامل `initialize_pool` |
| `app/config/settings.py` | `MIN_JWT_SECRET_LENGTH = 32` وفحصه في `get_jwt_secret` |
| `gunicorn.conf.py` | **جديد** — preload و post_fork و worker_exit |
| `Dockerfile` | `CMD` إلى gunicorn + `COPY gunicorn.conf.py` |
| `requirements.txt` | `gunicorn==23.0.0` |
| `.env.example` | placeholder ≥32 محرفاً + تعليمات التوليد |
| `tests/test_error_handlers.py` | **جديد** — 12 اختبار سلوك |
| `tests/test_app_lifecycle.py` | **جديد** — 13 اختبار دورة حياة |
| `tests/test_docker_compose.py` | مسار `ROOT` + فحوص gunicorn |
| `tests/test_settings.py` | سطر fixture واحد + اختبار الطول القصير |

`app/database/connection.py` **لم يُعدَّل**: اختبار `test_postgres_regressions` يستدعي
`close_connection_pool()` ثم يعتمد على إعادة البناء الكسولة في `get_connection`، وأي تعديل
هناك كان سيكسر 4 اختبارات.

## إجراء مطلوب قبل التسليم

`JWT_SECRET` في `.env` المحلي جرى تدويره إلى 64 محرفاً hex. **كل زميل يشغّل المشروع
محلياً عليه تحديث `.env` عنده بسر ≥32 محرفاً، وإلا رفض التطبيق الإقلاع** برسالة
`JWT_SECRET must be at least 32 characters`. نسخة احتياطية من `.env` السابق محفوظة
مؤقتاً خارج المستودع.

---

## المقطع 5 — قيد جديد للتوثيق: لا حد لمعدل الطلبات على ‎/agent/query

أُضيف في جولة جودة الكود. يُدمج في قسم **Current limitations** في README، بالإضافة لا بالاستبدال.

````markdown
- No rate limiting on `POST /agent/query`. Every request spends real Gemini
  quota, so any authenticated student can drain it with a simple loop. A limit
  is deliberately not implemented in-process: gunicorn runs four workers, each
  with its own memory, so a per-process counter would enforce roughly four
  times the intended limit and would vary with whichever worker answered the
  request. Enforcing one shared limit correctly needs shared state such as
  Redis behind Flask-Limiter, which adds an infrastructure dependency the
  project does not otherwise need. The gap is documented rather than papered
  over with a limiter that does not actually limit.
````

**لماذا لم يُنفَّذ (مادة دفاع):** السؤال المتوقع "لماذا لا يوجد rate limiting؟" جوابه
ليس "لم نلحق"، بل أن الحد داخل العملية غير صحيح أصلاً مع تعدد العمّال، وأن الحل
الصحيح يستلزم حالة مشتركة. توثيق الثغرة بدقة أقوى من حدٍّ وهمي.
