# वर्कस्पेस: हीरो, कतार, इतिहास, रिकॉर्डिंग

आपको **Astra Qt 1.5.0** और **SDK 1.3.0** चाहिए। बॉट का विवरण आप `astra-bot.json` में डेटा से देते हैं, और यूज़र उसे
Astra Qt के अंदर चलाता है: बॉट की अपनी कोई विंडो, कोई वेब पेज और कोई सर्वर नहीं होता। प्रोटोकॉल के पक्के नियम
[WORKSPACE.md](../../en/WORKSPACE.md) में हैं, और एक तैयार उदाहरण `examples/workspace-demo` है।

## यूज़र को क्या मिलता है

| टैब | वह कहाँ से आता है |
|---|---|
| Overview (झलक) | यह सबके पास होता है: प्रगति, फ़्रेम, लेटेंसी, आपके एरिया वाला प्रीव्यू, `status_fields` के फ़ील्ड |
| Heroes (हीरो) (या आपका अपना दिया हुआ नाम) | `workspace.collections` + `self.collections[...].update()` |
| Queue (कतार) | `workspace.series` + `self.series` |
| Settings (सेटिंग्स) | `settings`, यह सबके पास होता है |
| Images (तस्वीरें) | `icon`, `cover`, हीरो और मोड की तस्वीरें; यूज़र इनमें से किसी को भी बदल सकता है |
| History (इतिहास) | सेशन सबके पास होते हैं, मैच `self.series` से आते हैं |
| Journal (जर्नल), Recordings (रिकॉर्डिंग) | ये सबके पास होते हैं, कोड की ज़रूरत नहीं |

## कतार वाला सबसे छोटा बॉट

```python
from astra_bot import Bot, run

class Arena(Bot):
    def loop(self):
        job = self.series.next()              # पॉज़ में इंतज़ार करता है; None — लक्ष्य पूरा हुआ या कतार खत्म हो गई
        if job is None:
            return False
        self.open_hero(job.hero)              # आपका कोड: job.hero और मोड job.mode चुनें
        self.find_match()                     # खोज; रद्द हो गई — बस लौट आएँ, मैच शुरू ही नहीं हुआ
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
  "collections": [ { "id": "heroes", "title": "हीरो", "singular": "हीरो", "source": "data/heroes.json",
    "fields": [ { "key": "level", "label": "लेवल", "type": "int", "role": "level" },
                { "key": "trophies", "label": "ट्रॉफ़ी", "type": "int", "role": "trophies" } ] } ],
  "series": { "collection": "heroes", "goals": ["matches", "wins", "trophies", "time"] }
}
```

## मैच ऐप गिनता है

- `self.series.next()` — "अब किसके साथ खेलना है"। यह लक्ष्य, कतार, मैच के बाद का पॉज़ और जाँच देखता है।
- `with self.series.match(job, id=...)` — एक मैच की शुरुआत और अंत। `id` हर मैच का अपना होना चाहिए: गेम से लड़ाई का
  नंबर, या `run-number`। `id` के बिना SDK खुद एक बना लेता है, पर तब बॉट के क्रैश होने के बाद इसी मैच को आगे
  नहीं बढ़ाया जा सकता।
- `match.result("win" | "loss" | "draw" | "unknown", trophies=8)`। नतीजे की स्क्रीन कई फ़्रेम तक दिखती है: इसे जितनी
  बार चाहें भेजें, गिना एक ही बार जाएगा। पहचान नहीं पाए — तो ईमानदारी से `"unknown"` कहें: सिलसिला रुक जाता है, और यूज़र नतीजा खुद डाल देता है।
- `match.result(...)` और `report(...)` ऐप का जवाब लौटाते हैं: `counted`, `duplicate`, `conflict` (कोई दूसरा नतीजा पहले से
  दर्ज है), `goal_reached`, `hold`, `progress`।
- `match.cancel("device_lost")` — मैच बीच में टूट गया और गिना नहीं जाएगा। अगर आप `with` से किसी एरर के ज़रिए या "Stop" (रोकें) से निकलते हैं, तो SDK उसे खुद रद्द कर देता है।
- `with` से बिना नतीजे और बिना रद्द किए निकलना वही है जो `"unknown"` है।
- `self.series.report(id, result)` — नतीजा बाद में भेजना, जैसे ऐसे मैच के लिए जो पिछले रन में बीच में टूट गया था
  (`self.series.open_match`)।

## हीरो

```python
self.collections["heroes"].update({"ember": {"level": 9, "trophies": 512}}, source="screen")
```

सिर्फ़ वही भेजें जो आपने पढ़ा है। जिस फ़ील्ड के बारे में कुछ पता न हो, उसे ऐप शून्य की जगह एक डैश की तरह दिखाता है। मैचों की
गिनती और जीत का प्रतिशत ऐप इतिहास से खुद गिन लेता है।

## बर्ताव के प्रोफ़ाइल

```python
class Arena(Bot):
    profiles = {"calm": CalmStyle, "bold": BoldStyle}   # बॉट की आम क्लासें
    def play_step(self, job):
        self.behaviour().step(self)                     # इस मैच के लिए चुना गया प्रोफ़ाइल ऑब्जेक्ट
```

ऑब्जेक्ट हर रन में एक बार बनता है: `CalmStyle()`, या `CalmStyle(bot)` अगर कंस्ट्रक्टर को बॉट चाहिए। मैनिफ़ेस्ट के
`workspace.profiles` में वही `id` होते हैं। ऐप सिर्फ़ `id` भेजता है: इससे किसी और का कोड लोड या चलाया नहीं
जा सकता।

## पहचान के एरिया और एक्शन

```python
self.regions([{"label": "गेंद", "x": .41, "y": .30, "w": .05, "h": .08, "score": .93}])   # "Overview" में दिखते हैं

def on_action(self, action):                 # workspace.actions का कोई बटन
    if action.id == "scan_heroes":
        return f"जितने हीरो पढ़े: {self.scan()}"   # यूज़र को यही टेक्स्ट दिखेगा
```

बॉक्स 1.5 s के बाद खुद गायब हो जाते हैं (`ttl_ms`)। जब यह सेट छोड़ दिया गया हो, तो `regions()` `False` लौटाता है: एक सेकंड में बहुत ज़्यादा।

## एक साथ दो उँगलियाँ

```python
with self.device.finger(0, (0.2, 0.75)) as move, self.device.finger(1, (0.85, 0.75)) as aim:
    move.move((0.25, 0.70))
    aim.move((0.80, 0.60))
```

`with` से निकलते ही उँगली एरर पर भी छूट जाती है, और पॉज़ पर, "Stop" पर और डिवाइस का कनेक्शन टूटने पर ऐप यह खुद कर
देता है। बीच में पॉज़: SDK इंतज़ार करता है और अगले `move` पर उँगली फिर से नीचे रख देता है। इसके लिए Astra Qt में खुला
फ़ोन या एमुलेटर चाहिए, या डेमो स्क्रीन; सीधे ADB पर सिर्फ़ एक उँगली चलती है। हरकतें: सबकी मिलाकर 120 प्रति सेकंड तक।

अगर कोई दूसरा ऐप गेम को ढक ले (कोई कॉल, कोई नोटिफ़िकेशन), तो SDK उसके हटने का इंतज़ार करता है और कुछ नहीं दबाता।

फ़्रेम और उँगलियाँ अलग-अलग थ्रेड में रह सकती हैं: धीमा फ़्रेम छुअन को नहीं रोकता।

## एक सेकंड में चार से ज़्यादा फ़्रेम

मैनिफ़ेस्ट में `"screen": { "max_fps": 15 }`, 30 तक। उतने ही माँगें जितने आप संभाल सकें। असली रफ़्तार और लेटेंसी
"Overview" पर दिखती है। स्थिर स्क्रीन पर फ़ोन कोई नया फ़्रेम नहीं भेजता: आखिरी फ़्रेम 150–500 ms बाद आता है।

## बिना फ़ोन के: डेमो स्क्रीन

"Demo screen" (डेमो स्क्रीन) डिवाइस चुनें या `astra-bot run . --demo --goal matches:10` चलाएँ। अपनी एक स्क्रिप्ट
(`workspace.demo`) के साथ यह एक आसान-सा गेम है: स्क्रीन, बटन, स्टिक, मैच के नतीजे। जो चीज़ें असली खेल में पकड़ना मुश्किल
है, वे सब इसी पर जाँचें: `"results": ["win", "unknown", "lost", "cancel"]`, "Minimise the game" (गेम छोटा करें) और "Disconnect" (कनेक्शन तोड़ें) बटन, साइज़ 1600×900, 1600×896, 1920×1080।

## अपने .venv में न्यूरल नेटवर्क

जब बॉट के फ़ोल्डर में `.venv` हो, तो Astra Qt उसी से बॉट शुरू करता है। तब अंदर बना हुआ Python (3.12, numpy, OpenCV, SDK) इसमें कोई हिस्सा नहीं लेता।

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install astraqt-sdk onnxruntime-directml
```

| Python | onnxruntime-directml |
|---|---|
| 3.11, 3.12, 3.13, 3.14 | 1.24.4 |
| 3.10 | 1.23.0 |

- **सिर्फ़ एक ही** पैकेज इंस्टॉल करें: `onnxruntime-directml` और `onnxruntime` एक-दूसरे के ऊपर लिख जाते हैं। CPU दोनों में है।
- `numpy`, `cv2` और `astra_bot` से पहले `import onnxruntime` करें: यह लाइब्रेरी अपनी `DirectML.dll` अपने पास ढूँढ़ती है।
- DirectML को `enable_mem_pattern = False` और सिलसिलेवार मोड चाहिए।
- फ़ॉलबैक वही कोड है, बस दूसरे प्रोवाइडर के साथ:

```python
import onnxruntime as ort

def session(path):
    options = ort.SessionOptions()
    options.enable_mem_pattern = False
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    for providers in (["DmlExecutionProvider", "CPUExecutionProvider"], ["CPUExecutionProvider"]):
        try:
            return ort.InferenceSession(path, options, providers=providers)
        except Exception:                      # DirectX 12 वाला कोई ग्राफ़िक्स कार्ड नहीं, या मेमोरी व्यस्त है
            continue
    raise RuntimeError("मॉडल न ग्राफ़िक्स कार्ड पर लोड हुआ, न प्रोसेसर पर")
```

मॉडल `on_start` में लोड करें: बॉट के पास `ready` के लिए 20 सेकंड होते हैं, इसलिए मॉड्यूल के स्तर पर नहीं। कैटलॉग के
लिए `.venv` ठीक नहीं है: वेरिफ़ाइड बॉट अंदर बने हुए Python पर चलते हैं, इसलिए लाइब्रेरी पहले से हमसे तय कर लें।

## डेटा कहाँ रहता है

- `self.data_dir` — बॉट का फ़ोल्डर, उसमें जो चाहे लिखें।
- इतिहास, कतार, बदली हुई तस्वीरें, जर्नल और रिकॉर्डिंग की सूची ऐप की हैं और अलग रहती हैं; बॉट उन्हें नहीं देखता।
  बॉट का अपडेट उन्हें नहीं छूता। इनमें से कुछ भी कहीं नहीं भेजा जाता।
- `secret` वैल्यू एन्क्रिप्ट करके रखी जाती हैं, और जर्नल में उनकी जगह `•••` दिखता है।
