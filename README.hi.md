# Astra Qt SDK: Android गेम्स और ऐप्स के लिए बॉट

[English](README.md) · [Русский](README.ru.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [العربية](README.ar.md) · **हिन्दी** · [Bahasa Indonesia](README.id.md)

[**वेबसाइट**](https://astraqt.tech) · [**Telegram**](https://t.me/astra_qt_bot) · [**Discord**](https://discord.gg/nHQWwSe5Fy) · [**फ़ोरम**](https://forum.astraqt.tech) · [**Astra Qt डाउनलोड करें**](https://astraqt.tech/get) · [**PyPI**](https://pypi.org/project/astraqt-sdk/)

**Astra Qt** एक Windows प्रोग्राम है, जो Android फ़ोन या एमुलेटर को PC पर दिखाता है और उसे चलाता है। यह बॉट्स के लिए एक
प्लैटफ़ॉर्म भी है: बॉट एक छोटा Python प्रोग्राम होता है, और Astra Qt उसे तस्वीर, टच, सेटिंग्स वाली विंडो, लाइसेंस, अपडेट
और खिलाड़ी देता है। SDK ओपन सोर्स (Apache 2.0) और मुफ़्त है।

## संक्षेप में

| सवाल | जवाब |
|---|---|
| किस काम के लिए | Android गेम्स के लिए बॉट और Android ऐप्स का ऑटोमेशन |
| किसके साथ काम करता है | असली फ़ोन (USB, Wi-Fi) और एमुलेटर LDPlayer, BlueStacks, MuMu, MEmu, Nox |
| फ़ोन पर root | ज़रूरी नहीं, USB डीबगिंग काफ़ी है |
| भाषा | Python 3.10+; कोई भी दूसरी भाषा, दस्तावेज़ में दिए JSON-lines प्रोटोकॉल के ज़रिए |
| SDK इंस्टॉल करना | `pip install astraqt-sdk` |
| SDK की कीमत | मुफ़्त। `astra-bot run` से ADB के ज़रिए डेवलप करने के लिए सब्सक्रिप्शन की ज़रूरत नहीं |
| Astra Qt की कीमत | मुफ़्त ट्रायल के साथ सब्सक्रिप्शन, देखें [कीमतें](https://astraqt.tech/pricing) या लाइव [JSON](https://astraqt.tech/v1/catalog) |
| AI असिस्टेंट के साथ काम करता है | हाँ: 26 टूल वाला MCP सर्वर, पैकेज के अंदर दस्तावेज़ |
| PC सिस्टम | Windows 10/11 x64 |
| फ़ोन | Android 7 या उससे नया |

## सबसे छोटा बॉट

```python
from astra_bot import Bot, run, vision

class CoinBot(Bot):
    def loop(self):
        coin = vision.find(self.device.frame(), "templates/coin.png")
        if coin:
            self.device.tap(coin)
            self.status("इकट्ठा कर रहा हूँ", coins=self.counter("coins", 1))
        self.sleep(0.5)

run(CoinBot)
```

```powershell
pip install astraqt-sdk
astra-bot new nick.coin-farm --game com.example.game
astra-bot run coin-farm
```

## क्या पहले से तैयार है, जिसे आपको लिखना नहीं पड़ेगा

| आपको खुद बनाना पड़ता | Astra Qt और SDK में | कब से |
|---|---|---|
| स्क्रीन कैप्चर | `self.device.frame()`: शेयर्ड मेमोरी के ज़रिए scrcpy वीडियो स्ट्रीम के फ़्रेम, या Astra Qt के बिना ADB | अभी |
| टच | `tap`, `hold`, `swipe`, Android बटन, टेक्स्ट लिखना | अभी |
| एक साथ कई उँगलियाँ | `with self.device.finger(...)`, 10 तक | Astra Qt 1.5.0 |
| बटन और तस्वीरें ढूँढ़ना | `vision.find`, ट्रांसपेरेंट टेम्पलेट, एरिया, रंग, HP बार, दूसरे रेज़ोल्यूशन के लिए स्केलिंग | अभी |
| किसी भी आकार की स्क्रीन | `self.screen`: अपने ही फ़ोन के पिक्सेल, किनारों से जुड़े बटन, एक ही फ़ोन पर दूसरे रिज़ॉल्यूशन की जाँच | अभी |
| सेटिंग्स वाली विंडो | सेटिंग्स को `astra-bot.json` में डेटा की तरह लिखें, फ़ॉर्म खुद बन जाता है | अभी |
| गेम के ऊपर अपने पैनल और आकृतियाँ | Python से Dear ImGui पैनल: `self.ui`, `self.app.hud` | अभी |
| एमुलेटर की विंडो के ऊपर पैनल | वही कोड, खिलाड़ी इसे चालू करता है | Astra Qt 1.5.0 |
| कंट्रोल लेआउट की कीज़ और माउस | `self.keys`, `self.mouse` | Astra Qt 1.5.0 |
| हीरो की कतार, लक्ष्य, मैच का इतिहास | मैनिफ़ेस्ट का `workspace` ब्लॉक और `self.series` | Astra Qt 1.5.0 |
| स्टॉप, पॉज़, फ़ोन का कनेक्शन टूटना, क्रैश | होस्ट खुद संभालता है, `self.sleep` तुरंत टूट जाता है | अभी |
| लॉग, स्टेटस, काउंटर, नोटिफ़िकेशन | `self.log`, `self.status`, `self.counter`, `self.app.notify` | अभी |
| फ़ोन के बिना टेस्टिंग | असली फ़्रेम का `record` और `replay`; `run --demo`, डेमो स्क्रीन | अभी |
| लाइसेंस और कॉपी से सुरक्षा | साइन किए हुए लाइसेंस और साइन किए हुए पैकेज, कुछ लिखने की ज़रूरत नहीं | अभी |
| सब्सक्रिप्शन प्लान और घंटे | मैनिफ़ेस्ट में `limits`: Basic, Plus, Pro, Max के लिए हफ़्ते के घंटे; गिनती सर्वर करता है | अभी |
| मुफ़्त बॉट | `"access": "all"` | अभी |
| डिलीवरी और अपडेट | Astra Qt के अंदर कैटलॉग, साइन किए हुए `.astrabot` पैकेज, अपने आप अपडेट | अभी |

"अभी" का मतलब है प्रकाशित Astra Qt 1.4.2। Astra Qt 1.5.0 तैयारी में है; SDK में उसके फ़ंक्शन पहले से हैं, और आप उन्हें
डेमो स्क्रीन पर आज़मा सकते हैं। लाइसेंस के अलावा सब कुछ वैकल्पिक है: अपने बॉट को जितना चाहिए, बस उतना लें।

## AI असिस्टेंट के साथ बॉट बनाना

`astra-bot mcp` एक MCP सर्वर शुरू करता है। इसके बाद Claude Code, Claude Desktop, Codex या Cursor जैसा असिस्टेंट खुद फ़ोन
का स्क्रीनशॉट ले सकता है, उसमें से बटन काट सकता है, जाँच सकता है कि वह मिल रहा है, कोड लिख सकता है, बॉट चला सकता है, लॉग
पढ़ सकता है और उसे ठीक कर सकता है: पूरा चक्र, बिना हाथ से कुछ कॉपी किए।

```powershell
pip install astraqt-sdk
claude mcp add astra-bot -- astra-bot mcp
```

गाइड, प्रोटोकॉल और उदाहरण पैकेज के अंदर हैं, असिस्टेंट उन्हें `docs_read` से पढ़ता है।
टूल: [04-tools.md](docs/hi/dev/04-tools.md)। असिस्टेंट के लिए लिखा गया पेज: [AGENTS.md](AGENTS.md)।

## बॉट खिलाड़ियों तक कैसे पहुँचता है

1. **टेस्ट बॉट।** आपकी सब्सक्रिप्शन पर Astra Qt में आपके फ़ोल्डर से चलता है, सिर्फ़ आपके लिए: Basic पर 1 बॉट, Plus पर 2,
   Pro पर 3, Max पर 5। ADB के ज़रिए, Astra Qt के बिना, जितने चाहें उतने।
2. **जाँच।** आप सोर्स भेजते हैं, Astra कोड पढ़ता है, डिवाइस पर बॉट की जाँच करता है और साइन किया हुआ पैकेज बनाता है।
3. **कैटलॉग।** खिलाड़ी उसे एक बटन से इंस्टॉल करते हैं और अपडेट खुद पा जाते हैं। घंटों वाले प्लान पर, बिना घंटों वाले
   प्लान पर, या सबके लिए मुफ़्त: चुनाव आपका।

विवरण: [टेस्ट और वेरिफ़ाइड बॉट](docs/hi/dev/05-test-and-verified.md), [प्लान और घंटे](docs/hi/dev/10-plan-and-hours.md),
[प्रकाशन](docs/hi/dev/06-publishing.md)।

## खुद सब कुछ जोड़ने के मुकाबले

ये प्रोजेक्ट अच्छे हैं, और इनमें से कुछ अपना हिस्सा बेहतर करते हैं। फ़र्क़ इतना है कि आपको कितना लिखना बाकी रहता है।

| | क्या देता है | आपके लिए क्या बचता है |
|---|---|---|
| ADB + OpenCV स्क्रिप्ट | पूरी आज़ादी | कैप्चर की रफ़्तार, विंडो, सेटिंग्स, स्टॉप, लाइसेंस, अपडेट, डिलीवरी |
| scrcpy और उसके Python क्लाइंट | तस्वीर और टच | विज़न, विंडो, सेटिंग्स, लाइसेंस, अपडेट, डिलीवरी |
| Airtest, uiautomator2, Appium | ऐप्स की टेस्टिंग, तस्वीर या इंटरफ़ेस एलिमेंट से खोज | खिलाड़ी वाला हिस्सा: विंडो, लाइसेंस, प्लान, अपडेट, डिलीवरी |
| MaaFramework, ok-script | गेम बॉट के लिए परिपक्व फ़्रेमवर्क | लाइसेंस, प्लान, तैयार ऑडियंस, माउस और कीबोर्ड कंट्रोल वाला प्रोग्राम |
| Astra Qt + SDK | ऊपर की तालिका का सब कुछ | आपके गेम का लॉजिक |

## Astra Qt कब काम नहीं आएगा

- iPhone और iPad: सिर्फ़ Android।
- PC के तौर पर macOS और Linux: Astra Qt एक Windows प्रोग्राम है।
- ऐसे बॉट जो गेम की मेमोरी पढ़ते या बदलते हैं, एंटी-चीट से बचते हैं, खिलाड़ी के बदले निशाना लगाते हैं या रिकॉइल की भरपाई
  करते हैं। ऐसे बॉट स्वीकार नहीं किए जाते: [नियम](docs/hi/dev/07-rules.md)।
- अपने ऐप की उसके इंटरफ़ेस एलिमेंट से टेस्टिंग: इसके लिए Appium और uiautomator2 बने हैं, Astra Qt तस्वीर से काम करता है।
- बिना PC के क्लाउड फ़ार्म: बॉट फ़ोन या एमुलेटर वाले Windows PC पर चलता है।

ऑटोमेशन किसी गेम के नियम तोड़ सकता है, और गेम अकाउंट ब्लॉक कर सकता है। पहले उसके नियम पढ़ें।

## दस्तावेज़

| क्या | कहाँ |
|---|---|
| 10 मिनट में आपका पहला बॉट | [docs/hi/dev/01-quickstart.md](docs/hi/dev/01-quickstart.md) |
| पूरी गाइड | [docs/hi/dev/](docs/hi/dev/README.md) |
| उदाहरण बॉट | [examples/](examples/) |
| प्रोटोकॉल, दूसरी भाषा के बॉट के लिए | [docs/en/PROTOCOL.md](docs/en/PROTOCOL.md) |
| अपने गेम में ब्रिज | [docs/en/GAME_BRIDGE.md](docs/en/GAME_BRIDGE.md) |
| AI असिस्टेंट के लिए | [AGENTS.md](AGENTS.md), [llms.txt](llms.txt) |
| क्या बदला (रूसी में) | [CHANGELOG.md](CHANGELOG.md) |

पैकेज का नाम `astraqt-sdk` है, कोड में `from astra_bot import Bot` लिखा जाता है, कमांड `astra-bot` है।
`pip install astra-bot` किसी और लेखक का अलग पैकेज इंस्टॉल करता है। अगर आपके पास डेवलपर किट वाला SDK 1.2.0 है, तो पहले
उसे हटाएँ: `pip uninstall astra-bot`।

टेस्ट: `pip install -e sdk/python[dev]`, फिर `cd sdk/python` और `python -X utf8 -m pytest -q`।

SDK [Apache 2.0](LICENSE) के तहत आता है। Astra Qt प्रोग्राम खुद इस रिपॉज़िटरी का हिस्सा नहीं है।
