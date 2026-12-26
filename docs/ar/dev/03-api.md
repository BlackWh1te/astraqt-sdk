# واجهة الروبوت البرمجية

```python
from astra_bot import Bot, run, vision, Frame, Match, Point, CallError, Stopped
```

## دورة الحياة

```python
class MyBot(Bot):
    def on_start(self): ...            # مرّة واحدة، قبل أوّل loop()
    def loop(self): ...                # مرارًا وتكرارًا؛ أعِد False لإنهاء التشغيل
    def on_stop(self, reason): ...     # مرّة واحدة في النهاية؛ واللمسات تعمل هنا ما دام الروبوت بلا workspace
    def on_series(self, state): ...    # تغيّر الطابور أو الهدف أو التوقّف المؤقّت (مساحة العمل)
    def on_action(self, action): ...   # ضغط المستخدم زرًّا من workspace.actions
    def on_clip(self, clip): ...       # بدأ تسجيل أو حُفظ
    def on_settings(self, changed): ...# غيّر المستخدم الإعدادات والروبوت يعمل
    def on_ui(self, event): ...        # لمس المستخدم شيئًا في لوحتك (self.ui)
    def on_pause(self): ...            # رفع المستخدم الهاتف
    def on_resume(self): ...           # ثمّ أعاده

if __name__ == "__main__":
    run(MyBot)
```

قيمة `reason` في `on_stop`:

| `reason` | متى |
|---|---|
| `finished` | أعادت `loop()` القيمة False، أو استُدعيت `self.stop()` بلا سبب خاصّ |
| `user` | ضغط المستخدم "Stop" (إيقاف) |
| `licence` | انتهى الترخيص أو سحبه البرنامج |
| `no_hours` / `refused` / `offline` | نفدت ساعات الخطّة / رفض الخادم / لم يُجب الخادم (`NoHours`) |
| `device_lost` | فُصل الهاتف أو المحاكي |
| `app_exit` | البرنامج Astra Qt يُغلق |
| `host_gone` | اختفى البرنامج: أُغلق `stdin` الخاصّ بالروبوت |
| `stop` | أغلق المضيف الإدخال (`stopping`): روبوت فيه `workspace` بدأ التوقّف فعلًا |
| `replay_end` | انتهى التسجيل (`astra-bot replay`) |
| `call_failed:<code>` | فشل نداء للمضيف (`CallError`)، مثل `call_failed:timeout` |
| `error:<Exception>` | انهار الروبوت |

ولا تُستدعى `on_stop` أصلًا إذا لم يبدأ التشغيل قطّ: `bad_manifest` و`no_hello` و`bad_protocol`
و`wrong_bot` و`bad_run_kind` و`no_licence`. وتظهر هذه في السجلّ وفي رمز الخروج (`stopped.reason`
في docs/en/PROTOCOL.md).

لدى `on_stop` خمس عشرة ثانية، و`self.sleep()` فيها ينتظر ثانيتين كحدّ أقصى في المرّة. واللمسات تعمل في
الروبوتات التي بلا `workspace` فقط: فمع `workspace` يُغلق الإدخال منذ الثانية الأولى من الإيقاف وتتجاهلها
حزمة SDK. ولم يعد الاستثناء الخارج من `on_stop` (ومنه `self.stop()`) يفسد نهاية التشغيل: تكتب حزمة SDK
سطرًا في السجلّ وتُنهي العمل كما ينبغي.

وما دام المستخدم ممسكًا بالهاتف (توقّف مؤقّت)، تنتظر اللمسات ولا ينتهي `self.sleep()` — وسيتابع
الروبوت من الموضع نفسه. ولا يلزمك فعل شيء حيال ذلك.

## ماذا يمنحك self

| | |
|---|---|
| `self.device` | الشاشة والإدخال |
| `self.screen` | إحداثيات هاتفك وقوالبه على أيّ شاشة ([الشاشات](13-any-screen.md)) |
| `self.app` | أدوات Astra Qt: ملفّات التعريف والماكروهات والتسجيل والذكاء الاصطناعي وHUD |
| `self.ui` | لوحاتك الخاصّة في نافذة Astra Qt ([اللوحات](09-ui.md)) |
| `self.bridge` | الجسر إلى لعبتك ([GAME_BRIDGE](../../en/GAME_BRIDGE.md)) |
| `self.settings` | الإعدادات (للقراءة فقط)، `self.settings["rounds"]` |
| `self.mode` | معرّف وضع التشغيل |
| `self.log` | السجلّ: `self.log.info(...)` و`.warning` و`.error`؛ ويظهر في Astra Qt |
| `self.data_dir` | مجلّد لملفّات الروبوت (الحالة والذاكرة المؤقّتة)، يبقى بين التشغيلات |
| `self.manifest` | ملف التعريف بعد تحليله |
| `self.run_kind` | `"test"` أو `"verified"` |
| `self.stopping` و`self.paused` | مؤشّرات الحالة |

## الانتظار والإيقاف

| | |
|---|---|
| `self.sleep(seconds)` | توقّف مؤقّت. استخدمه بدل `time.sleep`: فزرّ "Stop" يقطعه فورًا |
| `self.wait_until(function, timeout, interval=0.25)` | انتظر حتى تُعيد الدالّة قيمة صادقة؛ `True`/`False` |
| `self.wait_for(template, timeout=10, threshold=0.85, region=None)` | انتظر ظهور صورة؛ `Match` أو `None` |
| `self.tap_template(template, timeout=0)` | ابحث والمس؛ و`True` إن لمس |
| `self.stop(reason="finished")` | أنهِ التشغيل من الشيفرة |
| `self.thread(function, *args, name=None)` | عملك الخاصّ في خيط منفصل؛ ويُعيد `Thread` |

يقوم الإيقاف على الاستثناء `Stopped`: فهو يخرج من `sleep` ومن اللمسات عندما يضغط المستخدم
"Stop". وهو مثل `KeyboardInterrupt` لا يرث من `Exception`، فلن تلتقطه `try/except Exception` في
شيفرتك. لا تكتب `except:` مجرّدة، والتقط أخطاء الجهاز بـ `except CallError`.

### خيوطك الخاصّة

يبدأ `self.thread(self.watch_chat)` خيطًا في الخلفية: يمرّ "Stop" خلاله بهدوء (فاستثناء `Stopped` بداخله
ينهي الخيط ببساطة)، وأمّا أيّ خطأ آخر فيُكتب في السجلّ مع أثر التتبّع دون إنهاء التشغيل. والخطّافات
(`on_settings` و`on_ui` و`on_series` و`on_action` و…) تعمل دائمًا في خيط `loop()`، فلا يلزمك قفل أيّ شيء
بنفسك؛ وفي خيط الخلفية يعمل `self.sleep()` والإدخال كالمعتاد ويقطعهما "Stop" بالطريقة نفسها. وقد
ينتظر `Connection.call` (أيّ نداء للمضيف) مهلتين متتاليتين: أوّلًا طابور النداءات، ثمّ الجواب نفسه —
ومع `timeout=15` يصل ذلك إلى 30 ثانية.

## الحالة وسجلّ الأحداث

```python
self.status("يعمل", coins=120, runs=3)    # سطر الحالة + حقول البطاقة
self.event("drop", "سقط سيف", rarity="epic")   # سطر في سجلّ الأحداث
self.counter("coins", 5)                  # عدّاد بسيط: +5، ويُعيد المجموع
self.preview(image)                       # صورة على البطاقة (إطار فيه مربّعاتك)
```

ويمكنك استدعاء `status` كثيرًا: فحزمة SDK ترسله خمس مرّات في الثانية على الأكثر. وأمّا `preview`
فلا يكلّف شيئًا ما دام لا أحد ينظر إلى بطاقة الروبوت.

## الجهاز: self.device

### الإطارات

```python
frame = self.device.frame()          # Frame: frame.image (numpy BGR), frame.width, frame.height
frame = self.device.frame(max_side=960)   # أصغر — أسرع في البحث
frame.pixel(100, 200)                # (B, G, R)
piece = frame.crop((x, y, w, h))     # جزء من الإطار: إحداثياته تبدأ من ركن المنطقة
frame.save("debug.png")
```

ويحتفظ الإطار المقتطع بـ `piece.origin` — ركنه العلوي الأيسر ببكسلات الإطار الكامل — ويحوّل
`piece.to_full(hit)` ما عُثر عليه في القطعة إلى إحداثيات الإطار الكامل. ولا تزال `vision.find` على قطعة
تُعيد إحداثيات تلك القطعة: `self.device.tap(piece.to_full(hit))`.

في Astra Qt يصل الإطار خلال 1–10 ملي ثانية (بثّ الشاشة). وفي `astra-bot run` (عبر ADB) يستغرق
0.3–1.5 ثانية حسب دقّة الشاشة: فعلى الشاشات الكبيرة تختار حزمة SDK بنفسها لقطة JPEG سريعة
(و`ASTRA_ADB_CAPTURE=raw` يعطي بكسلات دقيقة لكنّه أبطأ). ولتنقيح الرؤية الحاسوبية التسجيلات
أريح (`astra-bot record` / `replay`).

### الإحداثيات

في كلّ مكان يمكنك تمرير **بكسلات الإطار** (أعداد صحيحة) أو **كسور الشاشة** (أعداد كسرية من 0 إلى 1)
أو `Point` أو `Match`:

```python
self.device.tap(540, 1650)       # بكسلات آخر إطار
self.device.tap(0.5, 0.85)       # كسور: المنتصف عرضًا، و85% ارتفاعًا
self.device.tap(match)           # مركز القالب الذي عُثر عليه
```

### الإدخال

| | |
|---|---|
| `tap(point)` | لمسة |
| `hold(point, ms=600)` | ضغطة طويلة |
| `swipe(from, to, ms=300)` | سحبة |
| `touch("down"/"move"/"up", point, pointer=0)` | لمس متعدّد، أصابع 0–9: هاتف داخل Astra Qt والشاشة التجريبية؛ وعبر ADB الإصبع 0 فقط |
| `with finger(0, point) as f: f.move(point)` | إصبع يرفع نفسه، حتى عند حدوث خطأ ([إصبعان معًا](11-workspace.md#إصبعان-في-آن-واحد)) |
| `release()` | ارفع كلّ الأصابع |
| `key("back")` / `back()` / `home()` | أزرار أندرويد: back وhome وrecents وenter وdel وvolume_up/down وpower |
| `text("hello")` | كتابة نصّ (وعبر ADB حروف لاتينية فقط) |

### التطبيقات وما بقي

| | |
|---|---|
| `foreground()` | حزمة التطبيق الظاهر على الشاشة |
| `game_open()` | هل لعبة ملف التعريف على الشاشة |
| `start_app()` / `stop_app()` | شغّل اللعبة أو أغلقها (حزم `game.packages` فقط) |
| `clipboard(text=None)` | الحافظة (في Astra Qt) |
| `push_file("data/save.json")` | ملف من مجلّد الروبوت إلى `/sdcard/Download` (الإذن `files`) |

## الرؤية الحاسوبية: vision

```python
hit = vision.find(frame, "templates/play.png", threshold=0.85, region=(0, 0.5, 1, 0.5))
hits = vision.find_all(frame, "templates/coin.png", 0.9, max_results=20)
best = vision.find_any(frame, ["templates/ok.png", "templates/ok_pressed.png"])
```

- الصنف `Match`: `x, y, w, h, score, name`، و`match.center`.
- والحقل `region` هو `(x, y, w, h)` بالبكسلات أو بالكسور: ابحث هناك وحده (أسرع وبلا نتائج كاذبة).
  والكسور منطقة أرقامها الأربعة داخل 0..1 وواحد منها على الأقلّ كسري:
  فـ `(0, 0.5, 1, 0.5)` هو النصف السفلي من الإطار. وأمّا الأربعة كأعداد صحيحة فبكسلات: فـ `(0, 0, 1, 1)`
  مساحة 1×1 بكسل. والخلط بينهما مرفوض (فـ `(0, 0.5, 1920, 0.5)` خطأ).
- ويُطابَق ملف PNG الشفّاف بجزئه المعتم: اقتطع الخلفية في محرّر صور.
- وتتحجّم القوالب وحدها إذا كان في ملف التعريف `screen.base_width/base_height`. وإلّا فاستخدم `scale=0.5`.
  ويتبع التحجيم الضلع **القصير** (فحجم واجهة اللعبة يتبع ارتفاع الشاشة): لقطة 2400×1080
  على إطار 1920×1080 معاملها 1.0، وعلى 2560×1440 معاملها 1.333. وإذا كانت نسبة أبعاد الإطار مختلفة
  ولم يُعثر على شيء بذلك المعامل، فستمرّ حزمة SDK مرّة أخيرة بمعامل الضلع الطويل القديم.
- والخيار `gray=True` يبحث بتدرّجات الرمادي (أسرع، ولا يهمّه اللون).

| اللون والشاشة | |
|---|---|
| `find_color(frame, (B,G,R), tolerance=20, region=None)` | مركز بكسلات ذلك اللون، أو `None` |
| `count_color(...)` | كم عدد تلك البكسلات |
| `color_near(frame, point, (B,G,R), tolerance)` | هل اللون عند تلك النقطة قريب بما يكفي؟ |
| `bar_fill(frame, region, (B,G,R))` | كم امتلأ شريط HP/MP: 0..1 |
| `diff(a, b, region)` / `changed(a, b)` | هل تغيّرت الشاشة |

الألوان في OpenCV هي **B, G, R**، لا RGB.

وأمّا النصّ فأضف له أيّ مكتبة OCR (مثل `rapidocr`).

## أدوات Astra Qt: self.app

| | الإذن |
|---|---|
| `profile_keys()` | `app.profile` — أزرار ملف تعريف التحكّم باللعبة |
| `press_key("Q")` | `app.profile` — اضغطه كأنّه من لوحة المفاتيح |
| `macros()` و`run_macro(id)` | `app.macros`؛ وغير متاح بعد: يجيب Astra Qt 1.3.1 بـ `unsupported` |
| `record("save_replay", seconds=30)` | `app.record` — احفظ ثواني الفيديو الأخيرة |
| `ai_ask("ماذا على الشاشة؟")` | `app.ai`؛ وغير متاح بعد: يجيب Astra Qt 1.3.1 بـ `unsupported` |
| `hud([{"kind": "box", "x":.., "y":.., "w":.., "h":.., "text": "وحش"}])` | `app.ui` — أشكال فوق نافذة الهاتف |
| `notify("تمّ", "جُمعت 100")` | — إشعار في شريط المهامّ |

وفي `astra-bot run` تجيب كلّها (عدا `notify` و`hud`) بـ `CallError("unsupported")`: افحصها داخل Astra Qt.

## المفاتيح والفأرة: self.keys وself.mouse

يستطيع الروبوت أن يلعب بالأزرار نفسها التي يلعب بها الإنسان: بالمفاتيح وحركة الفأرة بدل الإحداثيات. وموضع كلّ زرّ
على الشاشة مكتوب في **تخطيط**. وهو ملف تعريف تحكّم عادي من Astra Qt: ضع الأزرار في المحرّر
(Ctrl+Shift+K) وانسخ ملف التعريف إلى مجلّد الروبوت.

```json
"permissions": ["app.profile"],
"layout": "layout.json"
```

```python
self.keys.press("Q")                    # اضغط ثمّ أفلت
self.keys.hold("W", 1.5)                # أمسك ثانية ونصفًا
with self.keys.held("W", "Shift"):      # أمسك ما دامت الكتلة تعمل
    self.mouse.move(400, 0)             # وأدِر الكاميرا يمينًا في الوقت نفسه
    self.mouse.click("left")            # أزرار الفأرة: left وright وmiddle وback وforward
self.mouse.move(0, -150, ms=300)        # بسلاسة إلى الأعلى في 0.3 ثانية
```

- من دون `layout` يُؤخذ ملف التعريف الذي اختاره المستخدم في صفحة “Controls” (التحكّم)، لكن على الجهاز “Phone in Astra
  Qt” (الهاتف داخل Astra Qt) وحده. وبتخطيط خاصّ به لا يعتمد الروبوت على ما أسنده المستخدم إلى المفاتيح ويعمل على أيّ جهاز.
- والحقل `self.keys.names` — مفاتيح التخطيط وتسمياتها، و`self.keys.source` — `"bot"` أو `"user"`، و`self.keys.reload()`
  يقرؤه من جديد.
- والدالّة `mouse.move(dx, dy)`: `dx` إلى اليمين و`dy` إلى الأسفل. والوحدة بكسل من حركة الفأرة في نافذة هاتف عرضها 1920 بكسل
  عند حساسية 1.0. ولا تهمّ الحساسية ولا DPI ولا حجم النافذة ولا كونها نشطة: فالأمر الواحد
  يعطي الدورة نفسها دائمًا. ومن دون `ms` تكون السرعة 3750 وحدة في الثانية.
- والمفاتيح والفأرة لمسات، فينطبق عليها ما ينطبق على اللمسات: التوقّف المؤقّت، و“Stop”، وتطبيق آخر على الشاشة، وحدّ 120
  حركة في الثانية. وكلّ ما أُمسك يُفلت في نهاية الكتلة، وبعد أيّ خطأ، وعند توقّف الروبوت.
- المدعوم: زرّ عادي، وضغطة مزدوجة ومتعدّدة، وسحبة، وعصا توجيه، ونظر بالفأرة، ومفتاح أندرويد (وعلى الهاتف داخل
  Astra Qt فقط Back وHome). وأمّا التصويب (`KMT_AIM`) والماكروهات فتعمل في ملف تعريف المستخدم وحده.
- وعلى محاكٍ عبر ADB هناك إصبع واحد: فمفتاح ونظر في الوقت نفسه يعطيان `CallError("busy")`.
- والتخطيط ليس إذنًا باللعب بغير إنصاف: فالتصويب التلقائي وتعويض الارتداد في الأوضاع التنافسية تمنعها
  [القواعد](07-rules.md)، ولن يُقبل روبوت كهذا في الكتالوج.

وهناك روبوت جاهز هو `examples/keys-demo`، ولا يحتاج هاتفًا. وبقي `self.app.press_key()` القديم كما كان.

## اللوحات: self.ui

```python
self.panel = (self.ui.panel("main", "النقّار")
              .toggle("farm", "الجمع", True)
              .slider("speed", "التوقّف، ث", 1.0, min=0.2, max=5.0, step=0.1)
              .button("reset", "تصفير")
              .log("log", 6))
self.panel.show()                       # False — هذا المضيف لا يرسم اللوحات، والروبوت يتابع
self.panel.append("log", "اللفّة 12")      # سطر واحد في سجلّ اللوحة
self.sleep(self.panel["speed"])         # قيمة المزلاج
```

وتصل الضغطات والتغييرات في `on_ui(event)`: `event.panel` و`event.id` و`event.event` (`change` أو
`click`) و`event.value`. ويحتاج ذلك الإذن `app.ui`. التفاصيل: [لوحات الروبوت](09-ui.md).

## الأخطاء

الرمز `CallError.code`: `bad_params` و`not_permitted` و`not_foreground` و`rate_limited` (أكثر من 30
إجراءً في الثانية) و`paused` و`device_lost` و`timeout` و`unsupported` و`internal`. ويعني `DeviceLost` أنّ
الهاتف فُصل. والاستثناء غير المعالَج يوقف الروبوت برمز خروج 1 وأثر تتبّع كامل في السجلّ.
