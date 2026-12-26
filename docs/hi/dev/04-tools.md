# डेवलपर के टूल

हर चीज़ `astra-bot` की कोई कमांड है। एक से ज़्यादा डिवाइस जुड़े हों तो `--device <serial>` से डिवाइस चुनें।

| कमांड | किस काम के लिए |
|---|---|
| `astra-bot devices` | फ़ोन और एमुलेटर की सूची |
| `astra-bot shot [-o file.png]` | टेम्पलेट के लिए स्क्रीनशॉट |
| `astra-bot crop <screenshot> X Y W H -o templates/name.png` | टेम्पलेट काटना; अगर वह कई जगह जैसा लगे तो चेतावनी देता है |
| `astra-bot record --seconds 30 --fps 2` | फ़्रेम `recordings/<time>` में रिकॉर्ड करना |
| `astra-bot replay recordings/<folder> <bot>` | बॉट को रिकॉर्डिंग पर चलाना, बिना फ़ोन के |
| `astra-bot run <bot> [--mode m] [--set k=v] [-v]` | उसे डिवाइस पर चलाना |
| `astra-bot run <bot> --screen 1080x2400` | उसे (या `shot` को) अपने फ़ोन पर दूसरे साइज़ की स्क्रीन के साथ चलाना; काम के बाद `astra-bot screen reset` स्क्रीन वापस कर देता है |
| `astra-bot screens <screenshots> <bot>` | अलग-अलग फ़ोन के स्क्रीनशॉट पर कौन से टेम्पलेट मिलते हैं ([स्क्रीन](13-any-screen.md)) |
| `astra-bot run <bot> --no-ticket` | जाँचना कि लाइसेंस के बिना बॉट खुद रुक जाता है |
| `astra-bot bench` | स्क्रीनशॉट की रफ़्तार |
| `astra-bot check [--strict]` | मैनिफ़ेस्ट; `--strict` के साथ वही कोड जाँचें जो कैटलॉग के लिए होती हैं |
| `astra-bot pack` | आवेदन के लिए `.astrabot` बनाना |
| `astra-bot mcp [--bot folder]` | AI मॉडल के लिए MCP सर्वर |
| `astra-bot info` | वर्शन, adb, टेस्ट की |

## रिकॉर्डिंग और फ़ोन के बिना चलाना

रिकॉर्डिंग यानी PNG फ़्रेम और `frames.jsonl` वाला एक फ़ोल्डर। `replay` बॉट को एक के बाद एक फ़्रेम देता है और
टैप को फ़्रेम के पास ही `actions-<time>.jsonl` में लिखता है (कौन सा एक्शन, किस फ़्रेम पर)। इससे यह आसान हो जाता है:

- एक ही स्क्रीन के सेट पर विज़न डीबग करना;
- जाँचना कि किसी बदलाव ने बॉट को तोड़ा तो नहीं (पहले और बाद की `actions-*.jsonl` मिलाएँ);
- फ़ोन हाथ में लिए बिना काम करना।

`--loop` रिकॉर्डिंग को बार-बार चलाता रहता है। फ़्रेम खत्म होने पर बॉट सामान्य तरीक़े से रुक जाता है (`replay_end`)।

## MCP

MCP किसी AI मॉडल (Claude Desktop, Claude Code, Codex, Cursor और दूसरों) को आपके साथ मिलकर फ़ोन और बॉट पर
काम करने देता है: स्क्रीन देखना, टेम्पलेट काटना, बॉट का कोड लिखना और ठीक करना, उसे चलाना और लॉग पढ़ना।

```powershell
claude mcp add astra-bot -- astra-bot mcp --bot D:\bots\coin-farm
```

Claude Desktop और दूसरे stdio क्लाइंट: बिना किसी आर्गुमेंट के कमांड `astra-bot mcp`। अगर **Astra Qt चल
रहा है**, तो सर्वर उसे खुद ढूँढ़ लेता है (फ़ाइल `%LOCALAPPDATA%\AstraQt\mcp.json`) और उसी के ज़रिए काम करता है:
तेज़ फ़्रेम, उस सेशन का फ़ोन, उसका लाइसेंस और उसकी पुष्टि वाली विंडो। अगर नहीं चल रहा — तो पहले की तरह ADB के
ज़रिए। जब तक Astra Qt से जुड़ाव ज़िंदा है, SDK उसके फ़ोन पर `adb input` नहीं भेजता (दोहरा इनपुट छुअन तोड़ देता है)।

### टूल

| समूह | टूल | वे क्या करते हैं |
|---|---|---|
| सामान्य | `astra_status` | Python, लाइब्रेरी, adb, फ़ोन, Astra Qt, बॉट का फ़ोल्डर, चल रहा बॉट, एक सुझाव |
| | `docs_read(topic)` | गाइड का कोई दस्तावेज़: quickstart, manifest, api, tools, rules, errors, protocol, … |
| फ़ोन | `phone_screenshot` | स्क्रीनशॉट (JPEG 1024 px + टेक्स्ट में पूरे फ़्रेम का साइज़) |
| | `phone_tap`, `phone_swipe`, `phone_key`, `phone_text` | टैप, स्वाइप, सिस्टम के बटन, टेक्स्ट लिखना |
| विज़न | `cv_crop` | टेम्पलेट काटना, जाँचना कि वह अनोखा है, बेस फ़्रेम का साइज़ लिख लेना |
| | `cv_find` | टेम्पलेट ढूँढ़ना: मैच, सबसे अच्छा स्कोर, बॉक्स वाली तस्वीर |
| | `cv_color` | किसी जगह का रंग (B, G, R और hex) |
| प्रोजेक्ट | `bot_create`, `bot_add`, `bot_list` | बॉट फ़ोल्डर में बॉट बनाना, फ़ोल्डर जोड़ना, बॉट्स की सूची |
| | `bot_files`, `bot_read`, `bot_write`, `bot_edit`, `bot_undo` | बॉट की फ़ाइलें (बदलाव का इतिहास `.astra-history/` में है) |
| | `bot_check` | मैनिफ़ेस्ट और कोड |
| चलाना | `bot_start`, `bot_stop`, `bot_reload` | शुरू करना, रोकना, बदलाव के बाद दोबारा चालू करना |
| | `bot_status`, `bot_logs`, `bot_frame` | हालत (क्रैश के बाद stderr की आखिरी लाइनों के साथ), `since` कर्सर से लॉग, बॉट का फ़्रेम |
| | `bot_settings` | `values` के बिना — वैल्यू और स्कीमा, `values` के साथ — उन्हें बदलना (बाक़ी जैसी हैं वैसी रहती हैं) |

पुराने नाम `screenshot`, `tap`, `swipe`, `key`, `crop_template`, `find_template`, `devices` अब भी नए नामों के
उपनाम की तरह चलते हैं।

### कॉल के नियम

- **कोऑर्डिनेट स्क्रीन की चौड़ाई और ऊँचाई के हिस्से 0..1 हैं** (बीच यानी `0.5, 0.5`); पूरे नंबर
  `0` और `1` भी हिस्से ही हैं। पिक्सेल सिर्फ़ `"units": "px"` के साथ। एरिया हिस्सों में `[x, y, w, h]` हैं।
- **बॉट का नाम उसका `id`** मैनिफ़ेस्ट से लिया जाता है; फ़ोल्डर सिर्फ़ `bot_create` और `bot_add` में चाहिए।
- **एरर** `{code, message, hint, next}` की तरह आते हैं — देखें [08-errors.md](08-errors.md)।
- बॉट की फ़ाइलें सिर्फ़ उसी के फ़ोल्डर के अंदर और सिर्फ़ इन एक्सटेंशन के साथ बदली जा सकती हैं:
  `.py .json .md .txt .toml .yaml .yml .ini .cfg`, 256 KB तक; हर बार लिखने से पहले पिछला वर्शन
  `.astra-history/` में चला जाता है (`bot_undo` उसे वापस लाता है)।

काम का वह क्रम जो सर्वर मॉडल को खुद सुझाता है (`instructions`, प्रॉम्प्ट `new_bot` और `fix_bot`):

```
astra_status → bot_create → phone_screenshot → cv_crop → cv_find → bot_write/bot_edit
             → bot_start  → bot_logs(since)  → bot_edit → bot_reload
```

दस्तावेज़ और उदाहरण सर्वर के अंदर ही रहते हैं: रिसोर्स `astra://docs/<topic>` और
`astra://examples/<name>/<file>` (और वही टेक्स्ट `docs_read` से भी)।
अंग्रेज़ी गाइड भी वहीं है: `docs_read(topic, lang="en")` या रिसोर्स `astra://docs/en/<topic>`
(प्रॉम्प्ट `new_bot` और `fix_bot` भी वही `lang` लेते हैं)।

मॉडल के लिए एक उदाहरण काम: "एक बॉट बनाओ जो रोज़ का इनाम ले: स्क्रीनशॉट लो, बटन काटो,
main.py पूरा करो, उसे चलाओ और लॉग जाँचो।"

Astra Qt में यही टूल उसके अपने MCP सर्वर में रहेंगे (Settings → MCP, यानी सेटिंग्स → MCP); सेट अभी भी अलग-अलग हैं।

## विस्तार वाला लॉग

`astra-bot run -v` `print()` और वह सब दिखाता है जो बॉट stderr में लिखता है। वेरिएबल `ASTRA_BOT_DEBUG=1`
`self.log` का `debug` लेवल चालू कर देता है।
