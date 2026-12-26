# البداية السريعة

## 1. التثبيت

تحتاج إلى Python 3.10 أو أحدث وإلى هاتف مفعّل فيه تصحيح أخطاء USB (أو محاكٍ: BlueStacks أو LDPlayer أو MuMu…).

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install astraqt-sdk          # دون اتصال: ملف .whl من عدّة المطوّر (مجلّد sdk)
astra-bot info                   # الإصدار، وهل عُثر على adb
astra-bot devices                # يجب أن يكون هاتفك في حالة device
```

تعثر حزمة SDK على `adb` بنفسها: بجوار Astra Qt، وفي Android SDK، وفي PATH. وإن لم تجده
فدُلّها عليه بالخيار `--adb path\to\adb.exe`.

## 2. روبوت جديد

```powershell
astra-bot new nick.coin-farm --game com.example.game
```

ستحصل على مجلّد `coin-farm`:

```
coin-farm/
  astra-bot.json   ملف التعريف: الاسم والإعدادات والأوضاع والأذونات
  main.py          شيفرة الروبوت
  README.md        وصف للمستخدمين
  templates/       صور الأزرار المطلوب البحث عنها على الشاشة
```

الحقل `id` (`nick.coin-farm`) هو الاسم الفريد للروبوت: `author.name`، حروف لاتينية وأرقام و`. - _`.
وأمّا حزمة اللعبة (`com.example.game`) فتجدها في عنوان صفحة اللعبة على Google Play.

## 3. قالب لزرّ

```powershell
astra-bot shot -o shots\game.png                                   # لقطة شاشة
astra-bot crop shots\game.png 840 1630 400 120 -o coin-farm\templates\button.png
```

القيم `X Y W H` هي الركن العلوي الأيسر وعرض الزرّ وارتفاعه ببكسلات لقطة الشاشة.
وبرنامج Paint وسيلة مريحة لقراءتها: ضع الفأرة على ركن فتظهر الإحداثيات أسفل النافذة.
وسيخبرك الأمر `crop` بالحجم الأساسي للقطة: اكتبه في `screen` داخل ملف التعريف، عندها تتكيّف
القوالب وحدها مع الهواتف ذات الدقّة المختلفة.

## 4. الشيفرة

```python
from astra_bot import Bot, run, vision

class CoinFarm(Bot):
    def loop(self):
        frame = self.device.frame()                       # إطار جديد
        button = vision.find(frame, "templates/button.png")
        if button:
            self.device.tap(button)                       # المس مركز ما عُثر عليه
            self.status("جارٍ اللمس", done=self.counter("done", 1))
        self.sleep(self.settings["delay"])                # توقّف مؤقّت؛ يقطعه "Stop" فورًا

if __name__ == "__main__":
    run(CoinFarm)
```

## 5. التشغيل

```powershell
astra-bot run coin-farm                         # Ctrl+C للإيقاف
astra-bot run coin-farm --set delay=0.5 -v      # إعداد وسجلّ مفصّل (يظهر print() أيضًا)
```

## 6. داخل Astra Qt

"Bots" (الروبوتات) → "My bots" (روبوتاتي) → "+ Add bot" (إضافة روبوت) → اختر مجلّد `coin-farm`.
يحصل الروبوت على شارة "TEST" (تجريبي) ونموذج الإعدادات من ملف التعريف والسجلّ والحالة.
الروبوتات التجريبية حسب الخطّة: Basic واحد، وPlus اثنان، وPro ثلاثة، وMax خمسة.

## ثمّ ماذا

- دع الهاتف جانبًا وشغّل الروبوت على تسجيل: [الأدوات](04-tools.md).
- نقّح الخلل مع نموذج ذكاء اصطناعي عبر MCP: [الأدوات → MCP](04-tools.md#mcp).
- انشره: [النشر](06-publishing.md).
