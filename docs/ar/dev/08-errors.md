# أخطاء الأدوات (MCP)

كلّ نداء فاشل لأداة من `astra-bot mcp` يجيب بالطريقة نفسها: `isError: true`، وبنفس JSON في
`structuredContent` وفي النصّ.

```json
{
  "code": "edit_not_unique",
  "message": "يظهر هذا المقطع 3 مرّات في main.py.",
  "hint": "خذ مقطعًا أكبر ليكون الوحيد، أو مرّر replace_all: true.",
  "next": "bot_read"
}
```

- الحقل `code` — للبرنامج ولنموذج الذكاء الاصطناعي، وبحروف لاتينية دائمًا؛
- والحقل `message` — ماذا حدث، بكلمات بسيطة؛
- والحقل `hint` — ما العمل؛
- والحقل `next` — أيّ أداة تُستدعى تاليًا (ويكون فارغًا عندما يقرّر إنسان ما يأتي بعد).

وقد تظهر بجوارها حقول إضافية أحيانًا، مثل `problems` — قائمة مشكلات ملف التعريف.

والرموز مأخوذة من بروتوكول الروبوتات (`docs/en/PROTOCOL.md`) مع رموز الأدوات نفسها. والجدول
في الشيفرة هو `sdk/python/astra_bot/mcp_errors.py` (`CODES`).

## رموز البروتوكول

| `code` | ماذا يعني | ما العمل | `next` |
|---|---|---|---|
| `bad_params` | وسائط النداء خاطئة | تحقّق من الأسماء والقيم: فالإحداثيات كسور 0..1، والمنطقة `[x, y, w, h]`، والزمن بالملي ثانية | `docs_read` |
| `unknown_method` | لا توجد أداة بهذا الاسم | خذ الاسم من قائمة الأدوات | — |
| `unsupported` | هذا الإدخال لا يستطيع ذلك | افعل الشيء نفسه بأداة أخرى، أو يدويًا في Astra Qt | `astra_status` |
| `not_permitted` | لا يوجد إذن لهذا الإجراء | أضف الإذن إلى `astra-bot.json`، وسيؤكّده إنسان في Astra Qt | `bot_read` |
| `paused` | الهاتف في يد الإنسان | انتظر وأعد المحاولة | `astra_status` |
| `not_foreground` | لعبة الروبوت ليست على الشاشة | افتح اللعبة على الهاتف | `phone_screenshot` |
| `rate_limited` | إجراءات كثيرة متتالية | توقّف قليلًا، واستدعِها أقلّ | — |
| `device_lost` | فُصل الهاتف | تحقّق من الكبل ومن تصحيح أخطاء USB | `astra_status` |
| `timeout` | لم يُجب الجهاز (أو Astra Qt) في الوقت المحدّد | أعد النداء | `astra_status` |
| `internal` | خطأ داخل Astra | أعِده؛ وإن تكرّر فأرِ النصّ للمالك | — |

## رموز الأدوات

| `code` | ماذا يعني | ما العمل | `next` |
|---|---|---|---|
| `needs_plan` | يلزم اشتراك Astra آخر: فخادم MCP في Astra Qt يحتاج اشتراك Basic، ولمسات الذكاء الاصطناعي على الهاتف تحتاج Pro | الخطّة يغيّرها إنسان لا الذكاء الاصطناعي؛ ومن دون Pro دع الروبوت يقود الهاتف (`bot_start`) | `astra_status` |
| `needs_consent` | على إنسان أن يسمح بذلك في نافذة Astra Qt | اطلب من الإنسان الضغط على "Allow" (سماح) وأعد المحاولة | `astra_status` |
| `phone_busy` | الهاتف يقوده بالفعل Astra Qt أو روبوت | اعمل من خلال Astra Qt؛ ويمكن إيقاف الروبوت بـ `bot_stop` | `astra_status` |
| `no_python` | لم يُعثر على Python مناسب للروبوت | يلزم Python 3.10 أو أحدث؛ وفي Astra Qt نسخة مدمجة | `astra_status` |
| `sdk_missing` | لا توجد مكتبة `astra_bot` في نسخة Python هذه | `pip install astraqt-sdk`، أو شغّله من Astra Qt | `astra_status` |
| `bot_not_found` | لا يوجد روبوت بهذا المعرّف `id` | خذ المعرّف `id` من قائمة الروبوتات | `bot_list` |
| `bad_manifest` | في `astra-bot.json` أخطاء | أصلح المشكلات المذكورة في الحقل `problems` | `bot_read` |
| `limit_reached` | لم تبقَ في الخطّة أماكن للروبوتات التجريبية | أوقف روبوتًا آخر أو احذفه في Astra Qt | `bot_list` |
| `not_running` | الروبوت لا يعمل | شغّله بـ `bot_start` | `bot_start` |
| `no_device` | الهاتف غير متّصل | وصّل هاتفًا مفعّلًا فيه تصحيح أخطاء USB، أو شغّل Astra Qt | `astra_status` |
| `no_screenshot` | لا توجد لقطة شاشة بعد | التقط لقطة شاشة | `phone_screenshot` |
| `file_not_allowed` | لا يجوز المساس بهذا الملف | الملفّات داخل مجلّد الروبوت فقط: `.py .json .md .txt .toml .yaml .yml .ini .cfg`، وحتى 256 كيلوبايت | `bot_files` |
| `edit_not_found` | لا يوجد هذا المقطع النصّي في الملف | اقرأ الملف وانسخ المقطع حرفيًا، مع المسافات البادئة | `bot_read` |
| `edit_not_unique` | المقطع يظهر مرّات عدّة | خذ مقطعًا أكبر، أو `replace_all: true` | `bot_read` |

## حالات شائعة

| ماذا ترى | لماذا | ما العمل |
|---|---|---|
| يُظهر `bot_logs` الخطأ `ModuleNotFoundError: cv2` | للروبوت نسخة Python خاصّة به بلا OpenCV | نفّذ `pip install astraqt-sdk` داخل `.venv` الخاصّة به، أو شغّله من Astra Qt (بالنسخة المدمجة) |
| يجيب `phone_tap` بـ `bad_params` عن الكسور | في الإحداثي بكسلات بدل الكسور | كسور 0..1 أو `"units": "px"` |
| يجيب `phone_text` بـ `phone_busy` وAstra Qt يعمل | لا يمكن إرسال نصّ عبر ADB إلى هاتف مفتوح في Astra Qt (فذلك يفسد اللمسات) | اكتب النصّ في Astra Qt يدويًا |
| لم يجد `cv_find` شيئًا والدرجة 0.7 | اقتُطع القالب من إطار بحجم مختلف | تحقّق من `screen.base_width/base_height`، أو اقتطع القالب من جديد بـ `cv_crop` |
| يجيب `bot_start` بـ `needs_consent` | أوّل تشغيل لروبوت تجريبي يؤكّده إنسان | اضغط "Allow" في Astra Qt |
