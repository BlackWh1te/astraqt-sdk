# astra-bot.json मैनिफ़ेस्ट

बॉट के फ़ोल्डर की जड़ में एक फ़ाइल। इसी से Astra Qt बॉट का कार्ड दिखाता है, सेटिंग्स का फ़ॉर्म बनाता है,
अनुमतियाँ माँगता है और प्रोसेस शुरू करता है। इसे `astra-bot check` से जाँचें।

```json
{
  "format": "astra-bot",
  "format_version": 1,
  "id": "nick.coin-farm",
  "name": "Coin Farm",
  "version": "1.2.0",
  "author": { "name": "nick", "contact": "@nick" },
  "description": "रन मोड में सिक्के इकट्ठा करता है।",
  "game": { "title": "Example Game", "packages": ["com.example.game"], "require_foreground": true },
  "entry": { "python": "main.py" },
  "sdk": ">=1.0",
  "permissions": ["app.macros"],
  "screen": { "base_width": 2340, "base_height": 1080, "orientation": "landscape" },
  "modes": [
    { "id": "run", "title": "रन", "sub": "दौड़ता है और सिक्के इकट्ठा करता है" },
    { "id": "daily", "title": "डेलीज़", "sub": "इनाम लेकर बाहर आ जाता है" }
  ],
  "settings": [
    { "key": "rounds", "type": "int", "label": "रन", "default": 10, "min": 1, "max": 500 },
    { "key": "delay", "type": "float", "label": "रुकना, सेकंड", "default": 0.8, "min": 0.1, "max": 10 },
    { "key": "boost", "type": "bool", "label": "बूस्ट लें", "default": false },
    { "key": "route", "type": "choice", "label": "रास्ता", "default": "left",
      "options": [{ "value": "left", "label": "बाएँ" }, { "value": "right", "label": "दाएँ" }] },
    { "key": "note", "type": "text", "label": "नोट", "default": "", "max_length": 40 }
  ],
  "status_fields": [ { "key": "coins", "label": "सिक्के" }, { "key": "runs", "label": "रन" } ],
  "changelog": [
    { "version": "1.2.0", "date": "2026-12-26", "ru": ["Бот сам забирает награды"],
      "en": ["The bot collects rewards by itself"] }
  ]
}
```

## फ़ील्ड

| फ़ील्ड | ज़रूरी | विवरण |
|---|---|---|
| `format`, `format_version` | हाँ | `"astra-bot"` और `1` |
| `id` | हाँ | `a-z 0-9 . - _` के 3–64 अक्षर, सबसे अच्छा `author.name` की तरह। यह कभी नहीं बदलना चाहिए: कैटलॉग, अपडेट और लाइसेंस सब इसी से चलते हैं |
| `name` | हाँ | 60 अक्षर तक |
| `version` | हाँ | `1.0.0`; कैटलॉग के लिए हर नए बिल्ड को नया वर्शन चाहिए |
| `author` | हाँ | `{"name", "contact"}` या एक स्ट्रिंग |
| `description` | नहीं | 500 अक्षर तक |
| `game.packages` | नहीं | वे Android पैकेज, जिनमें बॉट काम करता है |
| `game.require_foreground` | नहीं | जब `packages` दिया हो तो डिफ़ॉल्ट रूप से `true`: स्क्रीन पर कोई दूसरा ऐप होने पर Astra Qt बॉट को टैप नहीं करने देगा |
| `entry` | हाँ | `{"python": "main.py"}`; कैटलॉग के लिए exe हम खुद बनाते हैं |
| `sdk` | नहीं | जिस SDK वर्शन के साथ बॉट जाँचा गया है |
| `permissions` | नहीं | नीचे देखें |
| `screen` | नहीं | जिस स्क्रीनशॉट से टेम्पलेट काटे गए हैं उसका साइज़, ओरिएंटेशन, और `max_fps` — बॉट को हर सेकंड कितने फ़्रेम चाहिए (1–30, डिफ़ॉल्ट 4)। वैकल्पिक `scale` और `aspect`: [हर स्क्रीन के लिए एक ही बॉट](13-any-screen.md) |
| `icon`, `cover` | नहीं | बॉट की तस्वीरें: बॉट के फ़ोल्डर में PNG, JPEG या WebP फ़ाइल |
| `min_host` | नहीं | सबसे पुराना Astra Qt जिस पर बॉट काम करता है, जैसे `"1.5.0"`। Astra Qt 1.5.0 से आगे इसे जाँचता है; 1.4.2 और पुराने इस फ़ील्ड को नहीं जानते और बॉट चला देते हैं |
| `access` | नहीं | कैटलॉग में बॉट किसे मिलेगा: `"paid"` — प्लान के हिसाब से (फ़ील्ड न हो तब भी यही), `"all"` — सबके लिए मुफ़्त, बिना घंटों के: [प्लान और घंटे](10-plan-and-hours.md#पैसे-लेकर-या-सबके-लिए-मुफ़्त) |
| `layout` | नहीं | `self.keys` और `self.mouse` के लिए बटन लेआउट, इसे `app.profile` अनुमति चाहिए: [कीज़ और माउस](03-api.md) |
| `workspace` | नहीं | हीरो, कतार, प्रोफ़ाइल, एक्शन, डेमो स्क्रीन: [वर्कस्पेस](11-workspace.md) |
| `i18n` | नहीं | लेबल के अनुवाद: `{"en": {"Герои": "Heroes"}}` |
| `modes` | नहीं | रन मोड; पहला डिफ़ॉल्ट होता है; कोड में यह `self.mode` है |
| `settings` | नहीं | 120 सेटिंग्स तक (Astra Qt 1.5.0 से पहले — 40), Astra Qt में फ़ॉर्म; कोड में यह `self.settings["key"]` है |
| `status_fields` | नहीं | कार्ड पर `self.status(...)` के फ़ील्ड के लेबल |
| `changelog` | नहीं | हर वर्शन में क्या बदला, सबसे नया सबसे ऊपर: `{"version", "date", "ru": [...], "en": [...]}`। वैकल्पिक: [वर्शन का इतिहास](06-publishing.md#2-क्या-बदला-वर्शन-का-इतिहास) |

## सेटिंग्स

| `type` | फ़ील्ड | कोड में |
|---|---|---|
| `bool` | `default` | `True` / `False` |
| `int` | `default`, `min`, `max`, `step` | `int`, हमेशा `min..max` के अंदर |
| `float` | `default`, `min`, `max`, `step` | `float` |
| `choice` | `options` (`[{value, label}]` या वैल्यू की सूची), `default` | वही `value` |
| `text` | `default`, `max_length` (2000 तक) | `str` |

इन सबमें `key` (लैटिन अक्षर, अंक, `_`), `label` (60 अक्षर तक) और `help` (एक सुझाव, 300 अक्षर तक) होता है।
इन सबमें `group` (फ़ॉर्म में समूह), `unit` (इकाई), `depends_on` (सेटिंग कब उपलब्ध है),
`scopes` (`hero`, `device`), `restart` (रीस्टार्ट चाहिए), `text` पर `secret`, और `choice` के विकल्पों पर
`image` भी चलते हैं। विवरण: [WORKSPACE.md](../../en/WORKSPACE.md#settings-the-new-fields)।
आपके एडिटर के लिए फ़ाइल की पूरी स्कीमा: `docs/astra-bot.schema.json` (मैनिफ़ेस्ट के ऊपर `"$schema"`)।

वैल्यू पहले से जाँची हुई आती हैं: SDK टाइप बदल देता है और नंबरों को रेंज के अंदर रखता है।
यूज़र बॉट के चलते-चलते सेटिंग्स बदल सकता है: `self.settings` अपडेट हो जाता है और `on_settings(changed)` कॉल होता है।

## अनुमतियाँ

| अनुमति | क्या देती है | यूज़र को क्या दिखता है |
|---|---|---|
| `app.profile` | बटन लेआउट से कीज़ और माउस (`self.keys`, `self.mouse`, `self.app.press_key`) | पहली बार चलाने से पहले सूची |
| `app.macros` | यूज़र के मैक्रो चलाना | — " — |
| `app.record` | वीडियो रिकॉर्डिंग और पिछले सेकंडों का रीप्ले | — " — |
| `app.ai` | फ़्रेम के बारे में यूज़र के अपने AI से सवाल (अभी उपलब्ध नहीं) | कि सवाल का पैसा उनके प्रोवाइडर वाले अकाउंट से जाएगा |
| `app.ui` | Astra Qt की विंडो में अपने पैनल और डीबग आकृतियाँ ([पैनल](09-ui.md)) | — " — |
| `files` | बॉट के फ़ोल्डर से फ़ाइलें फ़ोन पर भेजना | — " — |
| `bridge` | आपके गेम के ब्रिज से जुड़ना | — " — |
| `adb` | adb का रास्ता और डिवाइस का सीरियल: बॉट फ़ोन खुद चलाता है | **एक चेतावनी** |
| `network` | इंटरनेट तक पहुँच (जाँच के दौरान बताएँ कहाँ और क्यों) | — " — |

अनुमति के बिना मेथड `not_permitted` एरर देता है। सिर्फ़ उतना ही लें जितना चाहिए: हर फ़ालतू
अनुमति कैटलॉग की जाँच को धीमा करती है।
