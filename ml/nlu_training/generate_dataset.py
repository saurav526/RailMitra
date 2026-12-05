"""Generate multilingual training_utterances.csv (40+ per intent per language: en, hi, hi-Latn, mr, mr-Latn)."""

import csv
from pathlib import Path

from ml.nlu_training.generate_dataset_en import EN_UTTERANCES

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_CSV = REPO_ROOT / "data" / "nlu" / "training_utterances.csv"

TRAINS = ["12951", "12627", "12124", "12301", "22225", "12263", "12009", "12801"]
TRAINS_DEVA = ["१२९५१", "१२६२७", "१२१२४", "१२३०१", "२२२२५"]
STATIONS_HI = ["पुणे", "सूरत", "नई दिल्ली", "वडोदरा", "भोपाल", "कानपुर", "जयपुर", "नागपुर"]
STATIONS_MR = ["पुणे", "मुंबई", "नवी दिल्ली", "सोलापूर", "नागपूर", "कोल्हापूर", "ठाणे", "कल्याण"]
STATIONS_LATN = ["pune", "delhi", "mumbai", "surat", "bhopal", "jaipur", "nagpur", "kanpur"]

LANG_PATTERNS: dict[str, dict[str, list[str]]] = {
    "hi": {
        "live_status": [
            "{t} कहाँ है?", "{td} अभी कहा है", "{t} की लाइव लोकेशन बताओ", "ट्रेन {t} किधर है अभी",
            "{t} का रनिंग स्टेटस क्या है", "गाड़ी {t} कहाँ पहुंची है", "{td}??", "{t} स्टेटस बताइए",
        ],
        "arrival_time": [
            "{t} {s} कब पहुँचेगी?", "{td} {s} कितने बजे आएगी", "ट्रेन {t} {s} पर कब आएगी",
            "{t} के {s} पहुंचने का टाइम क्या है", "{s} पर {t} कब पहुंचेगी", "अनुमानित समय {t} {s}",
        ],
        "departure_time": [
            "{t} {s} से कब छूटेगी?", "{td} {s} से कब निकलेगी", "ट्रेन {t} का {s} से प्रस्थान समय क्या है",
            "{t} कितने बजे रवाना होगी {s} से", "{s} से {t} कब चलेगी", "डिपार्चर टाइम {t} {s}",
        ],
        "delay_info": [
            "{t} कितनी लेट है?", "{td} कितना लेट चल रही है", "क्या ट्रेन {t} समय पर है",
            "{t} में कितनी देर है", "मुंबई राजधानी कितनी लेट है", "गाड़ी {t} लेट है क्या आज",
        ],
        "platform_info": [
            "{t} {s} के किस प्लेटफॉर्म पर आएगी?", "{td} कौन से प्लेटफार्म पर आएगी {s} में",
            "{s} पर {t} का प्लेटफॉर्म नंबर क्या है", "ट्रेन {t} किस प्लेटफॉर्म पर लगेगी",
            "प्लेटफार्म नंबर बताओ {t} का", "{t} {s} प्लेटफॉर्म",
        ],
        "trains_between": [
            "{s} से {s2} के लिए ट्रेन बताओ", "{s} से {s2} कल कौन सी ट्रेन है",
            "{s} और {s2} के बीच की गाड़ियाँ दिखाओ", "आज {s} से {s2} जाने वाली ट्रेनें",
            "{s} से {s2} ट्रेन टाइम टेबल", "{s} से {s2} तक ट्रेन",
        ],
        "train_schedule": [
            "{t} का पूरा टाइम टेबल बताओ", "{td} कहाँ कहाँ रुकती है", "ट्रेन {t} का रूट दिखाओ",
            "{t} के सभी स्टॉप्स बताइए", "{t} शेड्यूल", "गाड़ी {t} का पूरा रास्ता",
        ],
        "pnr_status": [
            "मेरा पीएनआर 1234567890 चेक करो", "पीएनआर स्टेटस बताओ", "मेरा टिकट कन्फर्म हुआ क्या",
            "पीएनआर नंबर 9876543210 की स्थिति", "क्या मेरा वेटिंग टिकट कन्फर्म हो गया", "पीएनआर चेक",
        ],
        "seat_availability": [
            "{t} में सीट खाली है क्या?", "कल {t} में 3A सीट उपलब्ध है क्या",
            "क्या {t} में टिकट मिल जाएगी", "{s} से {s2} सीट उपलब्धता", "स्लीपर में कितनी सीट बची है {t}",
        ],
        "cancellations": [
            "क्या {t} आज रद्द है?", "{td} कैंसल हुई है क्या", "आज कौन सी ट्रेनें रद्द हैं",
            "ट्रेन {t} चल रही है या रद्द है", "क्या {t} कल कैंसल रहेगी", "रद्द स्टेटस {t}",
        ],
        "help": [
            "मदद करो", "आप क्या कर सकते हो", "रेलमित्र कैसे इस्तेमाल करें", "मेनू दिखाओ", "सहायता चाहिए", "उदाहरण बताओ",
        ],
        "greeting": [
            "नमस्ते", "नमस्कार जी", "सुप्रभात", "हेलो रेलमित्र", "कैसे हो", "नमस्ते भाई",
        ],
        "thanks": [
            "धन्यवाद", "बहुत शुक्रिया", "शुक्रिया जी", "जानकारी के लिए धन्यवाद", "थैंक्स", "बहुत बहुत धन्यवाद",
        ],
        "goodbye": [
            "अलविदा", "बाय", "फिर मिलेंगे", "चलो बाय", "ठीक है बाय", "धन्यवाद बाय",
        ],
        "out_of_scope": [
            "आज मौसम कैसा है", "क्रिकेट मैच किसने जीता", "कोई चुटकुला सुनाओ",
            "पनीर की सब्जी कैसे बनाएं", "आज पेट्रोल का भाव क्या है", "दिल्ली से मुंबई की फ्लाइट",
        ],
    },
    "hi-Latn": {
        "live_status": [
            "{t} kahan hai abhi", "{t} kidhar hai", "train {t} kaha pahunchi", "{t} live status batao",
            "gaadi {t} kahaan h", "{t} abhi kahan par hai", "mumbai rajdhani kahan hai", "{t} status?",
        ],
        "arrival_time": [
            "{t} {s} kab pahunchegi", "{t} {s} kitne baje aayegi", "train {t} {s} kb pahuchegi",
            "{s} par {t} kab pohonchegi", "{t} ka arrival time {s}", "kab tak aayegi {t} {s}",
        ],
        "departure_time": [
            "{t} {s} se kab niklegi", "{t} {s} se kab chhutegi", "train {t} kab ravana hogi {s} se",
            "nikalne ka time kya hai {t} ka {s} se", "{t} {s} se kb chalegi", "departure {t} {s}",
        ],
        "delay_info": [
            "{t} kitni late hai", "{t} kitna late chal rahi hai", "kya {t} time par hai",
            "kitni der se chal rahi h {t}", "mumbai rajdhani kitni late h", "{t} late hai kya aaj",
        ],
        "platform_info": [
            "{t} {s} par kaun se platform par aayegi", "{t} kis platform pe aayegi {s}",
            "{s} pe {t} ka platform number kya hai", "kaunsi pf par lagegi {t}", "platform batao {t} {s}",
        ],
        "trains_between": [
            "{s} se {s2} ke liye trains batao", "{s} se {s2} kal kaun si train hai",
            "{s} aur {s2} ke beech trains", "aaj {s} se {s2} jaane wali gaadi", "{s} to {s2} train kal",
        ],
        "train_schedule": [
            "{t} ka pura timetable batao", "{t} kahan kahan rukti hai", "train {t} ke stops batao",
            "{t} ka route kya hai", "gaadi {t} ka schedule dikhao", "{t} ke halts",
        ],
        "pnr_status": [
            "mera pnr 1234567890 check karo", "pnr status batao", "mera ticket confirm hua kya",
            "pnr 9876543210 status", "waiting ticket confirm hua kya pnr", "pnr check karo",
        ],
        "seat_availability": [
            "{t} mein seat khali hai kya", "kal {t} mein 3A seat hai kya",
            "ticket mil jayegi kya {t} mein", "{s} se {s2} seat availability", "sleeper seat {t}",
        ],
        "cancellations": [
            "kya {t} aaj cancel hai", "{t} cancel hui hai kya", "{t} radd toh nahi hui",
            "aaj {t} chal rahi hai ya cancel", "cancel status {t}", "kya {t} kal radd hai",
        ],
        "help": [
            "madad karo", "kya kar sakte ho", "kaise use kare railmitra", "menu dikhao", "kya puch sakta hoon",
        ],
        "greeting": [
            "namaste", "hello ji", "namaskar", "kaise ho", "hi bhai", "namaste railmitra",
        ],
        "thanks": [
            "shukriya", "dhanyawad", "bahut shukriya", "ok thanks ji", "bohot dhanyavaad",
        ],
        "goodbye": [
            "alvida", "chalta hoon bye", "phir milenge", "ok tata bye", "bye dost",
        ],
        "out_of_scope": [
            "aaj mausam kaisa hai", "cricket match kab hai", "koi joke sunao",
            "chai kaise banaye", "aaj gold rate kya hai", "uber book karo",
        ],
    },
    "mr": {
        "live_status": [
            "{t} आता कुठे आहे?", "{td} सध्या कोठे आहे", "गाडी {t} कुठे पोहोचली आहे",
            "{t} चे लाईव्ह लोकेशन सांगा", "{td}??", "ट्रेन {t} चा स्टेटस काय आहे",
        ],
        "arrival_time": [
            "{t} {s} ला कधी पोहोचेल?", "{td} {s} ला किती वाजता येईल", "गाडी {t} {s} वर कधी पोचेल",
            "{t} चे {s} येथे येण्याची वेळ काय", "{s} ला {t} कधी पोहोचणार",
        ],
        "departure_time": [
            "{t} {s} पासून कधी सुटेल?", "{td} {s} वरून कधी निघेल", "गाडी {t} {s} ला किती वाजता सुटते",
            "{s} पासून {t} निघण्याची वेळ सांगा", "डिपार्चर वेळ {t} {s}",
        ],
        "delay_info": [
            "{t} किती उशिराने धावत आहे?", "{td} किती लेट आहे", "गाडी {t} वेळेवर आहे का",
            "{t} ला किती उशीर झाला आहे", "डेक्कन क्वीन किती उशिरा आहे",
        ],
        "platform_info": [
            "{t} {s} मध्ये कोणत्या प्लॅटफॉर्मवर येईल?", "{td} फलाट क्रमांक किती आहे {s} ला",
            "{s} येथे {t} कोणत्या फलाटावर येईल", "प्लॅटफॉर्म नंबर सांगा {t} {s}",
        ],
        "trains_between": [
            "{s} ते {s2} गाड्या दाखवा", "{s} पासून {s2} पर्यंत उद्या कोणती गाडी आहे",
            "{s} आणि {s2} दरम्यानच्या गाड्या सांगा", "आज {s} ते {s2} ट्रेन",
        ],
        "train_schedule": [
            "{t} चे वेळापत्रक सांगा", "{td} कुठे कुठे थांबते", "गाडी {t} चा पूर्ण मार्ग दाखवा",
            "{t} चे सर्व थांबे सांगा", "{t} टाइमटेबल",
        ],
        "pnr_status": [
            "माझा पीएनआर 1234567890 तपासा", "पीएनआर स्टेटस सांगा", "माझे तिकीट कन्फर्म झाले का",
            "पीएनआर 9876543210 स्थिती", "वेटिंग तिकीट कन्फर्म होईल का",
        ],
        "seat_availability": [
            "{t} मध्ये जागा उपलब्ध आहे का?", "उद्या {t} मध्ये सीट आहे का",
            "{t} मध्ये तिकीट मिळेल का", "{s} ते {s2} सीट उपलब्धता",
        ],
        "cancellations": [
            "आज {t} रद्द आहे का?", "{td} कॅन्सल झाली आहे का", "गाडी {t} आज धावणार आहे का",
            "रद्द झालेल्या गाड्या सांगा", "{t} रद्द स्थिती",
        ],
        "help": [
            "मदत करा", "तुम्ही काय करू शकता", "रेलमित्र कसे वापरावे", "मेनू दाखवा", "माहिती द्या",
        ],
        "greeting": [
            "नमस्कार", "शुभ सकाळ", "हॅलो रेलमित्र", "नमस्ते", "कसे आहात",
        ],
        "thanks": [
            "धन्यवाद", "खूप आभार", "माहितीबद्दल धन्यवाद", "आभारी आहे", "थँक्स",
        ],
        "goodbye": [
            "निरोप", "बाय", "पुन्हा भेटू", "चला बाय", "धन्यवाद बाय",
        ],
        "out_of_scope": [
            "आज हवामान कसे आहे", "क्रिकेट सामना कोणी जिंकला", "एक विनोद सांगा",
            "आज सोन्याचा भाव काय आहे", "पुणे ते मुंबई बस",
        ],
    },
    "mr-Latn": {
        "live_status": [
            "{t} kuthe ahe ata", "{t} kothe aahe", "gadi {t} kuthe pohochli ahe",
            "{t} live status sanga", "train {t} kuthe ahe", "{t} kiti lavkar yete",
        ],
        "arrival_time": [
            "{t} {s} la kadhi pohochel", "{t} {s} la kiti vajta yeil", "gadi {t} {s} kadhi pochel",
            "{s} var {t} kadhi pohochlnar", "arrival time {t} {s}",
        ],
        "departure_time": [
            "{t} {s} pasun kadhi sutel", "{t} {s} varun kadhi nighel", "gadi {t} {s} kadhi sutte",
            "{s} pasun {t} nighnyachi vel", "departure {t} {s}",
        ],
        "delay_info": [
            "{t} kiti ushir ahe", "{t} kiti ushira aahe", "gadi {t} velevar ahe ka",
            "deccan queen kiti ushir ahe", "{t} late ahe ka",
        ],
        "platform_info": [
            "{t} {s} la kontya platform var yeil", "{t} kuthlya falat var yeil {s}",
            "{s} la {t} platform number sanga", "konta platform ahe {t} sathi",
        ],
        "trains_between": [
            "{s} pasun {s2} paryant trains sanga", "{s} te {s2} udya konti gadi ahe",
            "{s} ani {s2} madhlya gadya dakhva", "aaj {s} te {s2} train",
        ],
        "train_schedule": [
            "{t} che velapatrak sanga", "{t} kuthe kuthe thambte", "gadi {t} cha route sanga",
            "{t} che thambanyache thikan", "schedule {t}",
        ],
        "pnr_status": [
            "maza pnr 1234567890 check kara", "pnr status sanga", "maza ticket confirm jhala ka",
            "pnr 9876543210 sthiti", "waiting ticket confirm hoil ka",
        ],
        "seat_availability": [
            "{t} madhe jaga ahe ka", "udya {t} madhe seat uplabdha ahe ka",
            "{t} madhe ticket milel ka", "{s} te {s2} seat availability",
        ],
        "cancellations": [
            "aaj {t} radd ahe ka", "{t} cancel jhali ahe ka", "gadi {t} aaj chalnar ahe ka",
            "radd gadi status {t}", "{t} cancel ahe ka",
        ],
        "help": [
            "madat kara", "tumhi kay karu shakta", "kase vaprave railmitra", "menu dakhva",
        ],
        "greeting": [
            "namaskar", "hello", "shubh sakal", "kase ahat", "namaskar railmitra",
        ],
        "thanks": [
            "dhanyavad", "khup abhar", "abhari ahe", "thanks", "dhanyawad",
        ],
        "goodbye": [
            "bye", "punha bhetu", "chala bye", "nirop", "ok bye",
        ],
        "out_of_scope": [
            "aaj havaman kase ahe", "cricket match kon jinkla", "ek vinod sanga",
            "aaj petrol cha bhav kay", "pune te mumbai bus",
        ],
    },
}


def _expand_templates(lang: str, templates: list[str], target: int = 44) -> list[str]:
    stations = STATIONS_HI if lang == "hi" else (STATIONS_MR if lang == "mr" else STATIONS_LATN)
    out: list[str] = []
    idx = 0
    while len(out) < target:
        tmpl = templates[idx % len(templates)]
        t = TRAINS[idx % len(TRAINS)]
        td = TRAINS_DEVA[idx % len(TRAINS_DEVA)]
        s = stations[idx % len(stations)]
        s2 = stations[(idx + 3) % len(stations)]
        out.append(tmpl.format(t=t, td=td, s=s, s2=s2))
        idx += 1
    return out


def main() -> None:
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    rows: list[tuple[str, str, str, str]] = []

    for intent, texts in EN_UTTERANCES.items():
        for txt in texts:
            rows.append((txt, intent, "en", "handwritten"))

    for lang, intent_map in LANG_PATTERNS.items():
        for intent, templates in intent_map.items():
            for txt in _expand_templates(lang, templates, target=44):
                rows.append((txt, intent, lang, "handwritten"))

    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["text", "intent", "language", "source"])
        writer.writerows(rows)

    print(f"Generated {len(rows)} multilingual utterances -> {OUT_CSV}")


if __name__ == "__main__":
    main()
