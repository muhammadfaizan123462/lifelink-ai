"""The 25 Health Lab screeners — questionnaire / rule-based ONLY.

These are NOT machine-learning models and make NO accuracy claims. Every
result is a preliminary, questionnaire-based indication and carries the
disclaimer: "Preliminary result only — not a diagnosis".

Screeners: Diabetes, High Blood Pressure, Heart Disease, Anemia,
Asthma/COPD, Kidney, Liver, Thyroid, Depression (PHQ-2), Anxiety (GAD-2),
TB, Hepatitis, Dengue, Malaria, Vitamin D, Diabetic Retinopathy,
Lung Cancer, Parkinson's, Alzheimer's / Memory, Breast Cancer,
Blood Cancer, Oral Cancer, Brain Tumour, COVID Severity,
Pregnancy Complications.

Data format per screener:
  id, name, description, questions, bands, recommendations
Each question: {id, text, type: yes_no | scale | choice, options?, weight}
  - yes_no: answer "yes"/"no" (or True/False); "yes" scores `weight` points.
  - scale: answer 0-3 (not at all / several days / more than half the days /
    nearly every day); points = value * weight.
  - choice: answer is an option value; each option carries its own `points`.
score_screener(screener_id, answers) returns
  {band, score, max_score, result_text, recommendations, disclaimer}.
"""
from __future__ import annotations

DISCLAIMER = "Preliminary result only — not a diagnosis"

_YES_NO = [{"value": "yes", "label": "Yes"}, {"value": "no", "label": "No"}]
_SCALE = [
    {"value": 0, "label": "Not at all"},
    {"value": 1, "label": "Several days"},
    {"value": 2, "label": "More than half the days"},
    {"value": 3, "label": "Nearly every day"},
]


def _q(qid, text, qtype="yes_no", weight=1, options=None):
    q = {"id": qid, "text": text, "type": qtype, "weight": weight}
    if options is not None:
        q["options"] = options
    elif qtype == "yes_no":
        q["options"] = _YES_NO
    elif qtype == "scale":
        q["options"] = _SCALE
    return q


def _bands(low, moderate, high, rec_low, rec_mod, rec_high):
    return {
        "low": {"result_text": low, "recommendations": rec_low},
        "moderate": {"result_text": moderate, "recommendations": rec_mod},
        "high": {"result_text": high, "recommendations": rec_high},
    }


SEE_DOCTOR = [
    "Book a check-up with a doctor and share these answers.",
    "Bring any past test reports with you to the appointment.",
]
HEALTHY_HABITS = [
    "Keep a balanced diet with less sugar, salt and fried food.",
    "Walk or exercise for at least 30 minutes most days.",
    "Drink enough water and keep a regular sleep schedule.",
]

SCREENERS = [
    {
        "id": "diabetes_risk",
        "name": "Diabetes Risk",
        "description": "Checks common risk factors for type 2 diabetes.",
        "questions": [
            _q("age45", "Are you 45 years or older?", weight=1),
            _q("family", "Does a parent, brother or sister have diabetes?", weight=2),
            _q("overweight", "Are you overweight for your height?", weight=2),
            _q("inactive", "Do you get little or no physical activity in a typical week?", weight=1),
            _q("thirst", "Do you often feel very thirsty or need to urinate often?", weight=2),
            _q("tired", "Do you often feel unusually tired or hungry?", weight=1),
            _q("blurry", "Has your vision become blurry recently?", weight=1),
            _q("bp", "Have you ever been told you have high blood pressure?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low diabetes risk right now.",
            "Your answers suggest a moderate diabetes risk — a blood sugar test is worth considering.",
            "Your answers suggest a higher diabetes risk — please get a blood sugar test soon.",
            HEALTHY_HABITS,
            ["Ask a doctor or lab for a fasting blood sugar or HbA1c test."] + HEALTHY_HABITS,
            ["Get a fasting blood sugar or HbA1c test as soon as you can, and see a doctor with the result."] + HEALTHY_HABITS,
        ),
    },
    {
        "id": "hypertension_risk",
        "name": "High Blood Pressure Risk",
        "description": "Checks risk factors and warning signs for high blood pressure.",
        "questions": [
            _q("headache", "Do you often have headaches or feel dizzy?", weight=1),
            _q("family", "Does a close family member have high blood pressure?", weight=1),
            _q("salt", "Do you eat a lot of salty food or processed snacks?", weight=1),
            _q("overweight", "Are you overweight for your height?", weight=1),
            _q("smoke", "Do you smoke or use tobacco?", weight=2),
            _q("stress", "Do you feel stressed most days?", weight=1),
            _q("checked", "Has your blood pressure ever measured above 140/90?", weight=2),
            _q("nosebleed", "Do you get nosebleeds or a pounding feeling in your head or chest?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low blood pressure risk right now.",
            "Your answers suggest a moderate blood pressure risk — get your BP checked.",
            "Your answers suggest a higher blood pressure risk — get your BP checked soon.",
            HEALTHY_HABITS + ["Have your blood pressure checked at least once a year."],
            ["Have your blood pressure checked at a clinic or pharmacy this week."] + HEALTHY_HABITS,
            ["Have your blood pressure checked as soon as possible and see a doctor with the reading."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "heart_disease_risk",
        "name": "Heart Disease Risk",
        "description": "Checks risk factors and warning signs for heart disease.",
        "questions": [
            _q("chest", "Do you ever feel pain, pressure or tightness in your chest?", weight=3),
            _q("breath", "Do you get short of breath when walking or climbing stairs?", weight=2),
            _q("family", "Did a close family member have heart disease before age 60?", weight=1),
            _q("smoke", "Do you smoke or use tobacco?", weight=2),
            _q("diabetes", "Do you have diabetes or high blood pressure?", weight=1),
            _q("cholesterol", "Have you ever been told your cholesterol is high?", weight=1),
            _q("sweat", "Do you ever break into a cold sweat with chest discomfort?", weight=2),
            _q("swelling", "Do your feet or ankles swell often?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low heart disease risk right now.",
            "Your answers suggest a moderate heart disease risk — a heart check-up is worth considering.",
            "Your answers suggest a higher heart disease risk — please see a doctor soon.",
            HEALTHY_HABITS + ["Do not smoke, and have your BP and cholesterol checked yearly."],
            ["Book a heart check-up (BP, cholesterol, ECG if the doctor advises)."] + HEALTHY_HABITS,
            ["See a doctor soon — sooner if you have chest pain or severe breathlessness (seek emergency care for those)."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "anemia_risk",
        "name": "Anemia Risk",
        "description": "Checks symptoms that can be linked to low haemoglobin (anemia).",
        "questions": [
            _q("tired", "Do you often feel tired or weak without a clear reason?", weight=2),
            _q("pale", "Do your face, lips or inner eyelids look paler than usual?", weight=2),
            _q("dizzy", "Do you feel dizzy or light-headed when standing up?", weight=1),
            _q("breath", "Do you get short of breath easily?", weight=1),
            _q("heartbeat", "Does your heart race or pound without exertion?", weight=1),
            _q("diet", "Do you rarely eat meat, lentils, beans or green leafy vegetables?", weight=1),
            _q("periods", "Do you have very heavy monthly bleeding (if applicable)?", weight=1),
            _q("headache", "Do you have frequent headaches?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low anemia risk right now.",
            "Your answers suggest a moderate anemia risk — a blood test (CBC) is worth considering.",
            "Your answers suggest a higher anemia risk — please get a blood test soon.",
            ["Eat iron-rich foods (lentils, beans, leafy greens, meat) with vitamin C foods."],
            ["Ask for a CBC blood test to check haemoglobin."] + ["Eat iron-rich foods with vitamin C foods."],
            ["Get a CBC blood test soon and see a doctor with the result — do not start iron tablets without medical advice."],
        ),
    },
    {
        "id": "asthma_copd",
        "name": "Asthma / COPD Symptoms",
        "description": "Checks breathing symptoms linked to asthma or COPD.",
        "questions": [
            _q("wheeze", "Do you wheeze or make a whistling sound when breathing?", weight=2),
            _q("cough", "Do you have a cough that lasts more than 3 weeks?", weight=2),
            _q("night", "Does coughing or breathlessness wake you at night?", weight=1),
            _q("triggers", "Do dust, smoke, cold air or exercise trigger your breathing problems?", weight=1),
            _q("smoke", "Do you smoke, or did you smoke for many years?", weight=2),
            _q("phlegm", "Do you bring up phlegm most days?", weight=1),
            _q("tight", "Does your chest feel tight often?", weight=1),
            _q("inhaler", "Have you ever needed an inhaler or breathing medicine?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low likelihood of asthma/COPD symptoms right now.",
            "Your answers suggest some breathing symptoms — a lung check is worth considering.",
            "Your answers suggest significant breathing symptoms — please see a doctor soon.",
            ["Avoid smoke and dust where possible."],
            ["See a doctor for a breathing/lung function check (spirometry if advised).", "Avoid smoke and dust where possible."],
            ["See a doctor soon for a lung assessment. If you are very breathless, seek urgent care."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "kidney_disease_risk",
        "name": "Kidney Disease Risk",
        "description": "Checks risk factors and symptoms linked to kidney problems.",
        "questions": [
            _q("diabetes", "Do you have diabetes?", weight=2),
            _q("bp", "Do you have high blood pressure?", weight=2),
            _q("swelling", "Do your face, hands or feet swell often?", weight=2),
            _q("urine", "Has your urine become foamy, bloody, or much more/less frequent?", weight=2),
            _q("family", "Does a close family member have kidney disease?", weight=1),
            _q("painkillers", "Do you take painkillers almost daily?", weight=1),
            _q("back", "Do you have persistent pain in your lower back or sides?", weight=1),
            _q("tired", "Do you feel unusually tired with loss of appetite or nausea?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low kidney disease risk right now.",
            "Your answers suggest a moderate kidney risk — kidney function tests are worth considering.",
            "Your answers suggest a higher kidney risk — please see a doctor soon.",
            HEALTHY_HABITS + ["Drink enough water and avoid taking painkillers daily without advice."],
            ["Ask a doctor about kidney function tests (creatinine/eGFR and urine test)."] + HEALTHY_HABITS,
            ["See a doctor soon and ask about kidney function tests."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "liver_disease_risk",
        "name": "Liver Disease Risk",
        "description": "Checks risk factors and symptoms linked to liver problems.",
        "questions": [
            _q("jaundice", "Have your eyes or skin turned yellow recently?", weight=3),
            _q("alcohol", "Do you drink alcohol regularly?", weight=2),
            _q("hepatitis", "Have you ever had hepatitis B or C?", weight=2),
            _q("belly", "Do you have pain or swelling in the upper right belly?", weight=1),
            _q("nausea", "Do you often feel nauseous or lose your appetite?", weight=1),
            _q("darkurine", "Is your urine dark and your stool pale?", weight=1),
            _q("itching", "Do you have persistent itching without a rash?", weight=1),
            _q("tired", "Do you feel tired and weak for weeks at a time?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low liver disease risk right now.",
            "Your answers suggest a moderate liver risk — liver function tests are worth considering.",
            "Your answers suggest a higher liver risk — please see a doctor soon.",
            HEALTHY_HABITS + ["Avoid alcohol and unnecessary medicines."],
            ["Ask a doctor about liver function tests and hepatitis screening."] + HEALTHY_HABITS,
            ["See a doctor soon — yellow eyes/skin should be checked urgently."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "thyroid_risk",
        "name": "Thyroid Risk",
        "description": "Checks symptoms linked to thyroid problems.",
        "questions": [
            _q("weight", "Have you gained or lost weight without trying?", weight=1),
            _q("tired", "Do you feel tired, cold, or sluggish most days?", weight=1),
            _q("heartbeat", "Does your heart race, or do your hands shake?", weight=1),
            _q("hair", "Is your hair falling out more than usual, or skin very dry?", weight=1),
            _q("mood", "Do you feel anxious, irritable or low in mood often?", weight=1),
            _q("neck", "Do you have a swelling in the front of your neck?", weight=2),
            _q("periods", "Have your periods become irregular (if applicable)?", weight=1),
            _q("family", "Does a close family member have thyroid disease?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low thyroid risk right now.",
            "Your answers suggest a moderate thyroid risk — a thyroid test is worth considering.",
            "Your answers suggest a higher thyroid risk — please see a doctor soon.",
            HEALTHY_HABITS,
            ["Ask a doctor about a thyroid test (TSH)."] + HEALTHY_HABITS,
            ["See a doctor and ask about a thyroid test (TSH)."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "depression_phq2",
        "name": "Depression Screening (PHQ-2 style)",
        "description": "Two questions about low mood and loss of interest over the past 2 weeks.",
        "questions": [
            _q("interest", "Little interest or pleasure in doing things?", qtype="scale", weight=1),
            _q("down", "Feeling down, depressed, or hopeless?", qtype="scale", weight=1),
        ],
        "bands": _bands(
            "Your answers do not suggest significant depression symptoms right now.",
            "Your answers suggest some low-mood symptoms — consider talking to someone you trust or a doctor.",
            "Your answers suggest significant low-mood symptoms — please speak to a doctor soon.",
            ["Keep regular sleep, activity and contact with people you trust."],
            ["Talk to a trusted person or your doctor about how you feel."],
            ["Please speak to a doctor or mental health professional soon. If you feel you might harm yourself, seek help immediately."],
        ),
    },
    {
        "id": "anxiety_gad2",
        "name": "Anxiety Screening (GAD-2 style)",
        "description": "Two questions about nervousness and worry over the past 2 weeks.",
        "questions": [
            _q("nervous", "Feeling nervous, anxious, or on edge?", qtype="scale", weight=1),
            _q("worry", "Not being able to stop or control worrying?", qtype="scale", weight=1),
        ],
        "bands": _bands(
            "Your answers do not suggest significant anxiety symptoms right now.",
            "Your answers suggest some anxiety symptoms — consider talking to someone you trust or a doctor.",
            "Your answers suggest significant anxiety symptoms — please speak to a doctor soon.",
            ["Keep regular sleep and activity; limit caffeine if it worsens your worry."],
            ["Talk to a trusted person or your doctor about your worry."],
            ["Please speak to a doctor or mental health professional soon."],
        ),
    },
    {
        "id": "tb_symptoms",
        "name": "TB Symptoms Check",
        "description": "Checks symptoms linked to tuberculosis (TB).",
        "questions": [
            _q("cough", "Have you coughed for more than 2 weeks?", weight=3),
            _q("fever", "Do you have fever, especially in the evenings, for more than 2 weeks?", weight=2),
            _q("weight", "Have you lost weight without trying?", weight=1),
            _q("sweats", "Do you sweat heavily at night?", weight=1),
            _q("blood", "Have you coughed up blood?", weight=3),
            _q("contact", "Have you been in close contact with someone who has TB?", weight=2),
            _q("chest", "Do you have chest pain when breathing or coughing?", weight=1),
            _q("tired", "Do you feel tired and lose your appetite for weeks?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low likelihood of TB symptoms right now.",
            "Your answers suggest some TB-related symptoms — get checked at a clinic.",
            "Your answers suggest symptoms that need a TB check soon.",
            ["TB testing and treatment are free at government TB clinics in Pakistan."],
            ["Visit a TB clinic or doctor for a sputum test and chest X-ray if advised."],
            ["Please visit a TB clinic or doctor soon for testing — TB is curable with full treatment."],
        ),
    },
    {
        "id": "hepatitis_risk",
        "name": "Hepatitis Risk",
        "description": "Checks risk factors for hepatitis B and C.",
        "questions": [
            _q("jaundice", "Have you ever had yellow eyes or skin (jaundice)?", weight=2),
            _q("transfusion", "Have you ever received a blood transfusion or injection from an unsterilised syringe?", weight=2),
            _q("family", "Does a close family member have hepatitis B or C?", weight=1),
            _q("dental", "Have you had dental work or surgery with reused instruments?", weight=1),
            _q("tattoo", "Have you had a tattoo or piercing with shared equipment?", weight=1),
            _q("tired", "Do you feel tired with nausea or loss of appetite for weeks?", weight=1),
            _q("vaccinated", "Have you been vaccinated against hepatitis B?", weight=1),
            _q("darkurine", "Is your urine dark for no clear reason?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low hepatitis risk right now.",
            "Your answers suggest a moderate hepatitis risk — screening is worth considering.",
            "Your answers suggest a higher hepatitis risk — please get screened soon.",
            ["Hepatitis B vaccination protects you — ask about it if you are not vaccinated."],
            ["Ask a doctor or lab for hepatitis B and C screening."],
            ["Get hepatitis B and C screening soon and see a doctor with the result."],
        ),
    },
    {
        "id": "dengue_risk",
        "name": "Dengue Risk",
        "description": "Checks symptoms linked to dengue fever.",
        "questions": [
            _q("fever", "Do you have a sudden high fever (above 101°F / 38.3°C)?", weight=2),
            _q("headache", "Do you have a severe headache or pain behind the eyes?", weight=1),
            _q("body", "Do you have severe muscle or joint pain?", weight=1),
            _q("rash", "Do you have a skin rash?", weight=1),
            _q("nausea", "Do you feel nauseous or have you vomited?", weight=1),
            _q("bleeding", "Do you have bleeding gums, nosebleeds, or easy bruising?", weight=3),
            _q("mosquito", "Have you been bitten by mosquitoes recently, or is there standing water nearby?", weight=1),
            _q("platelets", "Has a doctor told you your platelets are low?", weight=2),
        ],
        "bands": _bands(
            "Your answers suggest a low likelihood of dengue right now.",
            "Your answers suggest some dengue-like symptoms — get checked and rest.",
            "Your answers suggest symptoms that need medical attention soon.",
            ["Rest, drink fluids, and remove standing water where mosquitoes breed."],
            ["See a doctor for a dengue test (NS1/CBC) and rest with plenty of fluids."],
            ["Seek medical care soon — warning signs like bleeding or severe pain need urgent attention."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "malaria_risk",
        "name": "Malaria Risk",
        "description": "Checks symptoms linked to malaria.",
        "questions": [
            _q("fever", "Do you have fever with chills and shivering?", weight=3),
            _q("sweats", "Do you sweat heavily as the fever comes down?", weight=1),
            _q("headache", "Do you have a headache with the fever?", weight=1),
            _q("vomit", "Do you feel nauseous or vomit with the fever?", weight=1),
            _q("cycles", "Does the fever come back every 2–3 days?", weight=2),
            _q("mosquito", "Have you been bitten by mosquitoes recently, or travelled to a malaria area?", weight=1),
            _q("tired", "Do you feel very tired or weak with the fever?", weight=1),
            _q("yellow", "Have your eyes or skin turned yellow with the fever?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low likelihood of malaria right now.",
            "Your answers suggest some malaria-like symptoms — get tested.",
            "Your answers suggest symptoms that need medical attention soon.",
            ["Use a mosquito net and remove standing water where mosquitoes breed."],
            ["See a doctor for a malaria test (blood smear/RDT) — early treatment works well."],
            ["Seek medical care soon for a malaria test."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "vitamin_d_deficiency",
        "name": "Vitamin D Deficiency Risk",
        "description": "Checks factors linked to low vitamin D.",
        "questions": [
            _q("sun", "Do you spend very little time in sunlight most days?", weight=2),
            _q("indoors", "Do you work or stay indoors most of the day?", weight=1),
            _q("bones", "Do you have bone pain, muscle weakness or frequent cramps?", weight=2),
            _q("tired", "Do you feel tired or low in mood often?", weight=1),
            _q("fracture", "Have you had a fracture from a minor fall?", weight=2),
            _q("diet", "Do you rarely eat fish, eggs or fortified foods?", weight=1),
            _q("covered", "Do you keep most of your skin covered when outdoors?", weight=1),
            _q("darkskin", "Do you have dark skin (which needs more sun to make vitamin D)?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low vitamin D deficiency risk right now.",
            "Your answers suggest a moderate vitamin D risk — a blood test is worth considering.",
            "Your answers suggest a higher vitamin D risk — please get tested and see a doctor.",
            ["Get some sunlight on your face and arms most days, and eat fish/eggs if you can."],
            ["Ask a doctor about a vitamin D blood test."] + ["Get some sunlight on your face and arms most days."],
            ["Get a vitamin D blood test and see a doctor — do not take high-dose supplements without medical advice."],
        ),
    },
    {
        "id": "diabetic_retinopathy_risk",
        "name": "Diabetic Retinopathy Risk",
        "description": "Checks risk factors for diabetes-related eye damage.",
        "questions": [
            _q("diabetes", "Do you have diabetes?", weight=2),
            _q("longdiabetes", "Have you had diabetes for more than 5 years?", weight=2),
            _q("blurry", "Has your vision become blurry, patchy or wavy?", weight=2),
            _q("floaters", "Do you see floating spots, flashes of light or dark areas in your vision?", weight=2),
            _q("bp", "Do you have high blood pressure?", weight=1),
            _q("sugar", "Is your blood sugar often poorly controlled?", weight=1),
            _q("eyecheck", "Have you not had an eye check in the last year?", weight=1),
            _q("lines", "Do straight lines look bent or distorted to you?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low eye-damage risk from diabetes right now.",
            "Your answers suggest a moderate eye risk — an eye check is worth considering.",
            "Your answers suggest a higher eye risk — please see an eye doctor soon.",
            HEALTHY_HABITS + ["Have your eyes checked at least once a year if you have diabetes."],
            ["Book a dilated eye examination with an eye doctor."] + HEALTHY_HABITS,
            ["See an eye doctor soon and share your diabetes history and these answers."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "lung_cancer_risk",
        "name": "Lung Cancer Risk",
        "description": "Checks risk factors and warning signs linked to lung cancer.",
        "questions": [
            _q("smoke", "Do you smoke cigarettes or use other tobacco?", weight=3),
            _q("years", "Have you smoked for more than 10 years?", weight=2),
            _q("cough", "Do you have a cough that has lasted more than 3 weeks?", weight=2),
            _q("blood", "Have you coughed up blood?", weight=3),
            _q("breath", "Do you get short of breath easily?", weight=1),
            _q("chest", "Do you have chest pain that does not go away?", weight=1),
            _q("weight", "Have you lost weight without trying?", weight=1),
            _q("family", "Did a close family member have lung cancer?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low lung cancer risk right now.",
            "Your answers suggest a moderate lung cancer risk — a doctor's check is worth considering.",
            "Your answers suggest a higher lung cancer risk — please see a doctor promptly.",
            ["Do not smoke, and avoid second-hand smoke where possible."],
            ["See a doctor about your cough and smoking history — ask about lung screening if advised."],
            ["See a doctor promptly — bring these answers and ask about a chest X-ray or CT scan if advised. This is not a diagnosis; only a doctor with tests can tell."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "parkinsons_risk",
        "name": "Parkinson's Risk",
        "description": "Checks movement and other changes linked to Parkinson's disease.",
        "questions": [
            _q("tremor", "Do your hands, fingers or chin shake when at rest?", weight=2),
            _q("slow", "Have your movements become noticeably slower or your steps smaller?", weight=2),
            _q("stiff", "Do your muscles feel stiff or rigid often?", weight=1),
            _q("balance", "Do you have trouble with balance or fall more often?", weight=2),
            _q("smell", "Have you lost your sense of smell?", weight=1),
            _q("sleep", "Do you act out your dreams in sleep (shout, kick or punch)?", weight=1),
            _q("handwriting", "Has your handwriting become much smaller than it used to be?", weight=1),
            _q("face", "Has your facial expression become less animated than before?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low Parkinson's risk right now.",
            "Your answers suggest some changes worth mentioning to a doctor.",
            "Your answers suggest changes that should be checked by a doctor promptly.",
            HEALTHY_HABITS + ["Stay active — walking and balance exercises help mobility."],
            ["Mention these changes at your next doctor visit, or book a check-up."],
            ["See a doctor promptly — a neurologist can assess movement changes properly. This is not a diagnosis."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "alzheimers_memory_risk",
        "name": "Alzheimer's / Memory Risk",
        "description": "Checks memory and thinking changes linked to dementia risk.",
        "questions": [
            _q("forget", "Do you often forget recent conversations or events?", weight=2),
            _q("repeat", "Do you ask the same question over and over?", weight=2),
            _q("words", "Do you struggle to find the right words when speaking?", weight=1),
            _q("tasks", "Do familiar tasks (cooking, paying bills) feel harder than before?", weight=2),
            _q("lost", "Do you get lost in places you know well?", weight=2),
            _q("mood", "Has your mood or personality changed noticeably?", weight=1),
            _q("family", "Did a parent, brother or sister develop dementia or Alzheimer's?", weight=1),
            _q("confusion", "Do you feel confused about the time, date or place?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low memory-problem risk right now.",
            "Your answers suggest some memory changes — a doctor's check is worth considering.",
            "Your answers suggest memory changes that should be checked by a doctor promptly.",
            ["Keep your mind active (reading, conversation, puzzles) and stay socially connected."],
            ["Book a memory check-up with a doctor and bring a family member if you can."],
            ["See a doctor promptly — memory changes need a proper assessment. This is not a diagnosis; only a doctor can tell."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "breast_cancer_risk",
        "name": "Breast Cancer Risk",
        "description": "Checks risk factors and warning signs linked to breast cancer.",
        "questions": [
            _q("lump", "Have you noticed a lump or thickening in your breast or underarm?", weight=3),
            _q("change", "Has the shape, size or skin of your breast changed (dimpling, redness, puckering)?", weight=2),
            _q("nipple", "Do you have nipple discharge, or has a nipple turned inward?", weight=2),
            _q("pain", "Do you have persistent breast or nipple pain?", weight=1),
            _q("family", "Did a close family member (mother, sister) have breast cancer?", weight=2),
            _q("age", "Are you 40 years or older?", weight=1),
            _q("periods", "Did your periods start before age 12 or stop after age 55?", weight=1),
            _q("hormones", "Have you used hormone therapy for many years?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low breast cancer risk right now.",
            "Your answers suggest a moderate breast cancer risk — a doctor's check is worth considering.",
            "Your answers suggest a higher breast cancer risk — please see a doctor promptly.",
            ["Check your breasts regularly and report any new change to a doctor."],
            ["See a doctor about the change you noticed and ask about breast screening (mammogram if advised)."],
            ["See a doctor promptly — a new lump or breast change needs a proper check. This is not a diagnosis; only a doctor with tests can tell."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "blood_cancer_risk",
        "name": "Blood Cancer Risk",
        "description": "Checks symptoms linked to blood cancers such as leukaemia or lymphoma.",
        "questions": [
            _q("tired", "Do you feel tired, weak or pale for weeks without a clear reason?", weight=2),
            _q("fever", "Do you get frequent fevers or infections that keep coming back?", weight=2),
            _q("bruise", "Do you bruise easily or bleed longer than usual from small cuts?", weight=2),
            _q("nodes", "Do you have swollen glands (neck, armpit or groin) that do not go away?", weight=2),
            _q("bones", "Do you have persistent bone or joint pain?", weight=1),
            _q("weight", "Have you lost weight or appetite without trying?", weight=1),
            _q("sweats", "Do you have drenching night sweats?", weight=1),
            _q("belly", "Do you feel fullness or pain in the upper left belly?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low blood cancer risk right now.",
            "Your answers suggest a moderate blood cancer risk — a blood test is worth considering.",
            "Your answers suggest a higher blood cancer risk — please see a doctor promptly.",
            HEALTHY_HABITS,
            ["Ask a doctor for a blood test (CBC) to check your blood counts."],
            ["See a doctor promptly and ask for a blood test (CBC). This is not a diagnosis; only a doctor with tests can tell."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "oral_cancer_risk",
        "name": "Oral Cancer Risk",
        "description": "Checks risk factors and warning signs linked to mouth cancer.",
        "questions": [
            _q("sore", "Do you have a mouth sore or ulcer that has not healed in 2 weeks?", weight=3),
            _q("patch", "Do you have a white or red patch inside your mouth that does not go away?", weight=2),
            _q("lump", "Do you feel a lump in your mouth, neck or throat?", weight=2),
            _q("tobacco", "Do you smoke, chew tobacco, gutka or betel nut (paan)?", weight=3),
            _q("alcohol", "Do you drink alcohol regularly?", weight=1),
            _q("swallow", "Do you have trouble swallowing or chewing?", weight=1),
            _q("voice", "Has your voice been hoarse for more than 2 weeks?", weight=1),
            _q("pain", "Do you have persistent mouth, jaw or ear pain?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low oral cancer risk right now.",
            "Your answers suggest a moderate oral cancer risk — a dentist or doctor's check is worth considering.",
            "Your answers suggest a higher oral cancer risk — please see a doctor or dentist promptly.",
            ["Do not smoke or chew tobacco/gutka, and keep your mouth clean."],
            ["See a dentist or doctor about the sore or patch in your mouth."],
            ["See a doctor or dentist promptly — a sore or patch that does not heal needs a proper check. This is not a diagnosis; only a doctor with tests can tell."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "brain_tumour_risk",
        "name": "Brain Tumour Risk",
        "description": "Checks warning signs linked to brain tumours.",
        "questions": [
            _q("headache", "Do you have headaches that are new, severe, or worse in the morning?", weight=2),
            _q("seizure", "Have you had a seizure or fit?", weight=3),
            _q("vision", "Has your vision become blurred or double?", weight=2),
            _q("weakness", "Do you have weakness or numbness on one side of your body?", weight=2),
            _q("speech", "Do you have trouble speaking or understanding words?", weight=2),
            _q("balance", "Do you have new problems with balance or coordination?", weight=1),
            _q("personality", "Has your personality or behaviour changed noticeably?", weight=1),
            _q("vomit", "Do you vomit often along with headaches, without a stomach illness?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low brain tumour risk right now.",
            "Your answers suggest some warning signs — a doctor's check is worth considering.",
            "Your answers suggest warning signs that should be checked by a doctor promptly.",
            ["Keep a note of when headaches or other symptoms happen, to show a doctor."],
            ["See a doctor about these symptoms and ask whether a brain scan is needed."],
            ["See a doctor promptly — a seizure, one-sided weakness or severe new headaches need urgent attention. This is not a diagnosis; only a doctor with tests can tell."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "covid_severity_risk",
        "name": "COVID Severity Risk",
        "description": "Checks warning signs for severe COVID-19 illness.",
        "questions": [
            _q("breath", "Do you have trouble breathing or feel short of breath?", weight=3),
            _q("fever", "Do you have a high fever that does not come down with medicine?", weight=2),
            _q("chest", "Do you have persistent chest pain or pressure?", weight=3),
            _q("oxygen", "Has a pulse oximeter shown your oxygen below 94%?", weight=2),
            _q("age", "Are you 60 years or older?", weight=1),
            _q("condition", "Do you have diabetes, heart, lung or kidney disease, or a weak immune system?", weight=2),
            _q("lips", "Do your lips or face look bluish?", weight=2),
            _q("confused", "Do you feel confused, drowsy, or hard to wake up?", weight=2),
        ],
        "bands": _bands(
            "Your answers suggest a low risk of severe COVID illness right now.",
            "Your answers suggest a moderate risk — monitor your symptoms and get checked.",
            "Your answers suggest a higher risk of severe illness — seek medical care urgently.",
            ["Rest, drink fluids, and keep away from others while ill."],
            ["See a doctor or get tested, and check your oxygen and temperature regularly."],
            ["Seek medical care urgently — trouble breathing, chest pain or low oxygen need emergency attention."] + SEE_DOCTOR,
        ),
    },
    {
        "id": "pregnancy_complications_risk",
        "name": "Pregnancy Complications Risk",
        "description": "Checks warning signs of complications during pregnancy.",
        "questions": [
            _q("bp", "Do you have high blood pressure, or has it risen during this pregnancy?", weight=2),
            _q("headache", "Do you have severe headaches or vision changes (blurring, flashing lights)?", weight=3),
            _q("swelling", "Do your face or hands swell suddenly?", weight=2),
            _q("bleeding", "Have you had vaginal bleeding during this pregnancy?", weight=3),
            _q("diabetes", "Do you have diabetes or gestational diabetes?", weight=2),
            _q("pain", "Do you have severe belly pain?", weight=2),
            _q("movement", "Has your baby's movement reduced noticeably?", weight=2),
            _q("fever", "Do you have a fever above 101°F / 38.3°C?", weight=1),
        ],
        "bands": _bands(
            "Your answers suggest a low pregnancy-complication risk right now.",
            "Your answers suggest a moderate pregnancy risk — mention these to your doctor soon.",
            "Your answers suggest a higher pregnancy risk — please see your doctor promptly.",
            ["Attend your antenatal check-ups and take the medicines your doctor prescribed."],
            ["Tell your doctor about these symptoms at your next visit — sooner if they worsen."],
            ["See your doctor promptly, or go to hospital urgently for bleeding, severe pain or reduced baby movement. This is not a diagnosis; only a doctor can assess."] + SEE_DOCTOR,
        ),
    },
]

SCREENERS_BY_ID = {s["id"]: s for s in SCREENERS}


def _question_points(question: dict, answer) -> int:
    """Points earned for one answer (0 .. max for that question)."""
    qtype = question["type"]
    weight = question.get("weight", 1)
    if qtype == "yes_no":
        if answer is True or (isinstance(answer, str) and answer.lower() in ("yes", "y", "true", "1")):
            return weight
        return 0
    if qtype == "scale":
        try:
            value = int(answer)
        except (TypeError, ValueError):
            return 0
        return max(0, min(3, value)) * weight
    if qtype == "choice":
        for opt in question.get("options", []):
            if str(opt.get("value")) == str(answer):
                return int(opt.get("points", 0))
        return 0
    return 0


def _question_max(question: dict) -> int:
    qtype = question["type"]
    weight = question.get("weight", 1)
    if qtype == "yes_no":
        return weight
    if qtype == "scale":
        return 3 * weight
    if qtype == "choice":
        return max((int(o.get("points", 0)) for o in question.get("options", [])), default=0)
    return 0


def score_screener(screener_id: str, answers: dict) -> dict:
    """Score a screener's answers. Returns band, score, result text,
    recommendations and the mandatory disclaimer. Raises ValueError for an
    unknown screener id."""
    screener = SCREENERS_BY_ID.get(screener_id)
    if screener is None:
        raise ValueError(f"Unknown screener: {screener_id}")
    answers = answers or {}
    score = 0
    max_score = 0
    for q in screener["questions"]:
        score += _question_points(q, answers.get(q["id"]))
        max_score += _question_max(q)
    ratio = (score / max_score) if max_score else 0.0
    if ratio < 0.34:
        band = "low"
    elif ratio < 0.67:
        band = "moderate"
    else:
        band = "high"
    band_info = screener["bands"][band]
    return {
        "band": band,
        "score": score,
        "max_score": max_score,
        "result_text": band_info["result_text"],
        "recommendations": list(band_info["recommendations"]),
        "disclaimer": DISCLAIMER,
    }
