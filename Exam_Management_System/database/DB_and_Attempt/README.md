# DB & Attempt — الجزء الأول من نظام الامتحانات

Python 3.9+ و SQLite3 فقط، من غير أي مكتبات خارجية.

## التشغيل
افتح الـ terminal جوه فولدر `DB_and_Attempt` (على ويندوز استخدم `python`، وعلى ماك/لينكس `python3`):

```bash
python -m db.seed                    # ينشئ db/exam.db ويحط بيانات تجريبية
python demo.py                       # تجربة سريعة لمحاولة كاملة
python -m unittest discover -v       # كل الاختبارات
python -m db.seed --reset            # يمسح البيانات ويبدأ من جديد
```

حسابات التجربة: `instructor`, `student1`, `student2`, `student3` — كلمة السر `pass123`.

## الملفات
| الملف | وظيفته |
|---|---|
| `db/schema.sql` | الجداول والقيود والـ triggers |
| `db/connection.py` | اتصال WAL + transactions |
| `db/seed.py` | بيانات تجريبية (آمن تشغيله أكتر من مرة) |
| `services/attempt_service.py` | بدء المحاولة، ترتيب عشوائي، حفظ الإجابات |
| `services/grading_service.py` | التصحيح وقفل المحاولة |
| `services/common.py` | الأخطاء والدوال المشتركة |
| `tests/` | اختبارات قاعدة البيانات والخدمات |

## إزاي المتطلبات اتحققت
| المطلوب | الحل |
|---|---|
| محاولة واحدة فقط | `UNIQUE (exam_id, student_id)` + فحص جوه `BEGIN IMMEDIATE` |
| ترتيب عشوائي لكل محاولة | بيتخزن في `attempt_questions` و `attempt_choices` فمبيتغيرش بعد refresh أو restart |
| حفظ الإجابات | كل إجابة بتتحفظ فوراً (upsert) |
| تصحيح atomic | الدرجات والحالة في transaction واحدة |
| قفل بعد التسليم | فحص في الكود + triggers في قاعدة البيانات |
| الضغط مرتين | البدء التاني بيترفض، والتسليم التاني بيرجع نفس النتيجة |
| انتهاء الوقت | وقت السيرفر هو الحكم؛ الإجابة المتأخرة بتترفض والمحاولة بتتسلم |
| أخطاء القفل | WAL + `busy_timeout` + transactions قصيرة |

## للي هيشتغل على الواجهة
```python
from services import attempt_service, grading_service
from services.common import ExamError, DuplicateAttemptError

grading_service.finalize_expired()          # مرة عند تشغيل البرنامج

try:
    attempt = attempt_service.start_attempt(student_id, exam_id)
except DuplicateAttemptError as e:          # كمّل المحاولة الموجودة
    attempt = attempt_service.get_attempt(e.attempt_id, student_id)

attempt_service.save_answer(attempt["attempt_id"], student_id, question_id, choice_id)
result = grading_service.submit_attempt(attempt["attempt_id"], student_id)
```

- كل أخطاء النظام بترث من `ExamError`، فتقدر تعرض رسالتها للمستخدم.
- `student_id` لازم ييجي من جلسة تسجيل الدخول، مش من بيانات المتصفح.
- `get_result` و `submit_attempt` بيرجعوا هل كل إجابة صح ولا غلط؛ اعرضهم بعد التسليم بس.
- معامل `now` موجود للاختبارات فقط؛ متبعتوش من الواجهة.
- المشروع فيه تخزين hash لكلمات السر، لكن تسجيل الدخول نفسه مش من الجزء ده.
