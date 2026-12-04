"""LifeLink AI navigation assistant — knowledge base (Phase 3).

The assistant is RULE-BASED, not an LLM: it matches the user's message
against keyword sets in English, Urdu, Pashto and Roman Urdu, and answers
only from the templates below — all of which point at the app's own
verified pages or public emergency numbers. It can NEVER:

- diagnose, prescribe, suggest a medicine or a dose, or interpret a
  symptom/lab result (clinical keywords -> the refusal template),
- answer freely about health (anything it does not recognise -> the
  fallback template with links to real pages).

Red-flag (urgent-symptom) keywords are checked FIRST on every message:
a match returns ONLY the escalation card (call 1122 / 115 now) and no
other text. The assistant never chats about a red flag.

Language codes used here: 'en', 'ur', 'ps', 'roman' (Roman Urdu).
The router maps the UI language 'ur-roman' to 'roman'.
"""

# --------------------------------------------------------------------------
# Red flags — urgent symptoms. A match anywhere in the message escalates.
# Keep these as short substrings; matching is substring-based on the
# normalised (lowercased) message.
# --------------------------------------------------------------------------
RED_FLAGS: dict[str, list[str]] = {
    "en": [
        "chest pain", "chest pressure", "crushing chest", "heart attack",
        "can't breathe", "cannot breathe", "difficulty breathing",
        "shortness of breath", "heavy bleeding", "bleeding heavily",
        "blood won't stop", "unconscious", "fainted", "passed out",
        "not responding", "seizure", "convulsion", "stroke",
        "face droop", "slurred speech", "arm weakness",
        "choking", "can't swallow", "severe burn", "burned badly",
        "head injury", "vomiting blood", "coughing blood",
        "severe allergic", "throat swelling", "anaphylaxis",
        "suicide", "kill myself", "self-harm", "self harm",
        "overdose", "poisoned", "snake bite", "snakebite",
        "severe abdominal pain", "stomach pain severe",
    ],
    "ur": [
        "سینے میں درد", "سینے پر دباؤ", "دل کا دورہ",
        "سانس نہیں آ رہی", "سانس لینے میں دشواری", "سانس بند",
        "خون بہہ رہا", "خون نہیں رک رہا", "بے ہوش", "ہوش نہیں",
        "دورہ", "مرگی", "فالج", "منہ ٹیڑھا", "بولنے میں دشواری",
        "گلے میں کچھ پھنس", "گلا بند", "جل گیا", "شدید جلن",
        "سر پر چوٹ", "خون کی قے", "خون کھانسی",
        "شدید الرجی", "گلا سوج", "خودکشی", "خود کو مار",
        "زہر کھا", "سانپ نے کاٹا", "پیٹ میں شدید درد",
    ],
    "ps": [
        "د زړه درد", "په سینه کې درد", "د زړه حمله",
        "ساه نه شم اخیستی", "ساه اخیستل ګران", "ساه بنده",
        "وینه بهېږي", "وینه نه درېږي", "بې هوښه", "هوښ نه لري",
        "مرګی", "فلج", "خوله کاږه", "خبرو کې ستونزه",
        "په ستوني کې څه بند", "ستونی بند", "سوځېدلی", "سخت سوځېدنه",
        "په سر ټپ", "وینه قې", "وینه ټوخی",
        "سخت الرجی", "ستونی پړسېدلی", "ځان وژنه", "ځان وژنم",
        "زهر خوړلي", "مار چیچلی", "په ګېډه کې سخت درد",
    ],
    "roman": [
        "seenay mein dard", "seene mein dard", "dil ka dora", "heart attack",
        "saans nahi aa rahi", "saans lene mein mushkil", "saans band",
        "khoon beh raha", "khoon nahi ruk raha", "behosh", "hosh nahi",
        "dora", "mirgi", "falij", "munh tedha", "bolne mein mushkil",
        "gale mein kuch phans", "gala band", "jal gaya", "shadeed jalan",
        "sar par chot", "khoon ki qe", "khoon khansi",
        "shadeed allergy", "gala sooj", "khudkushi", "khud ko maar",
        "zeher kha", "saanp ne kata", "pait mein shadeed dard",
        "khudkushi karna", "marna chahta",
    ],
}

RED_FLAG_ANSWERS: dict[str, str] = {
    "en": (
        "This sounds like an emergency. Call Rescue 1122 now — or Edhi 115. "
        "Do not wait. Go to the nearest hospital emergency department, or ask "
        "someone nearby to take you. I cannot give medical advice; only emergency "
        "services can help right now."
    ),
    "ur": (
        "یہ ایمرجنسی لگتی ہے۔ ابھی ریسکیو 1122 پر کال کریں — یا ایدھی 115 پر۔ "
        "انتظار نہ کریں۔ قریبی ہسپتال کے ایمرجنسی وارڈ جائیں، یا کسی سے کہیں کہ "
        "آپ کو لے جائے۔ میں طبی مشورہ نہیں دے سکتا؛ اس وقت صرف ایمرجنسی سروسز "
        "مدد کر سکتی ہیں۔"
    ),
    "ps": (
        "دا بېړنی حالت ښکاري. همدا اوس ریسکیو 1122 ته زنګ ووهئ — یا ایدهي 115 ته. "
        "انتظار مه کوئ. نږدې روغتون بېړنۍ څانګې ته لاړ شئ، یا له چا وغواړئ چې "
        "تاسو بوځي. زه طبي مشوره نه شم ورکولی؛ همدا اوس یوازې بېړني خدمتونه "
        "مرسته کولی شي."
    ),
    "roman": (
        "Ye emergency lagti hai. Abhi Rescue 1122 par call karein — ya Edhi 115 par. "
        "Intezar na karein. Qareebi hospital ke emergency ward jayein, ya kisi se kahein "
        "ke aap ko le jaye. Main tibbi mashwara nahi de sakta; is waqt sirf emergency "
        "services madad kar sakti hain."
    ),
}

# --------------------------------------------------------------------------
# Clinical refusal — medicine / dose / treatment / diagnosis requests.
# --------------------------------------------------------------------------
CLINICAL_KEYWORDS: dict[str, list[str]] = {
    "en": [
        "medicine", "medication", "dose", "dosage", "prescription",
        "treatment", "diagnosis", "diagnose", "what should i take",
        "which medicine", "what medicine", "cure", "antibiotic",
        "painkiller", "tablet", "capsule", "injection",
    ],
    "ur": [
        "دوا", "دوائی", "خوراک", "نسخہ", "علاج", "تشخیص",
        "کونسی دوا", "کون سی دوا", "کیا لوں", "کیا کھاؤں",
        "گولی", "انجکشن", "اینٹی بائیوٹک",
    ],
    "ps": [
        "درمل", "دوا", "خوراک", "نسخه", "درملنه", "تشخیص",
        "کوم درمل", "څه وخورم", "ګولۍ", "پیچکارۍ",
    ],
    "roman": [
        "dawa", "dawai", "khurak", "dose", "nuskha", "ilaj", "tashkhees",
        "konsi dawa", "kon si dawa", "kya loon", "kya khaon",
        "goli", "injection", "antibiotic", "tablet",
    ],
}

CLINICAL_ANSWERS: dict[str, str] = {
    "en": (
        "I can't give medical advice, suggest a medicine, or say what dose to "
        "take — that is a doctor's job, and a wrong suggestion can be dangerous. "
        "If you feel unwell, please see a doctor, or call Rescue 1122 if it is "
        "urgent. I can help you find a doctor, a hospital, a pharmacy or "
        "first-aid information."
    ),
    "ur": (
        "میں طبی مشورہ نہیں دے سکتا، نہ کوئی دوا تجویز کر سکتا ہوں اور نہ خوراک بتا "
        "سکتا ہوں — یہ ڈاکٹر کا کام ہے، اور غلط مشورہ خطرناک ہو سکتا ہے۔ اگر آپ "
        "کی طبیعت خراب ہے تو ڈاکٹر سے ملیں، یا ایمرجنسی ہو تو ریسکیو 1122 پر کال "
        "کریں۔ میں آپ کو ڈاکٹر، ہسپتال، دواخانہ یا ابتدائی طبی امداد کی معلومات "
        "تلاش کرنے میں مدد کر سکتا ہوں۔"
    ),
    "ps": (
        "زه طبي مشوره نه شم ورکولی، نه درمل وړاندیز کولی شم او نه خوراک ښودلی شم — "
        "دا د ډاکټر کار دی، او ناسم مشوره خطرناکه کېدای شي. که مو روغتیا خرابه وي، "
        "ډاکټر ته ورشئ، یا که بېړنی حالت وي نو ریسکیو 1122 ته زنګ ووهئ. زه تاسو سره "
        "د ډاکټر، روغتون، درملتون یا لومړنۍ مرستې معلوماتو په موندلو کې مرسته کولی شم."
    ),
    "roman": (
        "Main tibbi mashwara nahi de sakta, na koi dawa tajweez kar sakta hoon aur na "
        "khurak bata sakta hoon — ye doctor ka kaam hai, aur ghalat mashwara khatarnak "
        "ho sakta hai. Agar aap ki tabiyat kharab hai to doctor se milein, ya emergency "
        "ho to Rescue 1122 par call karein. Main aap ko doctor, hospital, dawakhana ya "
        "ibtedai tibbi imdad ki maloomat talash karne mein madad kar sakta hoon."
    ),
}


# --------------------------------------------------------------------------
# Navigation + general-info intents.
# Each intent: keywords per language, a short answer per language, and
# links (label per language, path). Answers only describe what the linked
# page does or repeat the app's own verified public facts — never advice.
# --------------------------------------------------------------------------
# Link labels reused across intents (label per language, path).
L = {
    "doctors": ({"en": "Find a Doctor", "ur": "ڈاکٹر تلاش کریں", "ps": "ډاکټر ومومئ", "roman": "Doctor talash karein"}, "/doctors"),
    "appointments": ({"en": "My Appointments", "ur": "میری ملاقاتیں", "ps": "زما ملاقاتونه", "roman": "Meri mulaqatein"}, "/appointments"),
    "hospitals": ({"en": "Find Hospitals", "ur": "ہسپتال تلاش کریں", "ps": "روغتونونه ومومئ", "roman": "Hospital talash karein"}, "/hospitals"),
    "blood_request": ({"en": "Request Blood", "ur": "خون کی درخواست", "ps": "د وینې غوښتنه", "roman": "Khoon ki darkhwast"}, "/blood/request"),
    "find_donor": ({"en": "Find Donors", "ur": "عطیہ دہندگان تلاش کریں", "ps": "وینې ورکوونکي ومومئ", "roman": "Donor talash karein"}, "/blood/find"),
    "donate": ({"en": "Register as a Donor", "ur": "عطیہ دہندہ بنیں", "ps": "د وینې ورکوونکي په توګه نوم لیکنه", "roman": "Donor banein"}, "/blood/register"),
    "pharmacy": ({"en": "Pharmacy & Medicines", "ur": "دواخانہ اور ادویات", "ps": "درملتون او درمل", "roman": "Dawakhana aur adviyat"}, "/pharmacy"),
    "labs": ({"en": "Diagnostic Labs", "ur": "تشخیصی لیبارٹریاں", "ps": "تشخیصي لابراتوارونه", "roman": "Labs"}, "/labs"),
    "ambulance": ({"en": "Ambulance & Transport", "ur": "ایمبولینس اور ٹرانسپورٹ", "ps": "امبولانس او ترانسپورټ", "roman": "Ambulance aur transport"}, "/ambulance"),
    "first_aid": ({"en": "First Aid Guides", "ur": "ابتدائی طبی امداد", "ps": "لومړنۍ مرستې لارښوونې", "roman": "First aid guides"}, "/first-aid"),
    "emergency": ({"en": "Emergency", "ur": "ایمرجنسی", "ps": "بېړنی حالت", "roman": "Emergency"}, "/emergency"),
    "organ": ({"en": "Organ Donation", "ur": "اعضاء کا عطیہ", "ps": "د غړو ډالۍ", "roman": "Organ donation"}, "/organ"),
    "disease": ({"en": "Disease Prediction", "ur": "بیماری کی پیش گوئی", "ps": "د ناروغۍ وړاندوینه", "roman": "Bimari ki paishgoi"}, "/disease"),
    "health_lab": ({"en": "AI Health Lab", "ur": "اے آئی ہیلتھ لیب", "ps": "اے ای روغتیا لابراتوار", "roman": "AI Health Lab"}, "/health-lab"),
    "my_health": ({"en": "My Health", "ur": "میری صحت", "ps": "زما روغتیا", "roman": "Meri sehat"}, "/my-health"),
    "timeline": ({"en": "My Health Timeline", "ur": "میری صحت کی ٹائم لائن", "ps": "زما د روغتیا مهال وېش", "roman": "Meri sehat ki timeline"}, "/timeline"),
    "family": ({"en": "Family Health", "ur": "خاندان کی صحت", "ps": "د کورنۍ روغتیا", "roman": "Khandan ki sehat"}, "/family"),
    "learn": ({"en": "Health Education", "ur": "صحت کی تعلیم", "ps": "روغتیا زده کړه", "roman": "Sehat ki taleem"}, "/learn"),
    "help": ({"en": "Community Help", "ur": "کمیونٹی مدد", "ps": "د ټولنې مرسته", "roman": "Community madad"}, "/help"),
    "drives": ({"en": "Blood Drives", "ur": "بلڈ ڈرائیوز", "ps": "د وینې کمپاینونه", "roman": "Blood drives"}, "/drives"),
    "maternal": ({"en": "Mother & Child Health", "ur": "ماں اور بچے کی صحت", "ps": "د مور او ماشوم روغتیا", "roman": "Maa aur bache ki sehat"}, "/maternal"),
    "elderly": ({"en": "Elderly Help", "ur": "بزرگوں کی مدد", "ps": "د زړو مرسته", "roman": "Buzurgon ki madad"}, "/elderly"),
    "community": ({"en": "Community", "ur": "کمیونٹی", "ps": "ټولنه", "roman": "Community"}, "/community"),
    "marketplace": ({"en": "Marketplace", "ur": "بازار", "ps": "بازار", "roman": "Marketplace"}, "/marketplace"),
    "campaigns": ({"en": "Campaigns", "ur": "مہمات", "ps": "کمپاینونه", "roman": "Campaigns"}, "/campaigns"),
    "mental_health": ({"en": "Mental Health Support", "ur": "ذہنی صحت کی مدد", "ps": "رواني روغتیا مرسته", "roman": "Zehni sehat ki madad"}, "/mental-health"),
    "notifications": ({"en": "Notifications", "ur": "اطلاعات", "ps": "خبرتیاوې", "roman": "Notifications"}, "/notifications"),
    "privacy": ({"en": "Privacy Centre", "ur": "پرائیویسی سینٹر", "ps": "د محرمیت مرکز", "roman": "Privacy centre"}, "/privacy"),
    "assistant": ({"en": "AI Assistant", "ur": "اے آئی معاون", "ps": "اے ای مرستیال", "roman": "AI assistant"}, "/assistant"),
    "services": ({"en": "Health Services", "ur": "صحت کی خدمات", "ps": "روغتیا خدمتونه", "roman": "Sehat ki khidmat"}, "/services"),
}


def _intent(keywords, answers, links):
    return {"keywords": keywords, "answers": answers, "links": links}


INTENTS: list[dict] = [
    {
        "id": "greeting",
        "keywords": {
            "en": ["hello", "hi", "hey", "good morning", "good afternoon", "salam", "assalam"],
            "ur": ["سلام", "السلام", "صبح بخیر", "ہیلو"],
            "ps": ["سلام", "سهار مو په خیر", "ښه ورځ"],
            "roman": ["salam", "assalam", "hello", "hi", "subah bakhair", "aoa"],
        },
        "answers": {
            "en": "Hello! I can help you find things in LifeLink AI — a doctor, a hospital, a blood donor, a pharmacy, first-aid guides, and more. What do you need?",
            "ur": "السلام علیکم! میں LifeLink AI میں چیزیں تلاش کرنے میں آپ کی مدد کر سکتا ہوں — ڈاکٹر، ہسپتال، خون کا عطیہ دہندہ، دواخانہ، ابتدائی طبی امداد کی رہنمائی اور بہت کچھ۔ آپ کو کیا چاہیے؟",
            "ps": "سلام! زه تاسو سره په LifeLink AI کې د شیانو په موندلو کې مرسته کولی شم — ډاکټر، روغتون، د وینې ورکوونکی، درملتون، د لومړنۍ مرستې لارښوونې او نور. تاسو څه ته اړتیا لرئ؟",
            "roman": "Salam! Main LifeLink AI mein cheezein talash karne mein aap ki madad kar sakta hoon — doctor, hospital, khoon ka donor, dawakhana, first aid guides aur bohat kuch. Aap ko kya chahiye?",
        },
        "links": [L["services"], L["doctors"], L["blood_request"]],
    },
    {
        "id": "capabilities",
        "keywords": {
            "en": ["what can you do", "what do you do", "help me", "how can you help", "your features", "options"],
            "ur": ["تم کیا کر سکتے", "آپ کیا کر سکتے", "مدد کریں", "کیا کر سکتے ہو", "خصوصیات"],
            "ps": ["څه کولی شې", "تاسو څه کولی شئ", "مرسته وکړئ", "ځانګړتیاوې"],
            "roman": ["kya kar sakte ho", "tum kya kar sakte", "madad karein", "features", "kya kya hai"],
        },
        "answers": {
            "en": "I help you find your way around LifeLink AI: doctors, hospitals, blood donors and requests, pharmacies, labs, ambulances, first-aid guides, organ donation information, and your own health record. I never give medical advice — for anything urgent, call Rescue 1122.",
            "ur": "میں LifeLink AI میں آپ کی رہنمائی کرتا ہوں: ڈاکٹر، ہسپتال، خون کے عطیہ دہندگان اور درخواستیں، دواخانے، لیبارٹریاں، ایمبولینس، ابتدائی طبی امداد کی رہنمائی، اعضاء کے عطیے کی معلومات، اور آپ کا اپنا صحت کا ریکارڈ۔ میں طبی مشورہ کبھی نہیں دیتا — ایمرجنسی کے لیے ریسکیو 1122 پر کال کریں۔",
            "ps": "زه تاسو سره په LifeLink AI کې لارښوونه کوم: ډاکټران، روغتونونه، د وینې ورکوونکي او غوښتنې، درملتونونه، لابراتوارونه، امبولانس، د لومړنۍ مرستې لارښوونې، د غړو د ډالۍ معلومات، او ستاسو خپل روغتیا ریکارډ. زه هېڅکله طبي مشوره نه ورکوم — د بېړني حالت لپاره ریسکیو 1122 ته زنګ ووهئ.",
            "roman": "Main LifeLink AI mein aap ki rehnumai karta hoon: doctor, hospital, khoon ke donor aur darkhwastein, dawakhane, labs, ambulance, first aid guides, organ donation ki maloomat, aur aap ka apna sehat ka record. Main tibbi mashwara kabhi nahi deta — emergency ke liye Rescue 1122 par call karein.",
        },
        "links": [L["services"], L["my_health"], L["emergency"]],
    },
    {
        "id": "find_doctor",
        "keywords": {
            "en": ["doctor", "physician", "specialist", "cardiologist", "surgeon", "pediatrician", "gynecologist", "dermatologist"],
            "ur": ["ڈاکٹر", "طبیب", "ماہر", "دل کا ڈاکٹر", "سرجن"],
            "ps": ["ډاکټر", "طبیب", "متخصص", "د زړه ډاکټر", "جراح"],
            "roman": ["doctor", "daktar", "specialist", "mahir", "dil ka doctor"],
        },
        "answers": {
            "en": "You can find doctors by specialty and city in the doctor directory, and request an appointment from a doctor's page. Appointments are requests — the hospital confirms them.",
            "ur": "ڈاکٹر ڈائرکٹری میں آپ مہارت اور شہر کے حساب سے ڈاکٹر تلاش کر سکتے ہیں، اور ڈاکٹر کے صفحے سے ملاقات کی درخواست کر سکتے ہیں۔ ملاقاتیں درخواستیں ہیں — ہسپتال ان کی تصدیق کرتا ہے۔",
            "ps": "د ډاکټرانو په لارښود کې تاسو د تخصص او ښار له مخې ډاکټر موندلی شئ، او د ډاکټر له پاڼې څخه د ملاقات غوښتنه کولی شئ. ملاقاتونه غوښتنې دي — روغتون یې تاییدوي.",
            "roman": "Doctor directory mein aap specialty aur sheher ke hisab se doctor talash kar sakte hain, aur doctor ke page se mulaqat ki darkhwast kar sakte hain. Mulaqatein darkhwastein hain — hospital in ki tasdeeq karta hai.",
        },
        "links": [L["doctors"], L["appointments"]],
    },
    {
        "id": "appointment",
        "keywords": {
            "en": ["appointment", "book an appointment", "see a doctor", "visit a doctor", "checkup appointment"],
            "ur": ["ملاقات", "اپائنٹمنٹ", "ڈاکٹر سے ملنا", "چیک اپ"],
            "ps": ["ملاقات", "اپائنټمنټ", "ډاکټر لیدل", "معاینه"],
            "roman": ["appointment", "mulaqat", "doctor se milna", "checkup"],
        },
        "answers": {
            "en": "Appointment requests are made from a doctor's page, and you can see their status under My Appointments. The hospital confirms or declines — no slot is guaranteed until then.",
            "ur": "ملاقات کی درخواست ڈاکٹر کے صفحے سے کی جاتی ہے، اور اس کی حالت آپ 'میری ملاقاتیں' میں دیکھ سکتے ہیں۔ ہسپتال تصدیق یا انکار کرتا ہے — اس سے پہلے کوئی وقت یقینی نہیں ہوتا۔",
            "ps": "د ملاقات غوښتنه د ډاکټر له پاڼې څخه کېږي، او حالت یې تاسو په 'زما ملاقاتونه' کې لیدلی شئ. روغتون تایید یا رد کوي — تر هغه پورې هېڅ وخت ډاډمن نه دی.",
            "roman": "Mulaqat ki darkhwast doctor ke page se ki jati hai, aur is ki halat aap 'Meri mulaqatein' mein dekh sakte hain. Hospital tasdeeq ya inkar karta hai — is se pehle koi waqt yaqeeni nahi hota.",
        },
        "links": [L["appointments"], L["doctors"]],
    },
    {
        "id": "hospital",
        "keywords": {
            "en": ["hospital", "clinic", "emergency ward", "icu", "dialysis", "maternity hospital", "which hospital"],
            "ur": ["ہسپتال", "کلینک", "ایمرجنسی وارڈ", "ڈائیلاسز", "زچگی"],
            "ps": ["روغتون", "کلینک", "بېړنۍ څانګه", "ډایلیسز", "زیږون"],
            "roman": ["hospital", "clinic", "emergency ward", "dialysis", "maternity"],
        },
        "answers": {
            "en": "The hospital finder lists hospitals with their departments, services and contact numbers. You can search by service — for example, which hospital provides dialysis or maternity care. We never claim live bed or ICU availability.",
            "ur": "ہسپتال تلاش کرنے والے صفحے پر ہسپتالوں کے شعبے، خدمات اور رابطہ نمبر درج ہیں۔ آپ خدمت کے حساب سے تلاش کر سکتے ہیں — مثلاً کون سا ہسپتال ڈائیلاسز یا زچگی کی سہولت دیتا ہے۔ ہم بستروں یا آئی سی یو کی دستیابی کا دعویٰ کبھی نہیں کرتے۔",
            "ps": "د روغتونونو په موندونکي کې روغتونونه د خپلو څانګو، خدمتونو او اړیکو شمیرو سره لیست شوي دي. تاسو د خدمت له مخې پلټلی شئ — د بېلګې په توګه کوم روغتون ډایلیسز یا د زیږون خدمت وړاندې کوي. موږ هېڅکله د بسترونو یا ICU د شتون ادعا نه کوو.",
            "roman": "Hospital finder par hospitalon ke shobay, khidmat aur rabta number darj hain. Aap khidmat ke hisab se talash kar sakte hain — masalan kaun sa hospital dialysis ya maternity ki sahulat deta hai. Hum bistaron ya ICU ki dastyabi ka dawa kabhi nahi karte.",
        },
        "links": [L["hospitals"]],
    },
    {
        "id": "blood_request",
        "keywords": {
            "en": ["blood request", "need blood", "blood needed", "require blood", "request blood", "blood bags", "blood units"],
            "ur": ["خون چاہیے", "خون کی ضرورت", "خون کی درخواست", "خون درکار"],
            "ps": ["وینې ته اړتیا", "وینه غواړم", "د وینې غوښتنه", "وینه پکار ده", "وینه غواړ"],
            "roman": ["khoon chahiye", "khoon ki zaroorat", "khoon darkar", "blood chahiye"],
        },
        "answers": {
            "en": "You can submit a blood request with the patient's blood group, units and hospital. Matching donors are then contacted through the app, and you can follow the request's status step by step.",
            "ur": "آپ مریض کا بلڈ گروپ، یونٹس اور ہسپتال لکھ کر خون کی درخواست دے سکتے ہیں۔ اس کے بعد مماثل عطیہ دہندگان سے ایپ کے ذریعے رابطہ کیا جاتا ہے، اور آپ درخواست کی حالت قدم بہ قدم دیکھ سکتے ہیں۔",
            "ps": "تاسو د ناروغ د وینې ګروپ، واحدونو او روغتون په لیکلو سره د وینې غوښتنه کولی شئ. وروسته ورته وینې ورکوونکو سره د اپ له لارې اړیکه نیول کېږي، او تاسو د غوښتنې حالت ګام په ګام لیدلی شئ.",
            "roman": "Aap mareez ka blood group, units aur hospital likh kar khoon ki darkhwast de sakte hain. Is ke baad matching donors se app ke zariye rabta kiya jata hai, aur aap darkhwast ki halat qadam ba qadam dekh sakte hain.",
        },
        "links": [L["blood_request"], L["find_donor"]],
    },
    {
        "id": "find_donor",
        "keywords": {
            "en": ["find donor", "blood donor", "donor near", "donor list", "who can donate", "o positive donor", "blood group donor"],
            "ur": ["عطیہ دہندہ", "خون دینے والا", "خون کا عطیہ", "ڈونر تلاش"],
            "ps": ["وینې ورکوونکی", "وینه ورکول", "ډونر"],
            "roman": ["donor", "khoon dene wala", "donor talash"],
        },
        "answers": {
            "en": "The donor search lists registered donors by blood group and city. Contact goes through the app — donor phone numbers are never shown publicly. Donors inside the 90-day waiting period after a donation are hidden.",
            "ur": "عطیہ دہندگان کی تلاش میں رجسٹرڈ عطیہ دہندگان بلڈ گروپ اور شہر کے حساب سے درج ہیں۔ رابطہ ایپ کے ذریعے ہوتا ہے — عطیہ دہندگان کے فون نمبر کبھی عوامی طور پر نہیں دکھائے جاتے۔ عطیہ کے بعد 90 دن کی مدت میں موجود عطیہ دہندگان چھپے رہتے ہیں۔",
            "ps": "د وینې ورکوونکو په پلټنه کې راجستر شوي ورکوونکي د وینې ګروپ او ښار له مخې لیست شوي دي. اړیکه د اپ له لارې کېږي — د ورکوونکو د تلیفون شمېرې هېڅکله په عام ډول نه ښودل کېږي. هغه ورکوونکي چې له وینې ورکولو وروسته د ۹۰ ورځو په موده کې وي، پټ وي.",
            "roman": "Donor search mein registered donor blood group aur sheher ke hisab se darj hain. Rabta app ke zariye hota hai — donor ke phone number kabhi public nahi dikhaye jate. Donation ke baad 90 din ki muddat mein maujood donor chhupay rehte hain.",
        },
        "links": [L["find_donor"], L["blood_request"]],
    },
    {
        "id": "donate_blood",
        "keywords": {
            "en": ["donate blood", "i want to donate", "become a donor", "give blood", "donate", "blood donation"],
            "ur": ["خون دینا", "خون عطیہ", "عطیہ دہندہ بننا", "خون دینا چاہتا"],
            "ps": ["وینه ورکول", "وینه ډالۍ کول", "ورکوونکی کېدل", "وینه ورک"],
            "roman": ["khoon dena", "khoon atiyah", "donor banna", "khoon dena chahta"],
        },
        "answers": {
            "en": "Thank you! You can register as a blood donor with your blood group and city. The page also shows the eligibility checklist — and please remember the 90-day safe gap between whole-blood donations.",
            "ur": "شکریہ! آپ اپنا بلڈ گروپ اور شہر لکھ کر خون کے عطیہ دہندہ کے طور پر رجسٹر کر سکتے ہیں۔ صفحے پر اہلیت کی فہرست بھی ہے — اور یاد رکھیں کہ خون کے عطیے کے درمیان 90 دن کا محفوظ وقفہ ضروری ہے۔",
            "ps": "مننه! تاسو خپل د وینې ګروپ او ښار په لیکلو سره د وینې ورکوونکي په توګه نوم لیکنه کولی شئ. په پاڼه کې د وړتیا لړلیک هم شته — او په یاد ولرئ چې د وینې ورکولو ترمنځ ۹۰ ورځې خوندي واټن اړین دی.",
            "roman": "Shukriya! Aap apna blood group aur sheher likh kar khoon ke donor ke tor par register kar sakte hain. Page par eligibility checklist bhi hai — aur yaad rakhein ke khoon ke atiye ke darmiyan 90 din ka mehfooz waqfa zaroori hai.",
        },
        "links": [L["donate"], L["find_donor"]],
    },
    {
        "id": "eligibility",
        "keywords": {
            "en": ["who can donate blood", "can i donate", "eligible to donate", "donation requirements", "donor eligibility", "am i eligible"],
            "ur": ["کون خون دے سکتا", "کیا میں خون دے سکتا", "اہلیت", "خون دینے کی شرائط"],
            "ps": ["څوک وینه ورکولی شي", "ایا زه وینه ورکولی شم", "وړتیا", "د وینې ورکولو شرطونه"],
            "roman": ["kaun khoon de sakta", "kya main khoon de sakta", "eligibility", "khoon dene ki shartein"],
        },
        "answers": {
            "en": "Only the eligibility checklist on the donor registration page decides this — it covers age, weight, health and the 90-day gap since your last donation. I cannot decide whether you personally can donate; a doctor or the blood bank does that.",
            "ur": "اس کا فیصلہ صرف عطیہ دہندہ رجسٹریشن والے صفحے کی اہلیت کی فہرست کرتی ہے — اس میں عمر، وزن، صحت اور پچھلے عطیے کے بعد 90 دن کا وقفہ شامل ہے۔ میں یہ فیصلہ نہیں کر سکتا کہ آپ ذاتی طور پر خون دے سکتے ہیں یا نہیں؛ یہ ڈاکٹر یا بلڈ بینک طے کرتا ہے۔",
            "ps": "دا پرېکړه یوازې د ورکوونکي نوم لیکنې پاڼې د وړتیا لړلیک کوي — پکې عمر، وزن، روغتیا او له وروستۍ وینې ورکولو وروسته ۹۰ ورځې واټن شامل دی. زه دا پرېکړه نه شم کولی چې تاسو په شخصي توګه وینه ورکولی شئ که نه؛ دا ډاکټر یا د وینې بانک ټاکي.",
            "roman": "Is ka faisla sirf donor registration wale page ki eligibility checklist karti hai — is mein umar, wazan, sehat aur pichle atiye ke baad 90 din ka waqfa shamil hai. Main ye faisla nahi kar sakta ke aap zaati tor par khoon de sakte hain ya nahi; ye doctor ya blood bank tay karta hai.",
        },
        "links": [L["donate"]],
    },
    {
        "id": "pharmacy",
        "keywords": {
            "en": ["pharmacy", "chemist", "drug store", "medicine shop", "where to buy medicine"],
            "ur": ["دواخانہ", "فارمیسی", "دوا کی دکان", "میڈیکل سٹور"],
            "ps": ["درملتون", "فارمسي", "د درملو پلورنځی"],
            "roman": ["dawakhana", "pharmacy", "medical store", "dawa ki dukan"],
        },
        "answers": {
            "en": "The pharmacy directory lists pharmacies with hours and contact numbers, plus general information about common medicines. No dosage is ever shown — doses are set by a doctor or pharmacist.",
            "ur": "دواخانوں کی ڈائرکٹری میں دواخانوں کے اوقات اور رابطہ نمبر درج ہیں، اور عام ادویات کے بارے میں عمومی معلومات بھی ہیں۔ خوراک کبھی نہیں دکھائی جاتی — خوراک ڈاکٹر یا فارماسسٹ طے کرتا ہے۔",
            "ps": "د درملتونونو لارښود کې درملتونونه د ساعتونو او اړیکو شمیرو سره لیست شوي دي، او د عامو درملو په اړه عمومي معلومات هم شته. خوراک هېڅکله نه ښودل کېږي — خوراک ډاکټر یا درمل جوړونکی ټاکي.",
            "roman": "Pharmacy directory mein dawakhano ke auqat aur rabta number darj hain, aur aam adviyat ke baare mein umomi maloomat bhi hain. Khurak kabhi nahi dikhayi jati — khurak doctor ya pharmacist tay karta hai.",
        },
        "links": [L["pharmacy"]],
    },
    {
        "id": "lab",
        "keywords": {
            "en": ["lab", "laboratory", "blood test", "test centre", "diagnostic", "lab test", "where to get tested"],
            "ur": ["لیبارٹری", "لیب", "ٹیسٹ", "خون کا ٹیسٹ"],
            "ps": ["لابراتوار", "لاب", "ټېسټ", "د وینې معاینه"],
            "roman": ["lab", "laboratory", "test", "khoon ka test"],
        },
        "answers": {
            "en": "The lab directory lists diagnostic labs, the tests they offer, and whether they do home sampling. The app never interprets lab reports — take your report to a doctor.",
            "ur": "لیبارٹریوں کی ڈائرکٹری میں تشخیصی لیبارٹریاں، ان کے ٹیسٹ اور یہ درج ہے کہ آیا وہ گھر سے نمونہ لیتی ہیں یا نہیں۔ ایپ لیب رپورٹ کی تشریح کبھی نہیں کرتی — اپنی رپورٹ ڈاکٹر کو دکھائیں۔",
            "ps": "د لابراتوارونو لارښود کې تشخیصي لابراتوارونه، د هغوی ټېسټونه او دا لیکل شوي چې ایا له کوره نمونه اخلي که نه. اپ هېڅکله د لابراتوار راپور تفسیر نه کوي — خپل راپور ډاکټر ته وښایئ.",
            "roman": "Lab directory mein diagnostic labs, un ke test aur ye darj hai ke aya wo ghar se namuna leti hain ya nahi. App lab report ki tashreeh kabhi nahi karti — apni report doctor ko dikhayein.",
        },
        "links": [L["labs"]],
    },
    {
        "id": "ambulance",
        "keywords": {
            "en": ["ambulance", "ambulance number", "transport patient", "patient transport", "wheelchair transport"],
            "ur": ["ایمبولینس", "ایمبولینس نمبر", "مریض کی منتقلی"],
            "ps": ["امبولانس", "د امبولانس شمېره", "د ناروغ لېږد"],
            "roman": ["ambulance", "ambulance number", "mareez ki muntaqili"],
        },
        "answers": {
            "en": "For an emergency, call Rescue 1122 or Edhi 115 right now. The ambulance page also lists patient-transport numbers by city. The app never dispatches an ambulance and never shows a vehicle as available.",
            "ur": "ایمرجنسی کے لیے ابھی ریسکیو 1122 یا ایدھی 115 پر کال کریں۔ ایمبولینس والے صفحے پر شہر کے حساب سے مریضوں کی منتقلی کے نمبر بھی ہیں۔ ایپ کبھی ایمبولینس نہیں بھیجتی اور نہ کسی گاڑی کی دستیابی دکھاتی ہے۔",
            "ps": "د بېړني حالت لپاره همدا اوس ریسکیو 1122 یا ایدهي 115 ته زنګ ووهئ. د امبولانس په پاڼه کې د ښار له مخې د ناروغانو د لېږد شمېرې هم شته. اپ هېڅکله امبولانس نه لېږي او نه کوم موټر د شتون په توګه ښیي.",
            "roman": "Emergency ke liye abhi Rescue 1122 ya Edhi 115 par call karein. Ambulance wale page par sheher ke hisab se mareezon ki muntaqili ke number bhi hain. App kabhi ambulance nahi bhejti aur na kisi gaari ki dastyabi dikhati hai.",
        },
        "links": [L["ambulance"], L["emergency"]],
    },
    {
        "id": "first_aid",
        "keywords": {
            "en": ["first aid", "cpr", "bleeding", "burn", "choking", "what to do in emergency", "first aid steps"],
            "ur": ["ابتدائی طبی امداد", "فرسٹ ایڈ", "سی پی آر", "خون بہنا", "جلنا", "گلا بند"],
            "ps": ["لومړنۍ مرسته", "سي پي ار", "وینه بهېدل", "سوځېدنه", "ستونی بندېدل"],
            "roman": ["first aid", "cpr", "khoon behna", "jalna", "gala band"],
        },
        "answers": {
            "en": "The first-aid guides cover CPR, bleeding, burns and choking in short steps — and every guide starts with the same rule: call Rescue 1122 first. They are general information, not a substitute for training or emergency care.",
            "ur": "ابتدائی طبی امداد کی رہنمائی میں سی پی آر، خون بہنا، جلنا اور گلا بند ہونا مختصر مراحل میں بتائے گئے ہیں — اور ہر رہنمائی اسی اصول سے شروع ہوتی ہے: پہلے ریسکیو 1122 پر کال کریں۔ یہ عمومی معلومات ہیں، تربیت یا ایمرجنسی علاج کا متبادل نہیں۔",
            "ps": "د لومړنۍ مرستې لارښوونې سي پي ار، وینه بهېدل، سوځېدنه او د ستوني بندېدل په لنډو ګامونو کې ښیي — او هره لارښوونه له همدې اصل څخه پیلېږي: لومړی ریسکیو 1122 ته زنګ ووهئ. دا عمومي معلومات دي، د روزنې یا بېړنۍ درملنې بدیل نه دي.",
            "roman": "First aid guides mein CPR, khoon behna, jalna aur gala band hona mukhtasar steps mein bataye gaye hain — aur har guide isi usool se shuru hoti hai: pehle Rescue 1122 par call karein. Ye umomi maloomat hain, training ya emergency ilaj ka mutabadil nahi.",
        },
        "links": [L["first_aid"], L["emergency"]],
    },
    {
        "id": "emergency_numbers",
        "keywords": {
            "en": ["emergency number", "rescue number", "1122", "115", "police number", "edhi number", "emergency contact number"],
            "ur": ["ایمرجنسی نمبر", "ریسکیو نمبر", "1122", "ایدھی نمبر", "پولیس نمبر"],
            "ps": ["بېړنی شمېره", "د ریسکیو شمېره", "1122", "د ایدهي شمېره", "د پولیسو شمېره"],
            "roman": ["emergency number", "rescue number", "1122", "115", "edhi number", "police number"],
        },
        "answers": {
            "en": "Emergency numbers in Pakistan: Rescue 1122 (ambulance and rescue), Edhi 115 (ambulance), Police 15. In a real emergency, call 1122 first — do not wait for an answer here.",
            "ur": "پاکستان میں ایمرجنسی نمبر: ریسکیو 1122 (ایمبولینس اور ریسکیو)، ایدھی 115 (ایمبولینس)، پولیس 15۔ حقیقی ایمرجنسی میں پہلے 1122 پر کال کریں — یہاں جواب کا انتظار نہ کریں۔",
            "ps": "په پاکستان کې بېړنۍ شمېرې: ریسکیو 1122 (امبولانس او ژغورنه)، ایدهي 115 (امبولانس)، پولیس 15. په رښتیني بېړني حالت کې لومړی 1122 ته زنګ ووهئ — دلته د ځواب انتظار مه کوئ.",
            "roman": "Pakistan mein emergency number: Rescue 1122 (ambulance aur rescue), Edhi 115 (ambulance), Police 15. Haqeeqi emergency mein pehle 1122 par call karein — yahan jawab ka intezar na karein.",
        },
        "links": [L["emergency"]],
    },
    {
        "id": "organ",
        "keywords": {
            "en": ["organ", "organ donation", "kidney donation", "transplant", "organ donor", "pledge organ"],
            "ur": ["عضو", "اعضاء کا عطیہ", "گردہ عطیہ", "ٹرانسپلانٹ", "عضو عطیہ"],
            "ps": ["غړی", "د غړو ډالۍ", "د پښتورګي ډالۍ", "ټرانسپلانټ"],
            "roman": ["organ", "organ donation", "gurda atiyah", "transplant"],
        },
        "answers": {
            "en": "Organ donation in Pakistan is governed by the Transplantation of Human Organs and Tissues Act, 2010: organs are never bought or sold, donation is free or as sadqa, and the family must agree. The organ page lists the legal transplant centres and the facts — including common myths.",
            "ur": "پاکستان میں اعضاء کا عطیہ انسانی اعضاء اور بافتوں کی پیوند کاری کا قانون 2010 کے تحت ہوتا ہے: اعضاء کبھی خریدے یا بیچے نہیں جاتے، عطیہ مفت یا صدقہ کے طور پر ہوتا ہے، اور خاندان کی رضامندی ضروری ہے۔ اعضاء والے صفحے پر قانونی ٹرانسپلانٹ مراکز اور حقائق درج ہیں — عام غلط فہمیوں سمیت۔",
            "ps": "په پاکستان کې د غړو ډالۍ د انسانانو د غړو او نسجونو د لېږد قانون ۲۰۱۰ له مخې کېږي: غړي هېڅکله نه اخیستل کېږي او نه پلورل کېږي، ډالۍ وړیا یا د صدقې په توګه وي، او د کورنۍ رضا اړینه ده. د غړو په پاڼه کې قانوني ټرانسپلانټ مرکزونه او حقیقتونه لیست شوي دي — د عامو ناسمو پوهېدو په ګډون.",
            "roman": "Pakistan mein organ donation Insani Aaza aur Tissues ki Transplantation Act 2010 ke tehat hota hai: aaza kabhi khareede ya beche nahi jate, atiyah muft ya sadqa ke tor par hota hai, aur khandan ki razamandi zaroori hai. Organ wale page par qanooni transplant centres aur haqaiq darj hain — aam ghalat fehmiyon sameit.",
        },
        "links": [L["organ"]],
    },
    {
        "id": "disease",
        "keywords": {
            "en": ["disease", "disease prediction", "diabetes", "heart disease", "symptom checker", "check my symptoms", "am i sick", "predict disease"],
            "ur": ["بیماری", "بیماری کی پیش گوئی", "ذیابیطس", "دل کی بیماری", "علامات"],
            "ps": ["ناروغي", "د ناروغۍ وړاندوینه", "شکر", "د زړه ناروغي", "نښې"],
            "roman": ["bimari", "bimari ki paishgoi", "diabetes", "dil ki bimari", "alamat"],
        },
        "answers": {
            "en": "The Disease page runs the app's trained screening models and the symptom checker. The results are model outputs, not a diagnosis — they only suggest whether seeing a doctor is worth it. Anything worrying should go to a doctor, not to this page.",
            "ur": "بیماری والے صفحے پر ایپ کے تربیت یافتہ اسکریننگ ماڈل اور علامات جانچنے والا آلہ کام کرتے ہیں۔ نتائج ماڈل کی پیداوار ہیں، تشخیص نہیں — وہ صرف یہ بتاتے ہیں کہ ڈاکٹر سے ملنا مناسب ہے یا نہیں۔ کوئی بھی تشویشناک بات ڈاکٹر کو دکھائیں، اس صفحے کو نہیں۔",
            "ps": "د ناروغۍ په پاڼه کې د اپ روزل شوي سکرینینګ ماډلونه او د نښو کتونکی کار کوي. پایلې د ماډل محصول دي، تشخیص نه دی — هغوی یوازې دا ښیي چې ډاکټر لیدل ګټور دي که نه. هره اندېښمنونکې خبره ډاکټر ته وښایئ، دې پاڼې ته نه.",
            "roman": "Bimari wale page par app ke trained screening models aur symptoms checker kaam karte hain. Natijay model ki paidawar hain, tashkhees nahi — wo sirf ye batate hain ke doctor se milna munasib hai ya nahi. Koi bhi tashweesh wali baat doctor ko dikhayein, is page ko nahi.",
        },
        "links": [L["disease"], L["health_lab"]],
    },
    {
        "id": "health_lab",
        "keywords": {
            "en": ["health lab", "screener", "screening", "health check", "screening test", "mental health screening"],
            "ur": ["ہیلتھ لیب", "اسکرینر", "اسکریننگ", "صحت کی جانچ"],
            "ps": ["روغتیا لابراتوار", "سکرینر", "سکرینینګ", "روغتیا کتنه"],
            "roman": ["health lab", "screener", "screening", "sehat ki janch"],
        },
        "answers": {
            "en": "The AI Health Lab has short screening questionnaires — 25 of them — with a result band and recommendations. They are questionnaires, not diagnoses, and your history is saved under My Health.",
            "ur": "اے آئی ہیلتھ لیب میں مختصر اسکریننگ سوالنامے ہیں — 25 — جن میں نتیجہ اور سفارشات ہوتی ہیں۔ یہ سوالنامے ہیں، تشخیص نہیں، اور آپ کی تاریخ 'میری صحت' میں محفوظ ہوتی ہے۔",
            "ps": "اے ای روغتیا لابراتوار کې لنډ سکرینینګ پوښتنلیکونه شته — ۲۵ — چې پایله او وړاندیزونه لري. دا پوښتنلیکونه دي، تشخیص نه دی، او ستاسو تاریخ په 'زما روغتیا' کې خوندي کېږي.",
            "roman": "AI Health Lab mein mukhtasar screening questionnaires hain — 25 — jin mein natija aur sifarishat hoti hain. Ye questionnaires hain, tashkhees nahi, aur aap ki tareekh 'Meri sehat' mein mehfooz hoti hai.",
        },
        "links": [L["health_lab"], L["my_health"]],
    },
    {
        "id": "my_health",
        "keywords": {
            "en": ["my health", "my record", "my screenings", "vitals", "blood pressure", "my readings", "health record", "my reminders"],
            "ur": ["میری صحت", "میرا ریکارڈ", "میری اسکریننگ", "بلڈ پریشر", "میری یاد دہانی"],
            "ps": ["زما روغتیا", "زما ریکارډ", "زما سکرینینګ", "د وینې فشار", "زما یادونې"],
            "roman": ["meri sehat", "mera record", "meri screening", "blood pressure", "meri yaad dehani"],
        },
        "answers": {
            "en": "My Health holds your screening history, your own vital readings (blood pressure, sugar, weight) with a trend chart, and your reminders. Readings are stored, never interpreted — the app never turns a number into a diagnosis.",
            "ur": "میری صحت میں آپ کی اسکریننگ کی تاریخ، آپ کی اپنی اہم علامات (بلڈ پریشر، شوگر، وزن) مع رجحان چارٹ، اور آپ کی یاد دہانیاں ہیں۔ ریڈنگ محفوظ کی جاتی ہیں، ان کی تشریح کبھی نہیں کی جاتی — ایپ کسی نمبر کو تشخیص میں نہیں بدلتی۔",
            "ps": "زما روغتیا کې ستاسو د سکرینینګ تاریخ، ستاسو خپل حیاتي لوستنې (د وینې فشار، شکر، وزن) د رجحان چارټ سره، او ستاسو یادونې دي. لوستنې خوندي کېږي، هېڅکله تفسیر نه کېږي — اپ هېڅ شمېره په تشخیص نه اړوي.",
            "roman": "Meri sehat mein aap ki screening ki tareekh, aap ki apni vital readings (blood pressure, sugar, wazan) trend chart ke saath, aur aap ki yaad dehaniyan hain. Readings mehfooz ki jati hain, in ki tashreeh kabhi nahi ki jati — app kisi number ko tashkhees mein nahi badalti.",
        },
        "links": [L["my_health"], L["timeline"]],
    },
    {
        "id": "timeline",
        "keywords": {
            "en": ["timeline", "my history", "health timeline", "all my records", "my activity"],
            "ur": ["ٹائم لائن", "میری تاریخ", "صحت کی ٹائم لائن", "میرا ریکارڈ"],
            "ps": ["مهال وېش", "زما تاریخ", "د روغتیا مهال وېش"],
            "roman": ["timeline", "meri tareekh", "health timeline", "mera record"],
        },
        "answers": {
            "en": "Your health timeline puts everything in one chronological list — screenings, vital readings, blood requests and donations, appointments and reminders — so you can show a doctor the full picture.",
            "ur": "آپ کی صحت کی ٹائم لائن سب کچھ ایک تاریخی فہرست میں رکھتی ہے — اسکریننگ، اہم علامات، خون کی درخواستیں اور عطیات، ملاقاتیں اور یاد دہانیاں — تاکہ آپ ڈاکٹر کو مکمل تصویر دکھا سکیں۔",
            "ps": "ستاسو د روغتیا مهال وېش هر څه په یو تاریخي لړلیک کې ږدي — سکرینینګ، حیاتي لوستنې، د وینې غوښتنې او ډالۍ، ملاقاتونه او یادونې — تر څو تاسو ډاکټر ته بشپړ انځور وښایئ.",
            "roman": "Aap ki sehat ki timeline sab kuch aik tareekhi fehrist mein rakhti hai — screening, vital readings, khoon ki darkhwastein aur atiyat, mulaqatein aur yaad dehaniyan — taake aap doctor ko mukammal tasveer dikha sakein.",
        },
        "links": [L["timeline"], L["my_health"]],
    },
    {
        "id": "family",
        "keywords": {
            "en": ["family", "family health", "my family", "family member", "children health", "parents health"],
            "ur": ["خاندان", "خاندان کی صحت", "میرا خاندان", "بچوں کی صحت"],
            "ps": ["کورنۍ", "د کورنۍ روغتیا", "زما کورنۍ", "د ماشومانو روغتیا"],
            "roman": ["family", "khandan", "khandan ki sehat", "mera khandan"],
        },
        "answers": {
            "en": "Family Health lets you keep profiles for family members — with their consent — and log vitals and reminders for each of them separately.",
            "ur": "خاندان کی صحت میں آپ خاندان کے افراد کے پروفائل رکھ سکتے ہیں — ان کی رضامندی سے — اور ہر ایک کی اہم علامات اور یاد دہانیاں الگ الگ درج کر سکتے ہیں۔",
            "ps": "د کورنۍ روغتیا کې تاسو د کورنۍ غړو پروفایلونه ساتلی شئ — د هغوی په رضا سره — او د هر یوه حیاتي لوستنې او یادونې جلا جلا ثبتولی شئ.",
            "roman": "Khandan ki sehat mein aap khandan ke afrad ke profile rakh sakte hain — in ki razamandi se — aur har aik ki vital readings aur yaad dehaniyan alag alag darj kar sakte hain.",
        },
        "links": [L["family"]],
    },
    {
        "id": "learn",
        "keywords": {
            "en": ["learn", "education", "health education", "health articles", "learn about health", "health information"],
            "ur": ["سیکھیں", "تعلیم", "صحت کی تعلیم", "صحت کی معلومات", "مضامین"],
            "ps": ["زده کړه", "ښوونه", "روغتیا زده کړه", "روغتیا معلومات", "مقالې"],
            "roman": ["seekhein", "taleem", "sehat ki taleem", "sehat ki maloomat"],
        },
        "answers": {
            "en": "The Health Education library has short Urdu articles on prevention, first aid and donor myths. They are general information, written for everyone — not medical advice for one person.",
            "ur": "صحت کی تعلیم کی لائبریری میں بچاؤ، ابتدائی طبی امداد اور عطیہ دہندگان سے متعلق غلط فہمیوں پر مختصر اردو مضامین ہیں۔ یہ عمومی معلومات ہیں، سب کے لیے لکھی گئی ہیں — کسی ایک شخص کے لیے طبی مشورہ نہیں۔",
            "ps": "د روغتیا زده کړې کتابتون کې د مخنیوي، لومړنۍ مرستې او ورکوونکو په اړه د ناسمو پوهېدو په اړه لنډ اردو مقالې دي. دا عمومي معلومات دي، د ټولو لپاره لیکل شوي — د یو کس لپاره طبي مشوره نه ده.",
            "roman": "Sehat ki taleem ki library mein bachao, first aid aur donors se mutaliq ghalat fehmiyon par mukhtasar Urdu mazameen hain. Ye umomi maloomat hain, sab ke liye likhi gayi hain — kisi aik shakhs ke liye tibbi mashwara nahi.",
        },
        "links": [L["learn"]],
    },
    {
        "id": "help",
        "keywords": {
            "en": ["help request", "need help", "community help", "wheelchair help", "help reaching hospital", "volunteer help"],
            "ur": ["مدد کی درخواست", "مدد چاہیے", "کمیونٹی مدد", "وہیل چیئر مدد"],
            "ps": ["د مرستې غوښتنه", "مرستې ته اړتیا", "د ټولنې مرسته", "د څرخې مرسته"],
            "roman": ["madad ki darkhwast", "madad chahiye", "community madad"],
        },
        "answers": {
            "en": "Community Help is for practical requests — a wheelchair for a while, help reaching a hospital, a volunteer to accompany an elderly patient. Requests are moderated, and private details are never shown publicly.",
            "ur": "کمیونٹی مدد عملی درخواستوں کے لیے ہے — کچھ وقت کے لیے وہیل چیئر، ہسپتال پہنچنے میں مدد، بزرگ مریض کے ساتھ جانے کے لیے رضاکار۔ درخواستیں جانچی جاتی ہیں، اور نجی تفصیلات کبھی عوامی طور پر نہیں دکھائی جاتیں۔",
            "ps": "د ټولنې مرسته د عملي غوښتنو لپاره ده — د یوې مودې لپاره څرخې، روغتون ته په رسېدو کې مرسته، د زاړه ناروغ سره د تګ لپاره رضاکار. غوښتنې کتل کېږي، او شخصي جزییات هېڅکله په عام ډول نه ښودل کېږي.",
            "roman": "Community madad amli darkhwaston ke liye hai — kuch waqt ke liye wheelchair, hospital pahunchne mein madad, buzurg mareez ke saath jane ke liye volunteer. Darkhwastein janchi jati hain, aur niji tafseelat kabhi public nahi dikhayi jatin.",
        },
        "links": [L["help"]],
    },
    {
        "id": "drives",
        "keywords": {
            "en": ["blood drive", "donation camp", "blood camp", "drive calendar"],
            "ur": ["بلڈ ڈرائیو", "خون کا کیمپ", "عطیہ کیمپ"],
            "ps": ["د وینې کمپاین", "د وینې کمپ", "د ډالۍ کمپ"],
            "roman": ["blood drive", "khoon ka camp", "donation camp"],
        },
        "answers": {
            "en": "Blood drives are listed on the drives page — you can see upcoming drives, register for one, and organisers can manage registrations there.",
            "ur": "بلڈ ڈرائیوز ڈرائیوز والے صفحے پر درج ہیں — آپ آنے والی ڈرائیوز دیکھ سکتے ہیں، کسی ایک کے لیے رجسٹر کر سکتے ہیں، اور منتظمین وہاں رجسٹریشن سنبھال سکتے ہیں۔",
            "ps": "د وینې کمپاینونه د کمپاینونو په پاڼه کې لیست شوي دي — تاسو راتلونکي کمپاینونه لیدلی شئ، د یوه لپاره نوم لیکنه کولی شئ، او تنظیموونکي کولی شي هلته نوم لیکنې سمبال کړي.",
            "roman": "Blood drives drives wale page par darj hain — aap aane wali drives dekh sakte hain, kisi aik ke liye register kar sakte hain, aur organizers wahan registration sambhal sakte hain.",
        },
        "links": [L["drives"]],
    },
    {
        "id": "maternal",
        "keywords": {
            "en": ["pregnancy", "pregnant", "vaccination", "vaccine", "child health", "baby", "maternity", "mother and child", "immunization"],
            "ur": ["حمل", "حاملہ", "ویکسین", "ٹیکہ", "بچے کی صحت", "زچگی", "ماں اور بچہ"],
            "ps": ["امیندواري", "حامله", "واکسین", "پیچکاري", "د ماشوم روغتیا", "زیږون", "مور او ماشوم"],
            "roman": ["pregnancy", "hamila", "vaccine", "teeka", "bache ki sehat", "maternity", "maa aur bacha"],
        },
        "answers": {
            "en": "Mother & Child Health has Pakistan's EPI vaccination schedule (birth to 15 months), paediatrician and maternity-facility links, and a reminder shortcut. It is reference information, not medical advice for a pregnancy.",
            "ur": "ماں اور بچے کی صحت میں پاکستان کا ای پی آئی ویکسینیشن شیڈول (پیدائش سے 15 ماہ تک)، بچوں کے ڈاکٹر اور زچگی کی سہولتوں کے روابط، اور یاد دہانی کا شارٹ کٹ ہے۔ یہ حوالہ جاتی معلومات ہیں، حمل کے لیے طبی مشورہ نہیں۔",
            "ps": "د مور او ماشوم روغتیا کې د پاکستان د EPI واکسین مهال وېش (له زیږېدو تر ۱۵ میاشتو)، د ماشومانو ډاکټرانو او د زیږون اسانتیاوو اړیکې، او د یادونې لنډلار شته. دا مرجع معلومات دي، د امیندوارۍ لپاره طبي مشوره نه ده.",
            "roman": "Maa aur bache ki sehat mein Pakistan ka EPI vaccination schedule (paidaish se 15 mah tak), bachon ke doctor aur maternity facilities ke links, aur yaad dehani ka shortcut hai. Ye reference maloomat hain, pregnancy ke liye tibbi mashwara nahi.",
        },
        "links": [L["maternal"]],
    },
    {
        "id": "elderly",
        "keywords": {
            "en": ["elderly", "old age", "senior", "caregiver", "wheelchair", "disability", "old people"],
            "ur": ["بزرگ", "بوڑھے", "دیکھ بھال", "وہیل چیئر", "معذوری"],
            "ps": ["زاړه", "بوډا", "پالنه", "څرخې", "معلولیت"],
            "roman": ["buzurg", "boorhay", "dekh bhal", "wheelchair", "mazoor"],
        },
        "answers": {
            "en": "Elderly & Disability Help lists step-free hospitals, caregivers, and a shortcut to community help requests for transport or accompaniment.",
            "ur": "بزرگوں اور معذوروں کی مدد میں سیڑھیوں سے پاک ہسپتال، دیکھ بھال کرنے والے، اور نقل و حمل یا ساتھ جانے کے لیے کمیونٹی مدد کی درخواستوں کا شارٹ کٹ درج ہے۔",
            "ps": "د زړو او معلولینو په مرسته کې بې زینو روغتونونه، پالونکي، او د ترانسپورټ یا ملتیا لپاره د ټولنې مرستې غوښتنو ته لنډلار لیست شوي دي.",
            "roman": "Buzurgon aur mazooron ki madad mein seedhiyon se paak hospital, dekh bhal karne wale, aur transport ya saath jane ke liye community madad ki darkhwaston ka shortcut darj hai.",
        },
        "links": [L["elderly"], L["help"]],
    },
    {
        "id": "community",
        "keywords": {
            "en": ["community", "support group", "forum", "discussion", "community post"],
            "ur": ["کمیونٹی", "سپورٹ گروپ", "فورم", "بحث"],
            "ps": ["ټولنه", "ملاتړ ډله", "فورم"],
            "roman": ["community", "support group", "forum"],
        },
        "answers": {
            "en": "The Community has separate blood-donation and organ-donation feeds, plus city communities. Posts are moderated, and verified volunteers carry an admin-checked badge.",
            "ur": "کمیونٹی میں خون کے عطیے اور اعضاء کے عطیے کے الگ الگ فیڈ ہیں، اور شہروں کی کمیونٹیاں بھی ہیں۔ پوسٹس جانچی جاتی ہیں، اور تصدیق شدہ رضاکاروں کے پاس منتظم کی جانچ کا بیج ہوتا ہے۔",
            "ps": "ټولنه کې د وینې ډالۍ او د غړو ډالۍ جلا جلا فیډونه دي، او د ښارونو ټولنې هم شته. پوسټونه کتل کېږي، او تایید شوي رضاکاران د مدیر د کتنې نښه لري.",
            "roman": "Community mein khoon ke atiye aur organ ke atiye ke alag alag feeds hain, aur shehron ki communities bhi hain. Posts janchi jati hain, aur verified volunteers ke paas admin ki janch ka badge hota hai.",
        },
        "links": [L["community"]],
    },
    {
        "id": "marketplace",
        "keywords": {
            "en": ["marketplace", "equipment", "wheelchair buy", "medical equipment", "donate equipment", "oxygen"],
            "ur": ["بازار", "سامان", "طبی سامان", "وہیل چیئر", "آکسیجن"],
            "ps": ["بازار", "سامان", "طبي سامان", "څرخې", "اکسیجن"],
            "roman": ["marketplace", "bazaar", "saman", "tibbi saman", "wheelchair", "oxygen"],
        },
        "answers": {
            "en": "The Marketplace is for free or donation-based medical equipment — wheelchairs, walkers and similar items. Medicines are never listed, listings expire after 30 days, and everything is free: no selling, no prices.",
            "ur": "بازار مفت یا عطیہ پر مبنی طبی سامان کے لیے ہے — وہیل چیئر، واکر اور اس جیسی چیزیں۔ ادویات کبھی درج نہیں کی جاتیں، فہرستیں 30 دن بعد ختم ہو جاتی ہیں، اور سب کچھ مفت ہے: نہ بیچنا، نہ قیمتیں۔",
            "ps": "بازار د وړیا یا ډالۍ پر بنسټ طبي سامان لپاره دی — څرخې، واکر او ورته توکي. درمل هېڅکله نه لیست کېږي، لیستونه له ۳۰ ورځو وروسته پای ته رسېږي، او هر څه وړیا دي: نه پلورل، نه بیې.",
            "roman": "Marketplace muft ya atiyah par mabni tibbi saman ke liye hai — wheelchair, walker aur is jaisi cheezein. Adviyat kabhi darj nahi ki jatin, fehristein 30 din baad khatam ho jati hain, aur sab kuch muft hai: na bechna, na qeematein.",
        },
        "links": [L["marketplace"]],
    },
    {
        "id": "campaigns",
        "keywords": {
            "en": ["campaign", "volunteer", "volunteering", "join campaign", "events"],
            "ur": ["مہم", "رضاکار", "رضاکاری", "مہم میں شامل"],
            "ps": ["کمپاین", "رضاکار", "رضاکاري"],
            "roman": ["campaign", "muheem", "volunteer", "razakar"],
        },
        "answers": {
            "en": "Campaigns are volunteer drives and community events — including blood drives. You can join one, and organisers manage registrations from the campaign page.",
            "ur": "مہمات رضاکارانہ مہمات اور کمیونٹی تقریبات ہیں — جن میں بلڈ ڈرائیوز بھی شامل ہیں۔ آپ کسی ایک میں شامل ہو سکتے ہیں، اور منتظمین مہم کے صفحے سے رجسٹریشن سنبھالتے ہیں۔",
            "ps": "کمپاینونه رضاکارانه کمپاینونه او د ټولنې پېښې دي — چې پکې د وینې کمپاینونه هم شامل دي. تاسو په یوه کې ګډون کولی شئ، او تنظیموونکي د کمپاین له پاڼې څخه نوم لیکنې سمبالوي.",
            "roman": "Campaigns razakarana muheemaat aur community events hain — jin mein blood drives bhi shamil hain. Aap kisi aik mein shamil ho sakte hain, aur organizers campaign ke page se registration sambhalte hain.",
        },
        "links": [L["campaigns"], L["drives"]],
    },
    {
        "id": "mental_health",
        "keywords": {
            "en": ["mental health", "depression", "anxiety", "stress", "sad", "feeling low", "counselling", "counseling", "therapist", "worried", "umang", "rozan", "taskeen", "helpline"],
            "ur": ["ذہنی صحت", "ڈپریشن", "اضطراب", "پریشانی", "اداسی", "غم", "مشاورت", "امنگ", "روزن", "تسکین", "ہیلپ لائن"],
            "ps": ["رواني روغتیا", "خپګان", "اندېښنه", "فشار", "خفه", "غم", "مشوره", "امانګ", "روزن", "تسکین", "مرستې شمېره"],
            "roman": ["zehni sehat", "depression", "anxiety", "pareshani", "udaasi", "gham", "stress", "tension", "umang", "rozan", "taskeen", "helpline"],
        },
        "answers": {
            "en": "If you are struggling, you do not have to face it alone. Free, confidential helplines in Pakistan: Umang 0311-7786264 (24/7), Rozan 0304-111-1741 (Mon–Fri), Taskeen 0316-8275336. In an emergency call 1122 or 15. This app does not offer counselling — these helplines do.",
            "ur": "اگر آپ مشکل میں ہیں تو آپ کو اکیلے اس کا سامنا نہیں کرنا۔ پاکستان میں مفت، خفیہ ہیلپ لائنز: امنگ 0311-7786264 (24/7)، روزن 0304-111-1741 (پیر–جمعہ)، تسکین 0316-8275336۔ ایمرجنسی میں 1122 یا 15 پر کال کریں۔ یہ ایپ مشاورت نہیں دیتی — یہ ہیلپ لائنز دیتی ہیں۔",
            "ps": "که تاسو له ستونزې سره مخ یاست، نو اړتیا نشته چې یوازې ورسره مخ شئ. په پاکستان کې وړیا، محرم مرستې شمېرې: امانګ 0311-7786264 (۲۴/۷)، روزن 0304-111-1741 (دوشنبه–جمعه)، تسکین 0316-8275336. په بېړني حالت کې 1122 یا 15 ته زنګ ووهئ. دا اپ مشوره نه ورکوي — دا مرستې شمېرې یې ورکوي.",
            "roman": "Agar aap mushkil mein hain to aap ko akele is ka samna nahi karna. Pakistan mein muft, khufiya helplines: Umang 0311-7786264 (24/7), Rozan 0304-111-1741 (Peer–Juma), Taskeen 0316-8275336. Emergency mein 1122 ya 15 par call karein. Ye app counselling nahi deti — ye helplines deti hain.",
        },
        "links": [L["mental_health"], L["emergency"]],
    },
    {
        "id": "notifications",
        "keywords": {
            "en": ["notification", "notifications", "alerts", "notify me", "remind me"],
            "ur": ["اطلاع", "اطلاعات", "نوٹیفکیشن", "یاد دہانی"],
            "ps": ["خبرتیا", "خبرتیاوې", "یادونه"],
            "roman": ["notification", "notifications", "alert", "yaad dehani"],
        },
        "answers": {
            "en": "Your notifications and their preferences live on the Notifications page — including reminder alerts and, if the server supports it, browser (web push) notifications.",
            "ur": "آپ کی اطلاعات اور ان کی ترجیحات اطلاعات والے صفحے پر ہیں — جن میں یاد دہانی کی اطلاع اور، اگر سرور اس کی حمایت کرتا ہے، براؤزر (ویب پش) اطلاعات بھی شامل ہیں۔",
            "ps": "ستاسو خبرتیاوې او د هغوی غوره توبونه د خبرتیاوو په پاڼه کې دي — چې پکې د یادونو خبرتیاوې او، که سرور یې ملاتړ کوي، د براوزر (وېب پش) خبرتیاوې هم شاملې دي.",
            "roman": "Aap ki ittila'at aur in ki tarjeehat Notifications wale page par hain — jin mein yaad dehani ki ittila aur, agar server is ki himayat karta hai, browser (web push) notifications bhi shamil hain.",
        },
        "links": [L["notifications"], L["my_health"]],
    },
    {
        "id": "privacy",
        "keywords": {
            "en": ["privacy", "my data", "delete my account", "download my data", "data privacy", "consent"],
            "ur": ["پرائیویسی", "میرا ڈیٹا", "اکاؤنٹ حذف", "ڈیٹا ڈاؤن لوڈ", "رضامندی"],
            "ps": ["محرمیت", "زما معلومات", "اکاونټ ړنګول", "معلومات ښکته کول", "رضا"],
            "roman": ["privacy", "mera data", "account delete", "data download", "razamandi"],
        },
        "answers": {
            "en": "The Privacy Centre lets you download your own data, see your consent history, and request account deletion. Your health data is yours — the app never shares it with anyone.",
            "ur": "پرائیویسی سینٹر میں آپ اپنا ڈیٹا ڈاؤن لوڈ کر سکتے ہیں، اپنی رضامندی کی تاریخ دیکھ سکتے ہیں، اور اکاؤنٹ حذف کرنے کی درخواست کر سکتے ہیں۔ آپ کا صحت کا ڈیٹا آپ کا ہے — ایپ اسے کبھی کسی کے ساتھ شیئر نہیں کرتی۔",
            "ps": "د محرمیت مرکز کې تاسو خپل معلومات ښکته کولی شئ، د خپلې رضا تاریخ لیدلی شئ، او د اکاونټ ړنګولو غوښتنه کولی شئ. ستاسو د روغتیا معلومات ستاسو دي — اپ یې هېڅکله له چا سره نه شریکوي.",
            "roman": "Privacy Centre mein aap apna data download kar sakte hain, apni razamandi ki tareekh dekh sakte hain, aur account delete karne ki darkhwast kar sakte hain. Aap ka sehat ka data aap ka hai — app isay kabhi kisi ke saath share nahi karti.",
        },
        "links": [L["privacy"]],
    },
    {
        "id": "how_to_use",
        "keywords": {
            "en": ["how to use", "how does this work", "how do i", "getting started", "guide", "tutorial"],
            "ur": ["کیسے استعمال", "یہ کیسے کام", "شروع کیسے", "رہنمائی"],
            "ps": ["څنګه کارول", "دا څنګه کار کوي", "پیل څنګه", "لارښود"],
            "roman": ["kaise use karein", "ye kaise kaam", "shuru kaise", "guide"],
        },
        "answers": {
            "en": "Start from the home page: request or find blood, find a hospital or doctor, or open Health Services for everything else — pharmacy, labs, first aid, your health record and more. Everything is in Urdu first; switch language from the top bar.",
            "ur": "ہوم پیج سے شروع کریں: خون کی درخواست دیں یا تلاش کریں، ہسپتال یا ڈاکٹر تلاش کریں، یا باقی سب کچھ کے لیے 'صحت کی خدمات' کھولیں — دواخانہ، لیبارٹریاں، ابتدائی طبی امداد، آپ کا صحت کا ریکارڈ اور بہت کچھ۔ سب کچھ پہلے اردو میں ہے؛ زبان اوپر والے بار سے بدلیں۔",
            "ps": "له کور پاڼې څخه پیل وکړئ: وینه وغواړئ یا ومومئ، روغتون یا ډاکټر ومومئ، یا د نورو ټولو لپاره 'روغتیا خدمتونه' پرانیستئ — درملتون، لابراتوارونه، لومړنۍ مرسته، ستاسو روغتیا ریکارډ او نور. هر څه لومړی په اردو کې دي؛ ژبه له پورتنۍ پټۍ څخه بدل کړئ.",
            "roman": "Home page se shuru karein: khoon ki darkhwast dein ya talash karein, hospital ya doctor talash karein, ya baqi sab kuch ke liye 'Sehat ki khidmat' kholein — dawakhana, labs, first aid, aap ka sehat ka record aur bohat kuch. Sab kuch pehle Urdu mein hai; zaban upar wale bar se badlein.",
        },
        "links": [L["services"], L["blood_request"], L["hospitals"]],
    },
    {
        "id": "thanks",
        "keywords": {
            "en": ["thank", "thanks", "shukran", "great", "good job"],
            "ur": ["شکریہ", "بہت شکریہ", "مہربانی"],
            "ps": ["مننه", "ډېره مننه"],
            "roman": ["shukriya", "bohat shukriya", "meharbani"],
        },
        "answers": {
            "en": "You're welcome! If you need anything else — a doctor, a hospital, blood, or first-aid information — just ask.",
            "ur": "خوش آمدید! اگر آپ کو کسی اور چیز کی ضرورت ہو — ڈاکٹر، ہسپتال، خون، یا ابتدائی طبی امداد کی معلومات — تو بس پوچھیں۔",
            "ps": "ښه راغلاست! که تاسو بل څه ته اړتیا لرئ — ډاکټر، روغتون، وینه، یا د لومړنۍ مرستې معلومات — نو یوازې وپوښتئ.",
            "roman": "Khush amdeed! Agar aap ko kisi aur cheez ki zaroorat ho — doctor, hospital, khoon, ya first aid ki maloomat — to bas poochein.",
        },
        "links": [L["services"]],
    },
]

FALLBACK_ANSWERS: dict[str, str] = {
    "en": (
        "I didn't understand that — I can only help you find things in LifeLink AI, "
        "like a doctor, a hospital, a blood donor, a pharmacy, or first-aid guides. "
        "Try asking about one of those, or pick a page below. If this is urgent, "
        "call Rescue 1122."
    ),
    "ur": (
        "میں یہ نہیں سمجھا — میں صرف LifeLink AI میں چیزیں تلاش کرنے میں مدد کر سکتا ہوں، "
        "جیسے ڈاکٹر، ہسپتال، خون کا عطیہ دہندہ، دواخانہ، یا ابتدائی طبی امداد کی رہنمائی۔ "
        "ان میں سے کسی ایک کے بارے میں پوچھیں، یا نیچے سے کوئی صفحہ منتخب کریں۔ اگر ایمرجنسی "
        "ہے تو ریسکیو 1122 پر کال کریں۔"
    ),
    "ps": (
        "زه دا ونه پوهېدم — زه یوازې په LifeLink AI کې د شیانو په موندلو کې مرسته کولی شم، "
        "لکه ډاکټر، روغتون، د وینې ورکوونکی، درملتون، یا د لومړنۍ مرستې لارښوونې. "
        "د دغو څخه د یوه په اړه وپوښتئ، یا لاندې له پاڼو څخه یو غوره کړئ. که بېړنی حالت وي، "
        "نو ریسکیو 1122 ته زنګ ووهئ."
    ),
    "roman": (
        "Main ye nahi samjha — main sirf LifeLink AI mein cheezein talash karne mein madad kar "
        "sakta hoon, jaise doctor, hospital, khoon ka donor, dawakhana, ya first aid guides. "
        "In mein se kisi aik ke baare mein poochein, ya neeche se koi page muntakhib karein. "
        "Agar emergency hai to Rescue 1122 par call karein."
    ),
}

FALLBACK_LINKS = [L["services"], L["doctors"], L["blood_request"], L["emergency"]]

# Pashto-specific letters — only letters Urdu does NOT use. (چ and ړ look
# distinctive but appear in everyday Urdu too — "چاہیے", "لڑکا" — so they
# must NOT be here, or Urdu messages would be misdetected as Pashto.)
PASHTO_LETTERS = set("ګځڅڼېۍښږټډ")

# Pashto whole-word markers — common Pashto words that do not occur in
# Urdu as standalone words (e.g. زه "I", تاسو "you", څه "what"). Checked
# as whole words, so they never fire inside another word. These catch
# Pashto messages whose only distinctive letters would otherwise be the
# ambiguous ړ (as in زړه "heart") or چ (as in چېرته "where").
PASHTO_WORDS = {
    "زه", "تاسو", "دی", "ده", "څه", "چېرته", "غواړم", "غواړئ", "کوم",
    "دا", "هغه", "نه", "لپاره", "څخه", "سره", "کې", "ته", "به", "دي",
    "وو", "شته", "پکار", "اړتیا", "ورکړم", "ورکوم", "لرم", "لري", "لرو",
    "یم", "مو", "یاست", "یې", "دې", "نو", "بیا", "اوس", "دلته", "هلته",
}

# Roman-Urdu marker words (Latin script) — used to tell Roman Urdu apart
# from English when the message is in Latin script. NOTE: "doctor" and
# "hospital" are NOT here — they are English words too, and an English
# message asking about a doctor must not be misdetected as Roman Urdu.
ROMAN_MARKERS = [
    "khoon", "dawa", "dawai", "sehat", "madad", "bata", "batao", "chahiye",
    "kya", "kaise", "kahan", "mujhe", "mera", "meri", "aap", "tum", "hai",
    "nahi", "karein", "dein", "talash", "dard",
    "bukhar", "khansi", "saans", "pait", "sar", "bache", "maa", "buzurg",
]
