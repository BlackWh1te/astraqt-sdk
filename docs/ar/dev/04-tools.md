# أدوات المطوّر

كلّ شيء أمر من `astra-bot`. واختر الجهاز بالخيار `--device <serial>` إذا كان المتّصل أكثر من جهاز.

| الأمر | الوظيفة |
|---|---|
| `astra-bot devices` | قائمة الهواتف والمحاكيات |
| `astra-bot shot [-o file.png]` | لقطة شاشة للقوالب |
| `astra-bot crop <screenshot> X Y W H -o templates/name.png` | اقتطع قالبًا؛ ويحذّرك إن بدا أنّه يشبه مواضع عدّة |
| `astra-bot record --seconds 30 --fps 2` | سجّل الإطارات في `recordings/<time>` |
| `astra-bot replay recordings/<folder> <bot>` | شغّل الروبوت على تسجيل، بلا هاتف |
| `astra-bot run <bot> [--mode m] [--set k=v] [-v]` | شغّله على الجهاز |
| `astra-bot run <bot> --screen 1080x2400` | شغّله (أو `shot`) بشاشة بحجم آخر على هاتفك؛ والأمر `astra-bot screen reset` يعيد الشاشة إن فُصل الهاتف |
| `astra-bot screens <screenshots> <bot>` | أيّ القوالب يُعثر عليها في لقطات من هواتف مختلفة ([الشاشات](13-any-screen.md)) |
| `astra-bot run <bot> --no-ticket` | تأكّد من أنّ الروبوت يتوقّف وحده بلا ترخيص |
| `astra-bot bench` | سرعة لقطات الشاشة |
| `astra-bot check [--strict]` | ملف التعريف؛ ومع `--strict` فحوص الشيفرة المستخدمة للكتالوج |
| `astra-bot pack` | ابنِ ملف `.astrabot` للطلب |
| `astra-bot mcp [--bot folder]` | خادم MCP لنماذج الذكاء الاصطناعي |
| `astra-bot info` | الإصدار وadb والمفتاح التجريبي |

## التسجيلات والتشغيل بلا هاتف

التسجيل مجلّد فيه إطارات PNG وملف `frames.jsonl`. ويسلّم `replay` الروبوت إطارًا بعد إطار ويكتب
اللمسات في `actions-<time>.jsonl` بجوار الإطارات (أيّ إجراء، وعلى أيّ إطار). وهذا يسهّل:

- تنقيح الرؤية الحاسوبية على مجموعة الشاشات نفسها؛
- التأكّد من أنّ تعديلًا لم يكسر الروبوت (قارن `actions-*.jsonl` قبل وبعد)؛
- العمل بلا هاتف في يدك.

والخيار `--loop` يعيد تشغيل التسجيل دورة بعد دورة. وعند نفاد الإطارات يتوقّف الروبوت طبيعيًا (`replay_end`).

## MCP

يتيح MCP لنموذج ذكاء اصطناعي (Claude Desktop وClaude Code وCodex وCursor وغيرها) أن يعمل على
الهاتف وعلى الروبوت معك: ينظر إلى الشاشة، ويقتطع القوالب، ويكتب شيفرة الروبوت ويصلحها،
ويشغّلها ويقرأ السجلّ.

```powershell
claude mcp add astra-bot -- astra-bot mcp --bot D:\bots\coin-farm
```

أمّا Claude Desktop وسائر عملاء stdio فالأمر `astra-bot mcp` بلا وسائط. وإن كان **Astra Qt
يعمل**، فسيجده الخادم بنفسه (عبر الملف `%LOCALAPPDATA%\AstraQt\mcp.json`) ويعمل من خلاله:
إطارات سريعة، وهاتف تلك الجلسة، وترخيصها ونوافذ التأكيد فيها. وإن لم يكن يعمل — فعبر ADB
كما في السابق. وما دامت الصلة بـ Astra Qt قائمة، لا ترسل حزمة SDK الأمر `adb input` إلى هاتفه
(فالإدخال المزدوج يفسد اللمسات).

### الأدوات

| المجموعة | الأدوات | ماذا تفعل |
|---|---|---|
| عامّة | `astra_status` | Python والمكتبات وadb والهواتف وAstra Qt ومجلّد الروبوت والروبوت العامل وتلميح |
| | `docs_read(topic)` | مستند من الدليل: quickstart وmanifest وapi وtools وrules وerrors وprotocol و… |
| الهاتف | `phone_screenshot` | لقطة شاشة (JPEG بعرض 1024 بكسل + حجم الإطار الكامل في النصّ) |
| | `phone_tap` و`phone_swipe` و`phone_key` و`phone_text` | لمسات وسحبات وأزرار النظام وكتابة النصّ |
| الرؤية الحاسوبية | `cv_crop` | اقتطع قالبًا، وتأكّد من تفرّده، ودوّن حجم الإطار الأساسي |
| | `cv_find` | ابحث عن قالب: المطابقات وأفضل درجة وصورة فيها مربّعات |
| | `cv_color` | لون نقطة (B وG وR والسداسي) |
| المشروع | `bot_create` و`bot_add` و`bot_list` | أنشئ روبوتًا في مجلّد الروبوتات، وأضف مجلّدًا، واعرض قائمة الروبوتات |
| | `bot_files` و`bot_read` و`bot_write` و`bot_edit` و`bot_undo` | ملفّات الروبوت (وسجلّ التعديلات في `.astra-history/`) |
| | `bot_check` | ملف التعريف والشيفرة |
| التشغيل | `bot_start` و`bot_stop` و`bot_reload` | ابدأ، وأوقف، وأعد التشغيل بعد تعديل |
| | `bot_status` و`bot_logs` و`bot_frame` | الحالة (مع ذيل stderr بعد انهيار)، والسجلّ حسب المؤشّر `since`، وإطار الروبوت |
| | `bot_settings` | من دون `values` — القيم والمخطّط، ومع `values` — غيّرها (ويبقى الباقي) |

ولا تزال الأسماء القديمة `screenshot` و`tap` و`swipe` و`key` و`crop_template` و`find_template` و`devices`
تعمل ككنى للأسماء الجديدة.

### قواعد النداءات

- **الإحداثيات كسور 0..1** من عرض الشاشة وارتفاعها (والمنتصف `0.5, 0.5`)؛ والعددان الصحيحان
  `0` و`1` كسران أيضًا. والبكسلات مع `"units": "px"` فقط. والمناطق `[x, y, w, h]` بالكسور.
- **يُسمّى الروبوت بالمعرّف `id`** من ملف التعريف؛ والمجلّد مطلوب في `bot_create` و`bot_add` فقط.
- **الأخطاء** تصل بالشكل `{code, message, hint, next}` — انظر [08-errors.md](08-errors.md).
- ولا يمكن تعديل ملفّات الروبوت إلّا داخل مجلّده وبالامتدادات
  `.py .json .md .txt .toml .yaml .yml .ini .cfg` فقط، وحتى 256 كيلوبايت؛ وقبل كلّ كتابة تذهب النسخة
  السابقة إلى `.astra-history/` (ويعيدها `bot_undo`).

وترتيب العمل الذي يقترحه الخادم على النموذج بنفسه (`instructions`، والموجّهان `new_bot` و`fix_bot`):

```
astra_status → bot_create → phone_screenshot → cv_crop → cv_find → bot_write/bot_edit
             → bot_start  → bot_logs(since)  → bot_edit → bot_reload
```

والتوثيق والأمثلة داخل الخادم: الموارد `astra://docs/<topic>` و`astra://examples/<name>/<file>`
(والنصّ نفسه عبر `docs_read`).
والدليل الإنجليزي هناك أيضًا: `docs_read(topic, lang="en")` أو الموارد `astra://docs/en/<topic>`
(ويقبل الموجّهان `new_bot` و`fix_bot` الوسيط `lang` نفسه).

ومثال على مهمّة للنموذج: «اصنع روبوتًا يأخذ المكافأة اليومية: التقط لقطة شاشة، واقتطع الزرّ،
وأكمل main.py، وشغّله وافحص السجلّ».

وفي Astra Qt ستكون الأدوات نفسها في خادم MCP الخاصّ به ("Settings" (الإعدادات) → MCP)؛ ولا تزال المجموعتان مختلفتين.

## السجلّ المفصّل

يُظهر `astra-bot run -v` مخرجات `print()` وكلّ ما يكتبه الروبوت إلى stderr. والمتغيّر `ASTRA_BOT_DEBUG=1`
يفعّل مستوى `debug` في `self.log`.
