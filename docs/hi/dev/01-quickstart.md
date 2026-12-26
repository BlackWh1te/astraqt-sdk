# क्विक स्टार्ट

## 1. इंस्टॉल

आपको Python 3.10 या उससे नया चाहिए और एक फ़ोन जिसमें USB डीबगिंग चालू हो (या एमुलेटर: BlueStacks, LDPlayer, MuMu…)।

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install astraqt-sdk          # ऑफ़लाइन: डेवलपर किट की .whl फ़ाइल (sdk फ़ोल्डर)
astra-bot info                   # वर्शन, adb मिला या नहीं
astra-bot devices                # आपका फ़ोन device हालत में दिखना चाहिए
```

SDK `adb` खुद ढूँढ़ लेता है: Astra Qt के पास, Android SDK में, PATH में। अगर नहीं मिला, तो
`--adb path\to\adb.exe` से उसका रास्ता बताएँ।

## 2. नया बॉट

```powershell
astra-bot new nick.coin-farm --game com.example.game
```

आपको `coin-farm` फ़ोल्डर मिलता है:

```
coin-farm/
  astra-bot.json   मैनिफ़ेस्ट: नाम, सेटिंग्स, मोड, अनुमतियाँ
  main.py          बॉट का कोड
  README.md        यूज़र्स के लिए विवरण
  templates/       बटनों की तस्वीरें, जिन्हें स्क्रीन पर ढूँढ़ना है
```

`id` (`nick.coin-farm`) बॉट का अनोखा नाम है: `author.name`, लैटिन अक्षर, अंक, `. - _`।
गेम का पैकेज (`com.example.game`) आप Google Play पर गेम के पेज के पते में देख सकते हैं।

## 3. बटन का टेम्पलेट

```powershell
astra-bot shot -o shots\game.png                                   # स्क्रीनशॉट
astra-bot crop shots\game.png 840 1630 400 120 -o coin-farm\templates\button.png
```

`X Y W H` यानी स्क्रीनशॉट के पिक्सेल में बटन का ऊपर-बाएँ कोना, चौड़ाई और ऊँचाई।
इन्हें पढ़ने के लिए Paint सुविधाजनक है: माउस को कोने पर रखें और कोऑर्डिनेट विंडो के नीचे दिख जाएँगे।
`crop` आपको स्क्रीनशॉट का बेस साइज़ बता देगा: उसे मैनिफ़ेस्ट के `screen` में लिखें, फिर टेम्पलेट
दूसरे रेज़ोल्यूशन वाले फ़ोन के लिए खुद को ढाल लेंगे।

## 4. कोड

```python
from astra_bot import Bot, run, vision

class CoinFarm(Bot):
    def loop(self):
        frame = self.device.frame()                       # ताज़ा फ़्रेम
        button = vision.find(frame, "templates/button.png")
        if button:
            self.device.tap(button)                       # जो मिला, उसके बीच में टैप
            self.status("टैप कर रहा हूँ", done=self.counter("done", 1))
        self.sleep(self.settings["delay"])                # रुकना; "Stop" (रोकें) इसे तुरंत तोड़ देता है

if __name__ == "__main__":
    run(CoinFarm)
```

## 5. उसे चलाना

```powershell
astra-bot run coin-farm                         # रोकने के लिए Ctrl+C
astra-bot run coin-farm --set delay=0.5 -v      # एक सेटिंग और विस्तार वाला लॉग (print() भी दिखता है)
```

## 6. Astra Qt के अंदर

"Bots" (बॉट्स) → "My bots" (मेरे बॉट) → "+ Add bot" (बॉट जोड़ें) → `coin-farm` फ़ोल्डर चुनें। बॉट को "TEST" बैज, मैनिफ़ेस्ट से
सेटिंग्स का फ़ॉर्म, लॉग और स्टेटस मिलता है। प्लान के हिसाब से टेस्ट बॉट: Basic 1, Plus 2, Pro 3, Max 5।

## आगे

- फ़ोन को छोड़ दें और बॉट को रिकॉर्डिंग पर चलाएँ: [टूल](04-tools.md)।
- MCP के ज़रिए AI मॉडल के साथ मिलकर डीबग करें: [टूल → MCP](04-tools.md#mcp)।
- उसे प्रकाशित करें: [प्रकाशन](06-publishing.md)।
