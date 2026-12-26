# ملف التعريف astra-bot.json

ملف في جذر مجلّد الروبوت. منه يعرض Astra Qt بطاقة الروبوت ويرسم نموذج الإعدادات
ويطلب الأذونات ويشغّل العملية. افحصه بالأمر `astra-bot check`.

```json
{
  "format": "astra-bot",
  "format_version": 1,
  "id": "nick.coin-farm",
  "name": "Coin Farm",
  "version": "1.2.0",
  "author": { "name": "nick", "contact": "@nick" },
  "description": "يجمع العملات في وضع الجري.",
  "game": { "title": "Example Game", "packages": ["com.example.game"], "require_foreground": true },
  "entry": { "python": "main.py" },
  "sdk": ">=1.0",
  "permissions": ["app.macros"],
  "screen": { "base_width": 2340, "base_height": 1080, "orientation": "landscape" },
  "modes": [
    { "id": "run", "title": "الجري", "sub": "يجري ويجمع العملات" },
    { "id": "daily", "title": "المهام اليومية", "sub": "يأخذ المكافآت ويخرج" }
  ],
  "settings": [
    { "key": "rounds", "type": "int", "label": "عدد الجولات", "default": 10, "min": 1, "max": 500 },
    { "key": "delay", "type": "float", "label": "التوقّف، ث", "default": 0.8, "min": 0.1, "max": 10 },
    { "key": "boost", "type": "bool", "label": "خذ التعزيز", "default": false },
    { "key": "route", "type": "choice", "label": "المسار", "default": "left",
      "options": [{ "value": "left", "label": "يسار" }, { "value": "right", "label": "يمين" }] },
    { "key": "note", "type": "text", "label": "ملاحظة", "default": "", "max_length": 40 }
  ],
  "status_fields": [ { "key": "coins", "label": "العملات" }, { "key": "runs", "label": "الجولات" } ],
  "changelog": [
    { "version": "1.2.0", "date": "2026-12-26", "ru": ["Бот сам забирает награды"],
      "en": ["The bot collects rewards by itself"] }
  ]
}
```

## الحقول

| الحقل | إلزامي | الوصف |
|---|---|---|
| `format` و`format_version` | نعم | `"astra-bot"` و`1` |
| `id` | نعم | من 3 إلى 64 محرفًا من `a-z 0-9 . - _`، والأفضل `author.name`. ولا يجوز تغييره أبدًا: فالكتالوج والتحديثات والتراخيص تسير عليه |
| `name` | نعم | حتى 60 محرفًا |
| `version` | نعم | `1.0.0`؛ وكلّ بناء جديد للكتالوج يحتاج إصدارًا جديدًا |
| `author` | نعم | `{"name", "contact"}` أو نصّ |
| `description` | لا | حتى 500 محرف |
| `game.packages` | لا | حزم أندرويد التي يعمل فيها الروبوت |
| `game.require_foreground` | لا | قيمته `true` افتراضيًا عند ضبط `packages`: لن يسمح Astra Qt للروبوت باللمس ما دام تطبيق آخر على الشاشة |
| `entry` | نعم | `{"python": "main.py"}`؛ وأمّا للكتالوج فنبني ملف exe بأنفسنا |
| `sdk` | لا | إصدار SDK الذي فُحص الروبوت به |
| `permissions` | لا | انظر أدناه |
| `screen` | لا | حجم لقطة الشاشة التي اقتُطعت منها القوالب، والاتّجاه، و`max_fps` — كم إطارًا في الثانية يحتاج الروبوت (1–30، و4 افتراضيًا). واختياريًا `scale` و`aspect`: [روبوت واحد لكلّ الشاشات](13-any-screen.md) |
| `icon` و`cover` | لا | صور الروبوت: ملف PNG أو JPEG أو WebP داخل مجلّد الروبوت |
| `min_host` | لا | أقدم إصدار Astra Qt يعمل عليه الروبوت، مثل `"1.5.0"`. ويفحصه Astra Qt من 1.5.0 فصاعدًا؛ أمّا 1.4.2 وما قبله فلا يعرف الحقل ويشغّل الروبوت |
| `access` | لا | من يحصل على الروبوت في الكتالوج: `"paid"` — حسب الخطّة (وكذلك من دون الحقل)، و`"all"` — مجاني للجميع بلا ساعات: [الخطط والساعات](10-plan-and-hours.md#بأجر-أم-مجاني-للجميع) |
| `layout` | لا | تخطيط الأزرار لـ `self.keys` و`self.mouse`، ويحتاج الإذن `app.profile`: [المفاتيح والفأرة](03-api.md) |
| `workspace` | لا | الأبطال والطابور وملفّات السلوك والإجراءات والشاشة التجريبية: [مساحة العمل](11-workspace.md) |
| `i18n` | لا | ترجمات التسميات: `{"en": {"Герои": "Heroes"}}` |
| `modes` | لا | أوضاع التشغيل؛ والأوّل هو الافتراضي؛ وفي الشيفرة هو `self.mode` |
| `settings` | لا | حتى 120 إعدادًا (وفي Astra Qt قبل 1.5.0 — 40)، والنموذج داخل Astra Qt؛ وفي الشيفرة هو `self.settings["key"]` |
| `status_fields` | لا | تسميات حقول `self.status(...)` على البطاقة |
| `changelog` | لا | ما الذي تغيّر في كلّ إصدار، والأحدث أوّلًا: `{"version", "date", "ru": [...], "en": [...]}`. اختياري: [سجلّ الإصدارات](06-publishing.md#2-ما-الذي-تغيّر-سجلّ-الإصدارات) |

## الإعدادات

| `type` | الحقول | في الشيفرة |
|---|---|---|
| `bool` | `default` | `True` / `False` |
| `int` | `default` و`min` و`max` و`step` | `int`، ودائمًا داخل `min..max` |
| `float` | `default` و`min` و`max` و`step` | `float` |
| `choice` | `options` (`[{value, label}]` أو قائمة قيم) و`default` | القيمة `value` |
| `text` | `default` و`max_length` (حتى 2000) | `str` |

وتقبل كلّها `key` (حروف لاتينية وأرقام و`_`) و`label` (حتى 60 محرفًا) و`help` (تلميح، حتى
300 محرف). وتقبل كلّها أيضًا `group` (المجموعة في النموذج) و`unit` (الوحدة) و`depends_on` (متى يكون
الإعداد متاحًا) و`scopes` (`hero` و`device`) و`restart` (يلزم إعادة تشغيل) و`secret` في `text` و`image` في خيارات
`choice`. التفاصيل: [WORKSPACE.md](../../en/WORKSPACE.md#settings-the-new-fields).
المخطّط الكامل للملف لمحرّرك: `docs/astra-bot.schema.json` (`"$schema"` في أعلى ملف التعريف).

تصل القيم مفحوصة: تحوّل حزمة SDK النوع وتبقي الأرقام داخل المدى.
وللمستخدم أن يغيّر الإعدادات والروبوت يعمل: عندها يُحدَّث `self.settings` ويُستدعى `on_settings(changed)`.

## الأذونات

| الإذن | ماذا يمنح | ماذا يرى المستخدم |
|---|---|---|
| `app.profile` | المفاتيح والفأرة عبر تخطيط للأزرار (`self.keys` و`self.mouse` و`self.app.press_key`) | القائمة قبل أوّل تشغيل |
| `app.macros` | تشغيل ماكروهات المستخدم | — " — |
| `app.record` | تسجيل الفيديو وإعادة عرض الثواني الأخيرة | — " — |
| `app.ai` | أسئلة عن الإطار إلى ذكاء المستخدم الاصطناعي الخاصّ (غير متاح بعد) | أنّ السؤال يُدفع من حسابه لدى المزوّد |
| `app.ui` | لوحاته الخاصّة وأشكال التنقيح في نافذة Astra Qt ([اللوحات](09-ui.md)) | — " — |
| `files` | إرسال ملفّات من مجلّد الروبوت إلى الهاتف | — " — |
| `bridge` | الاتّصال بالجسر داخل لعبتك | — " — |
| `adb` | مسار adb ورقم الجهاز التسلسلي: يقود الروبوت الهاتف بنفسه | **تحذير** |
| `network` | الوصول إلى الإنترنت (وضّح أين ولماذا أثناء المراجعة) | — " — |

ومن دون الإذن تُعيد الدالّة الخطأ `not_permitted`. خذ ما تحتاجه فقط: فكلّ إذن زائد
يبطّئ مراجعة الكتالوج.
