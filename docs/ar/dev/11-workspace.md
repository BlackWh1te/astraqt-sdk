# مساحة العمل: الأبطال والطابور والسجلّ والتسجيلات

تحتاج إلى **Astra Qt 1.5.0** و**SDK 1.3.0**. أنت تصف الروبوت ببيانات في `astra-bot.json`، والمستخدم يقوده
داخل Astra Qt: فليس للروبوت نافذة ولا صفحة وب ولا خادم خاصّ به. وقواعد البروتوكول الدقيقة في
[WORKSPACE.md](../../en/WORKSPACE.md)، والمثال الجاهز هو `examples/workspace-demo`.

## ماذا ينال المستخدم

| التبويب | من أين يأتي |
|---|---|
| "Overview" (نظرة عامّة) | موجود لدى الجميع: التقدّم والإطارات والتأخير والمعاينة مع مناطقك وحقول `status_fields` |
| "Heroes" (الأبطال) (أو اسم من عندك) | `workspace.collections` + `self.collections[...].update()` |
| "Queue" (الطابور) | `workspace.series` + `self.series` |
| "Settings" (الإعدادات) | `settings`، وموجود لدى الجميع |
| "Images" (الصور) | `icon` و`cover` وصور الأبطال والأوضاع؛ وللمستخدم أن يستبدل أيًّا منها |
| "History" (السجلّ) | الجلسات موجودة لدى الجميع، والمباريات تأتي من `self.series` |
| "Journal" (اليوميّة) و"Recordings" (التسجيلات) | موجودان لدى الجميع، ولا تلزم شيفرة |

## أقصر روبوت فيه طابور

```python
from astra_bot import Bot, run

class Arena(Bot):
    def loop(self):
        job = self.series.next()              # ينتظر أثناء التوقّف المؤقّت؛ وNone — بلغ الهدف أو نفد الطابور
        if job is None:
            return False
        self.open_hero(job.hero)              # شيفرتك أنت: اختر job.hero والوضع job.mode
        self.find_match()                     # البحث؛ وإن أُلغي — فاكتفِ بالعودة، فالمباراة لم تبدأ
        with self.series.match(job, id=self.read_match_id()) as match:
            while (result := self.see_result()) is None:
                self.play_step(job)
            match.result(result, trophies=self.see_trophies())

if __name__ == "__main__":
    run(Arena)
```

```json
"workspace": {
  "version": 1,
  "collections": [ { "id": "heroes", "title": "الأبطال", "singular": "بطل", "source": "data/heroes.json",
    "fields": [ { "key": "level", "label": "المستوى", "type": "int", "role": "level" },
                { "key": "trophies", "label": "الكؤوس", "type": "int", "role": "trophies" } ] } ],
  "series": { "collection": "heroes", "goals": ["matches", "wins", "trophies", "time"] }
}
```

## البرنامج يحسب المباريات

- الدالّة `self.series.next()` — «بمن نلعب تاليًا». وهي تفحص الهدف والطابور والتوقّف بعد المباراة والمراجعة.
- والكتلة `with self.series.match(job, id=...)` — بداية مباراة واحدة ونهايتها. ويجب أن يكون `id` خاصًّا بكلّ مباراة:
  رقم المعركة من اللعبة، أو `run-number`. ومن دون `id` تختلق حزمة SDK واحدًا، لكن عندها لا يمكن متابعة
  هذه المباراة بعينها بعد انهيار الروبوت.
- والدالّة `match.result("win" | "loss" | "draw" | "unknown", trophies=8)`. وشاشة النتيجة تظهر في إطارات كثيرة: فأرسلها
  كم شئت، وتُحسب مرّة واحدة. وإن لم تتعرّف عليها — فقل `"unknown"` بصدق: عندها تتوقّف السلسلة، ويضبط المستخدم النتيجة بنفسه.
- وتُعيد `match.result(...)` و`report(...)` جواب البرنامج: `counted` أو `duplicate` أو `conflict` (نتيجة أخرى
  مسجّلة بالفعل) أو `goal_reached` أو `hold` أو `progress`.
- والدالّة `match.cancel("device_lost")` — سقطت المباراة ولا تُحسب. وإن خرجت من كتلة `with` بخطأ أو بـ "Stop" (إيقاف)، ألغتها حزمة SDK بنفسها.
- والخروج من `with` بلا نتيجة وبلا إلغاء مثل `"unknown"`.
- والدالّة `self.series.report(id, result)` — أرسل نتيجة لاحقًا، لمباراة انقطعت في التشغيل السابق مثلًا
  (`self.series.open_match`).

## الأبطال

```python
self.collections["heroes"].update({"ember": {"level": 9, "trophies": 512}}, source="screen")
```

أرسل ما قرأته فقط. والحقل الذي لا يُعرف عنه شيء يعرضه البرنامج شرطةً لا صفرًا. وعدد المباريات
ونسبة الفوز يحسبهما البرنامج من السجلّ.

## ملفّات السلوك

```python
class Arena(Bot):
    profiles = {"calm": CalmStyle, "bold": BoldStyle}   # أصناف عادية من الروبوت
    def play_step(self, job):
        self.behaviour().step(self)                     # كائن الملف المختار لهذه المباراة
```

ويُنشأ الكائن مرّة واحدة في كلّ تشغيل: `CalmStyle()`، أو `CalmStyle(bot)` إن كان المُنشئ يحتاج الروبوت. وفي ملف
التعريف يحمل `workspace.profiles` المعرّفات `id` نفسها. ولا يمرّر البرنامج إلّا `id`: فلا يمكن استخدامه لتحميل
شيفرة غيرك أو تشغيلها.

## مناطق التعرّف والإجراءات

```python
self.regions([{"label": "كرة", "x": .41, "y": .30, "w": .05, "h": .08, "score": .93}])   # تُرى في "Overview"

def on_action(self, action):                 # زرّ من workspace.actions
    if action.id == "scan_heroes":
        return f"قُرئ من الأبطال: {self.scan()}"   # سيرى المستخدم هذا النصّ
```

وتختفي المربّعات وحدها بعد 1.5 ثانية (`ttl_ms`). وتُعيد `regions()` القيمة `False` إذا تُخطّيت هذه المجموعة: لكثرتها في الثانية.

## إصبعان في آن واحد

```python
with self.device.finger(0, (0.2, 0.75)) as move, self.device.finger(1, (0.85, 0.75)) as aim:
    move.move((0.25, 0.70))
    aim.move((0.80, 0.60))
```

الخروج من كتلة `with` يرفع الإصبع حتى عند حدوث خطأ، وأمّا عند التوقّف المؤقّت و"Stop" وفقدان الجهاز فالبرنامج
يفعل ذلك بنفسه. وإن حصل توقّف في الأثناء: تنتظر حزمة SDK وتضع الإصبع من جديد عند `move` التالية. وتحتاج
هاتفًا أو محاكيًا مفتوحًا في Astra Qt، أو الشاشة التجريبية؛ وعبر ADB وحده يعمل إصبع واحد فقط. والحركات: حتى 120 في الثانية لها جميعًا.

وإذا غطّى تطبيق آخر اللعبة (مكالمة أو إشعار)، انتظرت حزمة SDK عودتها ولم تضغط شيئًا.

ويمكن أن تكون الإطارات والأصابع في خيوط مختلفة: فالإطار البطيء لا يعطّل اللمسات.

## أكثر من أربعة إطارات في الثانية

اكتب `"screen": { "max_fps": 15 }` في ملف التعريف، وحتى 30. واطلب بقدر ما تستطيع معالجته. والمعدّل الحقيقي والتأخير
معروضان في "Overview". وعلى شاشة ساكنة لا يرسل الهاتف إطارات جديدة: فيصل آخر إطار متأخّرًا بـ 150–500 ملي ثانية.

## بلا هاتف: الشاشة التجريبية

اختر الجهاز "Demo screen" (الشاشة التجريبية) أو شغّل `astra-bot run . --demo --goal matches:10`. ومع سيناريو من عندك
(`workspace.demo`) تصير لعبة بسيطة: شاشات وأزرار وعصيّ ونتائج مباريات. افحص عليها كلّ ما يصعب التقاطه
على الجهاز الحقيقي: `"results": ["win", "unknown", "lost", "cancel"]`، والزرّان "Minimise the game" (صغّر اللعبة) و"Disconnect" (اقطع الاتّصال)، والأحجام 1600×900 و1600×896 و1920×1080.

## شبكة عصبية في .venv خاصّة بك

يشغّل Astra Qt الروبوت من `.venv` الموجودة في مجلّده إن وُجدت. وعندها لا تشارك نسخة Python المدمجة (3.12 وnumpy وOpenCV وحزمة SDK).

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install astraqt-sdk onnxruntime-directml
```

| Python | onnxruntime-directml |
|---|---|
| 3.11, 3.12, 3.13, 3.14 | 1.24.4 |
| 3.10 | 1.23.0 |

- ثبّت حزمة **واحدة** فقط: فالحزمتان `onnxruntime-directml` و`onnxruntime` تطمس إحداهما الأخرى. والمعالج موجود في كلتيهما.
- واكتب `import onnxruntime` قبل `numpy` و`cv2` و`astra_bot`: فالمكتبة تبحث عن ملف `DirectML.dll` الخاصّ بها بجوارها.
- وتحتاج DirectML إلى `enable_mem_pattern = False` وإلى الوضع التتابعي.
- والبديل هو الشيفرة نفسها بمزوّد آخر:

```python
import onnxruntime as ort

def session(path):
    options = ort.SessionOptions()
    options.enable_mem_pattern = False
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    for providers in (["DmlExecutionProvider", "CPUExecutionProvider"], ["CPUExecutionProvider"]):
        try:
            return ort.InferenceSession(path, options, providers=providers)
        except Exception:                      # لا بطاقة رسوميات فيها DirectX 12، أو الذاكرة مشغولة
            continue
    raise RuntimeError("لم يُحمَّل النموذج لا على بطاقة الرسوميات ولا على المعالج")
```

حمّل النموذج في `on_start`: فأمام الروبوت 20 ثانية ليصبح `ready`، فلا تحمّله على مستوى الوحدة. و`.venv` لا تصلح
للكتالوج: فالروبوتات المعتمدة تعمل على نسخة Python المدمجة، فاتّفق معنا على المكتبات مسبقًا.

## أين تعيش البيانات

- الخاصّية `self.data_dir` — مجلّد الروبوت، اكتب فيه ما شئت.
- والسجلّ والطابور والصور المستبدلة واليوميّة وقائمة التسجيلات ملك للبرنامج وتعيش منفصلة؛ ولا يراها
  الروبوت. ولا يمسّها تحديث الروبوت. ولا يُرسل شيء منها إلى أيّ مكان.
- وقيم `secret` تُخزَّن مشفّرة، وتعرض اليوميّة `•••` بدلًا منها.
