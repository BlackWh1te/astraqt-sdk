# बॉट API

```python
from astra_bot import Bot, run, vision, Frame, Match, Point, CallError, Stopped
```

## जीवन-चक्र

```python
class MyBot(Bot):
    def on_start(self): ...            # एक बार, पहले loop() से पहले
    def loop(self): ...                # बार-बार; रन खत्म करने के लिए False लौटाएँ
    def on_stop(self, reason): ...     # अंत में एक बार; जब तक बॉट के पास workspace नहीं, यहाँ टैप चलते हैं
    def on_series(self, state): ...    # कतार, लक्ष्य या पॉज़ बदला (वर्कस्पेस)
    def on_action(self, action): ...   # यूज़र ने workspace.actions का कोई बटन दबाया
    def on_clip(self, clip): ...       # रिकॉर्डिंग शुरू हुई या सेव हो गई
    def on_settings(self, changed): ...# बॉट के चलते-चलते यूज़र ने सेटिंग्स बदलीं
    def on_ui(self, event): ...        # यूज़र ने आपके पैनल में कुछ छुआ (self.ui)
    def on_pause(self): ...            # यूज़र ने फ़ोन हाथ में ले लिया
    def on_resume(self): ...           # और वापस दे दिया

if __name__ == "__main__":
    run(MyBot)
```

`on_stop` में `reason`:

| `reason` | कब |
|---|---|
| `finished` | `loop()` ने False लौटाया, या `self.stop()` बिना अपने किसी कारण के |
| `user` | यूज़र ने "Stop" (रोकें) दबाया |
| `licence` | लाइसेंस खत्म हो गया या ऐप ने वापस ले लिया |
| `no_hours` / `refused` / `offline` | प्लान के घंटे खत्म / सर्वर ने मना किया / सर्वर ने जवाब नहीं दिया (`NoHours`) |
| `device_lost` | फ़ोन या एमुलेटर का कनेक्शन टूट गया |
| `app_exit` | Astra Qt बंद हो रहा है |
| `host_gone` | ऐप चला गया: बॉट का `stdin` बंद हो गया |
| `stop` | होस्ट ने इनपुट बंद कर दिया (`stopping`): `workspace` वाला बॉट पहले से रुक रहा है |
| `replay_end` | रिकॉर्डिंग खत्म हो गई (`astra-bot replay`) |
| `call_failed:<code>` | होस्ट की कोई कॉल नाकाम हुई (`CallError`), जैसे `call_failed:timeout` |
| `error:<Exception>` | बॉट क्रैश हो गया |

जब रन शुरू ही नहीं हुआ, तब `on_stop` तक बात पहुँचती ही नहीं: `bad_manifest`, `no_hello`, `bad_protocol`,
`wrong_bot`, `bad_run_kind`, `no_licence`। ये लॉग में और एग्ज़िट कोड में दिखते हैं (docs/en/PROTOCOL.md में
`stopped.reason`)।

`on_stop` के पास 15 सेकंड होते हैं, और वहाँ `self.sleep()` एक बार में ज़्यादा से ज़्यादा 2 सेकंड इंतज़ार करता है।
टैप सिर्फ़ उन बॉट्स में चलते हैं जिनमें `workspace` नहीं है: उसके होने पर रुकने के पहले सेकंड से ही इनपुट बंद
हो जाता है और SDK उन्हें छोड़ देता है। `on_stop` से आया कोई एक्सेप्शन (`self.stop()` समेत) अब रन के अंत को
नहीं तोड़ता: SDK लॉग में एक लाइन लिखता है और ठीक से खत्म करता है।

जब तक यूज़र फ़ोन हाथ में पकड़े है (पॉज़), टैप इंतज़ार करते हैं और `self.sleep()` खत्म नहीं होता — बॉट उसी
जगह से आगे चलता रहेगा। इसके लिए आपको कुछ नहीं करना है।

## self से क्या मिलता है

| | |
|---|---|
| `self.device` | स्क्रीन और इनपुट |
| `self.screen` | किसी भी स्क्रीन पर आपके फ़ोन के कोऑर्डिनेट और टेम्पलेट ([स्क्रीन](13-any-screen.md)) |
| `self.app` | Astra Qt के टूल: प्रोफ़ाइल, मैक्रो, रिकॉर्डिंग, AI, HUD |
| `self.ui` | Astra Qt की विंडो में आपके अपने पैनल ([पैनल](09-ui.md)) |
| `self.bridge` | आपके गेम में ब्रिज ([GAME_BRIDGE](../../en/GAME_BRIDGE.md)) |
| `self.settings` | सेटिंग्स (सिर्फ़ पढ़ने के लिए), `self.settings["rounds"]` |
| `self.mode` | रन मोड का id |
| `self.log` | लॉग: `self.log.info(...)`, `.warning`, `.error`; Astra Qt में दिखता है |
| `self.data_dir` | बॉट की फ़ाइलों (स्टेट, कैश) के लिए फ़ोल्डर, रन के बीच बना रहता है |
| `self.manifest` | पढ़ा हुआ मैनिफ़ेस्ट |
| `self.run_kind` | `"test"` या `"verified"` |
| `self.stopping`, `self.paused` | फ़्लैग |

## इंतज़ार और रुकना

| | |
|---|---|
| `self.sleep(seconds)` | एक पॉज़। `time.sleep` की जगह इसे इस्तेमाल करें: "Stop" इसे तुरंत तोड़ देता है |
| `self.wait_until(function, timeout, interval=0.25)` | जब तक फ़ंक्शन कुछ सही न लौटाए, तब तक इंतज़ार; `True`/`False` |
| `self.wait_for(template, timeout=10, threshold=0.85, region=None)` | तस्वीर दिखने का इंतज़ार; `Match` या `None` |
| `self.tap_template(template, timeout=0)` | ढूँढ़ो और टैप करो; टैप हुआ तो `True` |
| `self.stop(reason="finished")` | कोड से रन खत्म करना |
| `self.thread(function, *args, name=None)` | अलग थ्रेड में अपना काम; `Thread` लौटाता है |

रुकना `Stopped` एक्सेप्शन पर बना है: जब यूज़र "Stop" दबाता है, तो यह `sleep` और टैप में से निकल आता है।
`KeyboardInterrupt` की तरह यह `Exception` से नहीं आता, इसलिए आपके कोड का `try/except Exception` इसे नहीं
पकड़ेगा। खाली `except:` मत लिखें, और डिवाइस के एरर `except CallError` से पकड़ें।

### अपने थ्रेड

`self.thread(self.watch_chat)` एक बैकग्राउंड थ्रेड शुरू करता है: "Stop" उसमें से चुपचाप गुज़र जाता है (अंदर का
`Stopped` बस थ्रेड को खत्म कर देता है), और कोई भी दूसरा एरर रन को खत्म किए बिना अपने ट्रेसबैक के साथ लॉग में
लिखा जाता है। हुक (`on_settings`, `on_ui`, `on_series`, `on_action`, ...) हमेशा `loop()` वाले थ्रेड में चलते हैं,
इसलिए आपको खुद कुछ लॉक नहीं करना पड़ता; बैकग्राउंड थ्रेड में `self.sleep()` और इनपुट हमेशा की तरह काम करते हैं
और "Stop" से उसी तरह टूटते हैं। `Connection.call` (होस्ट की कोई भी कॉल) लगातार दो टाइमआउट तक इंतज़ार कर सकती है:
पहले कॉल की कतार, फिर जवाब खुद — यानी `timeout=15` के साथ 30 सेकंड तक।

## स्टेटस और इतिहास

```python
self.status("चल रहा है", coins=120, runs=3)    # हालत की लाइन + कार्ड के फ़ील्ड
self.event("drop", "एक तलवार गिरी", rarity="epic")   # इतिहास में एक लाइन
self.counter("coins", 5)                  # साधारण काउंटर: +5, कुल लौटाता है
self.preview(image)                       # कार्ड पर तस्वीर (आपके अपने बॉक्स वाला फ़्रेम)
```

`status` को आप बार-बार कॉल कर सकते हैं: SDK उसे सेकंड में 5 बार से ज़्यादा नहीं भेजता। जब तक कोई बॉट का कार्ड
नहीं देख रहा, `preview` का कोई खर्च नहीं है।

## डिवाइस: self.device

### फ़्रेम

```python
frame = self.device.frame()          # Frame: frame.image (numpy BGR), frame.width, frame.height
frame = self.device.frame(max_side=960)   # छोटा — ढूँढ़ने में तेज़
frame.pixel(100, 200)                # (B, G, R)
piece = frame.crop((x, y, w, h))     # फ़्रेम का एक हिस्सा: इसके कोऑर्डिनेट उस एरिया के कोने से शुरू होते हैं
frame.save("debug.png")
```

काटा हुआ फ़्रेम `piece.origin` रखता है — पूरे फ़्रेम के पिक्सेल में उसका ऊपर-बाएँ कोना — और `piece.to_full(hit)`
उस हिस्से पर मिली चीज़ को वापस पूरे फ़्रेम के कोऑर्डिनेट में बदल देता है। किसी हिस्से पर `vision.find` उसी हिस्से
के कोऑर्डिनेट लौटाता है: `self.device.tap(piece.to_full(hit))`।

Astra Qt में फ़्रेम 1–10 ms में आ जाता है (स्क्रीन स्ट्रीम)। `astra-bot run` (ADB) में स्क्रीन के रेज़ोल्यूशन के
हिसाब से 0.3–1.5 s लगते हैं: बड़ी स्क्रीन पर SDK खुद तेज़ JPEG स्क्रीनशॉट चुन लेता है
(`ASTRA_ADB_CAPTURE=raw` से पिक्सेल बिलकुल सही मिलते हैं, पर वह धीमा है)। विज़न को डीबग करने के लिए रिकॉर्डिंग
ज़्यादा सुविधाजनक हैं (`astra-bot record` / `replay`)।

### कोऑर्डिनेट

हर जगह आप **फ़्रेम के पिक्सेल** (पूरे नंबर), **स्क्रीन के हिस्से** (दशमलव, 0 से 1 तक),
`Point` या `Match` दे सकते हैं:

```python
self.device.tap(540, 1650)       # ताज़ा फ़्रेम के पिक्सेल
self.device.tap(0.5, 0.85)       # हिस्से: चौड़ाई में बीच, ऊँचाई में 85%
self.device.tap(match)           # मिले हुए टेम्पलेट का बीच
```

### इनपुट

| | |
|---|---|
| `tap(point)` | एक छुअन |
| `hold(point, ms=600)` | देर तक दबाना |
| `swipe(from, to, ms=300)` | एक स्वाइप |
| `touch("down"/"move"/"up", point, pointer=0)` | मल्टी-टच, उँगलियाँ 0–9: Astra Qt में फ़ोन और डेमो स्क्रीन; ADB पर सिर्फ़ उँगली 0 |
| `with finger(0, point) as f: f.move(point)` | ऐसी उँगली जो एरर पर भी खुद छूट जाती है ([दो उँगलियाँ](11-workspace.md#एक-साथ-दो-उँगलियाँ)) |
| `release()` | हर उँगली छोड़ दो |
| `key("back")` / `back()` / `home()` | Android के बटन: back, home, recents, enter, del, volume_up/down, power |
| `text("hello")` | टेक्स्ट लिखना (ADB पर सिर्फ़ लैटिन अक्षर) |

### ऐप्स और बाक़ी सब

| | |
|---|---|
| `foreground()` | स्क्रीन पर जो ऐप है उसका पैकेज |
| `game_open()` | मैनिफ़ेस्ट वाला गेम स्क्रीन पर है या नहीं |
| `start_app()` / `stop_app()` | गेम शुरू/बंद करना (सिर्फ़ `game.packages` के पैकेज) |
| `clipboard(text=None)` | क्लिपबोर्ड (Astra Qt) |
| `push_file("data/save.json")` | बॉट के फ़ोल्डर से एक फ़ाइल `/sdcard/Download` में (`files` अनुमति) |

## विज़न: vision

```python
hit = vision.find(frame, "templates/play.png", threshold=0.85, region=(0, 0.5, 1, 0.5))
hits = vision.find_all(frame, "templates/coin.png", 0.9, max_results=20)
best = vision.find_any(frame, ["templates/ok.png", "templates/ok_pressed.png"])
```

- `Match`: `x, y, w, h, score, name`, `match.center`।
- `region` यानी पिक्सेल में या हिस्सों में `(x, y, w, h)`: सिर्फ़ वहीं ढूँढ़ो (तेज़ और बिना झूठे नतीजों के)।
  हिस्से वह एरिया है जहाँ चारों नंबर 0..1 के अंदर हों और उनमें से कम से कम एक दशमलव हो:
  `(0, 0.5, 1, 0.5)` फ़्रेम का निचला आधा हिस्सा है। चारों पूरे नंबर हों तो वे पिक्सेल हैं: `(0, 0, 1, 1)` का
  मतलब 1×1 px का एरिया। दोनों को मिलाना मना है (`(0, 0.5, 1920, 0.5)` एक एरर है)।
- ट्रांसपेरेंट PNG उसके अपारदर्शी हिस्से से मिलाया जाता है: इमेज एडिटर में बैकग्राउंड काट दें।
- जब मैनिफ़ेस्ट में `screen.base_width/base_height` हो, तो टेम्पलेट खुद स्केल हो जाते हैं। वरना `scale=0.5` दें।
  स्केल **छोटी** साइड के हिसाब से चलता है (गेम के UI का साइज़ स्क्रीन की ऊँचाई से चलता है): 1920×1080 फ़्रेम पर
  2400×1080 का स्क्रीनशॉट 1.0 है, और 2560×1440 पर 1.333। जब फ़्रेम का आस्पेक्ट रेशियो दूसरा हो और उस स्केल पर
  कुछ न मिले, तो SDK आखिर में एक बार पुराने लंबी-साइड वाले स्केल से भी देखता है।
- `gray=True` धूसर रंगों में ढूँढ़ता है (तेज़, रंग की परवाह नहीं करता)।

| रंग और स्क्रीन | |
|---|---|
| `find_color(frame, (B,G,R), tolerance=20, region=None)` | उस रंग के पिक्सेल का बीच, या `None` |
| `count_color(...)` | ऐसे कितने पिक्सेल हैं |
| `color_near(frame, point, (B,G,R), tolerance)` | क्या उस जगह का रंग काफ़ी मिलता-जुलता है? |
| `bar_fill(frame, region, (B,G,R))` | HP/MP बार कितना भरा है: 0..1 |
| `diff(a, b, region)` / `changed(a, b)` | स्क्रीन बदली या नहीं |

OpenCV में रंग **B, G, R** होते हैं, RGB नहीं।

टेक्स्ट के लिए कोई भी OCR लाइब्रेरी जोड़ लें (जैसे `rapidocr`)।

## Astra Qt के टूल: self.app

| | अनुमति |
|---|---|
| `profile_keys()` | `app.profile` — गेम के कंट्रोल प्रोफ़ाइल के बटन |
| `press_key("Q")` | `app.profile` — उसे कीबोर्ड से दबाने की तरह दबाना |
| `macros()`, `run_macro(id)` | `app.macros`; अभी उपलब्ध नहीं: Astra Qt 1.3.1 `unsupported` जवाब देता है |
| `record("save_replay", seconds=30)` | `app.record` — वीडियो के पिछले सेकंड सेव करना |
| `ai_ask("स्क्रीन पर क्या है?")` | `app.ai`; अभी उपलब्ध नहीं: Astra Qt 1.3.1 `unsupported` जवाब देता है |
| `hud([{"kind": "box", "x":.., "y":.., "w":.., "h":.., "text": "mob"}])` | `app.ui` — फ़ोन की विंडो के ऊपर आकृतियाँ |
| `notify("हो गया", "100 इकट्ठे हुए")` | — ट्रे में एक नोटिफ़िकेशन |

`astra-bot run` में ये सब (`notify` और `hud` को छोड़कर) `CallError("unsupported")` देते हैं: इन्हें Astra Qt में जाँचें।

## कीज़ और माउस: self.keys, self.mouse

बॉट उन्हीं बटनों से खेल सकता है जिनसे इंसान खेलता है: कोऑर्डिनेट की जगह कीज़ और माउस की हरकत से। कौन सा बटन स्क्रीन पर
कहाँ है, यह एक **लेआउट** में लिखा होता है। यह Astra Qt का आम कंट्रोल प्रोफ़ाइल ही है: एडिटर में बटन रखें
(Ctrl+Shift+K) और प्रोफ़ाइल फ़ाइल को बॉट के फ़ोल्डर में डाल दें।

```json
"permissions": ["app.profile"],
"layout": "layout.json"
```

```python
self.keys.press("Q")                    # दबाओ और छोड़ दो
self.keys.hold("W", 1.5)                # डेढ़ सेकंड दबाए रखो
with self.keys.held("W", "Shift"):      # जब तक ब्लॉक चले, दबाए रखो
    self.mouse.move(400, 0)             # और साथ ही कैमरा दाईं ओर घुमाओ
    self.mouse.click("left")            # माउस के बटन: left, right, middle, back, forward
self.mouse.move(0, -150, ms=300)        # 0.3 s में धीरे-धीरे ऊपर
```

- `layout` के बिना वह प्रोफ़ाइल लिया जाता है जो यूज़र ने “Controls” (कंट्रोल) पेज पर चुना है, पर सिर्फ़ “Phone in Astra
  Qt” (Astra Qt में फ़ोन) डिवाइस पर। अपने लेआउट के साथ बॉट इस पर निर्भर नहीं रहता कि यूज़र ने कीज़ पर क्या लगाया है, और हर डिवाइस पर चलता है।
- `self.keys.names` — लेआउट की कीज़ और उनके लेबल, `self.keys.source` — `"bot"` या `"user"`, `self.keys.reload()`
  उसे दोबारा पढ़ता है।
- `mouse.move(dx, dy)`: `dx` दाईं ओर, `dy` नीचे। इकाई है 1920 पिक्सेल चौड़ी फ़ोन विंडो में सेंसिटिविटी 1.0 पर माउस की
  हरकत का एक पिक्सेल। सेंसिटिविटी, DPI, विंडो का साइज़ और वह चालू है या नहीं — इनसे कोई फ़र्क़ नहीं पड़ता: एक कमांड
  हमेशा एक ही घुमाव है। `ms` के बिना रफ़्तार 3750 इकाई प्रति सेकंड होती है।
- कीज़ और माउस भी छुअन ही हैं, इसलिए उन पर भी वही बातें लागू हैं: पॉज़, “Stop”, स्क्रीन पर दूसरा ऐप, 120 हरकत प्रति
  सेकंड की सीमा। जो कुछ दबाकर रखा है, वह ब्लॉक के अंत में, एरर के बाद और बॉट के रुकने पर छूट जाता है।
- जो चलते हैं: साधारण बटन, डबल और कई बार दबाना, स्वाइप, जॉयस्टिक, माउस लुक और Android की एक की (Astra Qt में फ़ोन पर
  सिर्फ़ Back और Home)। एम (`KMT_AIM`) और मैक्रो सिर्फ़ यूज़र के प्रोफ़ाइल में चलते हैं।
- ADB के ज़रिए एमुलेटर पर एक ही उँगली है: की और लुक एक साथ देने पर `CallError("busy")` मिलता है।
- लेआउट बेईमानी से खेलने की इजाज़त नहीं है: मुक़ाबले वाले मोड में ऑटो-एम और एंटी-रिकॉइल
  [नियमों](07-rules.md) से मना हैं, और ऐसा बॉट कैटलॉग में नहीं लिया जाएगा।

तैयार बॉट `examples/keys-demo` है, उसे फ़ोन की ज़रूरत नहीं। पुराना `self.app.press_key()` जैसा था वैसा ही है।

## पैनल: self.ui

```python
self.panel = (self.ui.panel("main", "क्लिकर")
              .toggle("farm", "फ़ार्म", True)
              .slider("speed", "रुकना, सेकंड", 1.0, min=0.2, max=5.0, step=0.1)
              .button("reset", "रीसेट")
              .log("log", 6))
self.panel.show()                       # False — यह होस्ट पैनल नहीं बनाता, बॉट आगे चलता रहता है
self.panel.append("log", "चक्कर 12")      # पैनल के लॉग में एक लाइन
self.sleep(self.panel["speed"])         # स्लाइडर की वैल्यू
```

दबाना और बदलाव `on_ui(event)` में आते हैं: `event.panel`, `event.id`, `event.event` (`change` या
`click`), `event.value`। इसे `app.ui` अनुमति चाहिए। विवरण: [बॉट के पैनल](09-ui.md)।

## एरर

`CallError.code`: `bad_params`, `not_permitted`, `not_foreground`, `rate_limited` (एक सेकंड में 30 से ज़्यादा
एक्शन), `paused`, `device_lost`, `timeout`, `unsupported`, `internal`। `DeviceLost` का मतलब है फ़ोन का कनेक्शन
टूट गया। बिना पकड़ा गया कोई एक्सेप्शन बॉट को एग्ज़िट कोड 1 और लॉग में पूरे ट्रेसबैक के साथ रोक देता है।
