# Translation Review Tracker

> **Status**: All non-English templates (`hi.yaml`, `mr.yaml`, `hi_latn.yaml`, `mr_latn.yaml`) are **DRAFT - needs native speaker review**.
>
> **Gender & Grammar Rule**:
> - In Hindi, *ट्रेन / गाड़ी* is **feminine** — all verbs and participles must stay feminine (`चल रही है`, `पहुँचेगी`, `छूट चुकी है`, `रुकती है`).
> - In Marathi, *गाडी* is **feminine** — all verbs must stay feminine (`धावत आहे`, `पोहोचेल`, `सुटली आहे`, `थांबते`).

| Key | English (`en.yaml`) | Hindi (`hi.yaml`) | Marathi (`mr.yaml`) | Hinglish (`hi_latn.yaml`) | Reviewer | Status |
|---|---|---|---|---|---|---|
| `live_status_running` | Train X is running N min late... | गाड़ी X N मिनट लेट चल रही है... | गाडी X N मिनिटे उशिराने धावत आहे... | Train X N min late chal rahi hai... | TBD | DRAFT |
| `live_status_not_started` | Train X has not started yet... | गाड़ी X अभी शुरू नहीं हुई है... | गाडी X अद्याप सुरू झालेली नाही... | Train X abhi start nahi hui hai... | TBD | DRAFT |
| `live_status_terminated` | Train X has completed its journey... | गाड़ी X अपना सफर पूरा कर चुकी है... | गाडी X ने आपला प्रवास पूर्ण केला आहे... | Train X apna safar poora kar chuki hai... | TBD | DRAFT |
| `live_status_cancelled` | Train X is CANCELLED... | गाड़ी X रद्द (CANCELLED) है... | गाडी X रद्द (CANCELLED) आहे... | Train X CANCELLED hai... | TBD | DRAFT |
| `not_cancelled` | Train X is NOT cancelled... | गाड़ी X रद्द नहीं है... | गाडी X रद्द नाही... | Train X cancel nahi hai... | TBD | DRAFT |
| `train_not_running_on_date` | Train X does not run on date... | गाड़ी X उस तारीख को नहीं चलती... | गाडी X त्या तारखेला धावत नाही... | Train X us date ko nahi chalti... | TBD | DRAFT |
| `train_not_found` | Couldn't find train X... | गाड़ी X डेटाबेस में नहीं मिली... | गाडी X डेटाबेसमध्ये सापडली नाही... | Train X database mein nahi mili... | TBD | DRAFT |
| `provider_unavailable` | Live tracking temporarily unavailable... | लाइव स्टेटस अभी उपलब्ध नहीं है... | लाईव्ह स्थिती तात्पुरती उपलब्ध नाही... | Live status abhi available nahi hai... | TBD | DRAFT |
| `station_eta` | Expected to arrive/depart at... | स्टेशन पर लगभग ... बजे पहुँचेगी... | स्थानकावर ... वाजता पोहोचेल... | Station par ... baje pahunchegi... | TBD | DRAFT |
| `station_eta_departed` | Has already departed... | पहले ही छूट चुकी है... | आधीच सुटली आहे... | Pehle hi nikal chuki hai... | TBD | DRAFT |
| `station_not_on_route` | Does not stop at station... | स्टेशन पर नहीं रुकती है... | स्थानकावर थांबत नाही... | Station par nahi rukti hai... | TBD | DRAFT |
| `delay_info` | Currently running N min late... | अभी N मिनट लेट चल रही है... | सध्या N मिनिटे उशिराने धावत आहे... | Abhi N min late chal rahi hai... | TBD | DRAFT |
| `platform_known` | Expected on Platform P... | प्लेटफॉर्म P पर आने की संभावना... | फलाट क्रमांक P वर येण्याची शक्यता... | Platform P par aane ki ummeed... | TBD | DRAFT |
| `platform_unknown` | Platform not announced yet... | प्लेटफॉर्म अभी घोषित नहीं हुआ... | फलाट अद्याप जाहीर झालेला नाही... | Platform abhi announce nahi hua... | TBD | DRAFT |
| `trains_between_found` | Found N direct trains... | N सीधी ट्रेनें मिलीं... | N थेट गाड्या सापडल्या... | N direct trains mili hain... | TBD | DRAFT |
| `trains_between_empty` | No direct trains found... | कोई सीधी ट्रेन नहीं मिली... | कोणतीही थेट गाडी सापडली नाही... | Koi direct train nahi mili... | TBD | DRAFT |
| `train_schedule` | Schedule for train X... | टाइम टेबल (कुल N स्टॉप)... | वेळापत्रक (एकूण N थांबे)... | Schedule (total N stops)... | TBD | DRAFT |
| `pnr_stub` | PNR lookup coming soon... | पीएनआर सुविधा जल्द आ रही है... | पीएनआर सुविधा लवकरच येत आहे... | PNR feature jald aa raha hai... | TBD | DRAFT |
| `seat_stub` | Seat availability coming soon... | सीट उपलब्धता जल्द आ रही है... | सीट उपलब्धता लवकरच येत आहे... | Seat availability jald aa rahi hai... | TBD | DRAFT |
| `greeting` | Hello! I'm RailMitra... | नमस्ते! मैं रेलमित्र हूँ... | नमस्कार! मी रेलमित्र आहे... | Namaste! Main RailMitra hoon... | TBD | DRAFT |
| `thanks` | You're welcome! | आपका स्वागत है! | आपले स्वागत आहे! | Aapka swagat hai! | TBD | DRAFT |
| `goodbye` | Goodbye! | अलविदा! | निरोप! | Alvida! | TBD | DRAFT |
| `help` | Here's what I can help with... | मैं आपकी इन कामों में मदद कर सकता हूँ... | मी तुम्हाला या गोष्टींसाठी मदत करू शकतो... | Main aapki in cheezon mein madad... | TBD | DRAFT |
| `out_of_scope` | I'm RailMitra... | मैं रेलमित्र हूँ... | मी रेलमित्र आहे... | Main RailMitra hoon... | TBD | DRAFT |
| `ask_train_number` | Which train would you like? | किस ट्रेन की जानकारी चाहते हैं? | कोणत्या गाडीची माहिती हवी आहे? | Kis train ka status dekhna hai? | TBD | DRAFT |
| `ask_station` | Which station should I check? | कौन सा स्टेशन देखना है? | कोणते स्थानक तपासायचे आहे? | Kaun sa station check karna hai? | TBD | DRAFT |
| `ask_from_station` | Departing from? | किस स्टेशन से यात्रा शुरू? | कोणत्या स्थानकावरून? | Kis station se start kar rahe? | TBD | DRAFT |
| `ask_to_station` | Destination station? | किस स्टेशन तक जाना है? | कोणत्या स्थानकावर जायचे? | Kis station tak jaana hai? | TBD | DRAFT |
| `ask_disambiguate_train` | Multiple matching trains... | एक से अधिक मिलती-जुलती ट्रेनें... | एकापेक्षा जास्त गाड्या सापडल्या... | Ek se zyada trains mili hain... | TBD | DRAFT |
| `ask_disambiguate_date` | Tomorrow or yesterday? | आने वाला कल या बीता कल? | उद्या की काल? | Aane wala kal ya beeta kal? | TBD | DRAFT |
| `fallback_clarify` | Didn't quite catch that... | मैं समझ नहीं पाया... | मला नीट समजले नाही... | Mujhe samajh nahi aaya... | TBD | DRAFT |
| `fallback_help_menu` | Still having trouble... | समझने में दिक्कत हो रही है... | समजण्यात अडचण येत आहे... | Samajhne mein dikkat ho rahi... | TBD | DRAFT |
| `kb_answer` | `[UNVERIFIED DRAFT]... Source: {{ source_title }}...` | Drafted in `hi.yaml`, `hi_latn.yaml`, `mr.yaml` | Pending | DRAFT |
| `kb_no_match` | `I don't have verified information on that rule yet...` | Drafted in `hi.yaml`, `hi_latn.yaml`, `mr.yaml` | Pending | DRAFT |
