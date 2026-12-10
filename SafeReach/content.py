"""content.py - predefined (reviewed) emergency text in English, Kannada and Hindi.

The admin never types translations. The app picks the ready-made sentence for the
chosen disaster type + language and fills in the location. Ask a native speaker to
review these sentences before any real-world use.
"""
DISASTER_TYPES = ["Flood", "Storm", "Cyclone", "Landslide", "Other"]
SEVERITIES = ["Low", "Medium", "High", "Critical"]
LANGUAGES = {"en": "English", "kn": "ಕನ್ನಡ", "hi": "हिन्दी"}

TITLES = {
    "Flood":     {"en": "Flood Warning",     "kn": "ಪ್ರವಾಹ ಎಚ್ಚರಿಕೆ",     "hi": "बाढ़ की चेतावनी"},
    "Storm":     {"en": "Storm Warning",     "kn": "ಬಿರುಗಾಳಿ ಎಚ್ಚರಿಕೆ",    "hi": "तूफ़ान की चेतावनी"},
    "Cyclone":   {"en": "Cyclone Warning",   "kn": "ಚಂಡಮಾರುತ ಎಚ್ಚರಿಕೆ",   "hi": "चक्रवात की चेतावनी"},
    "Landslide": {"en": "Landslide Warning", "kn": "ಭೂಕುಸಿತ ಎಚ್ಚರಿಕೆ",    "hi": "भूस्खलन की चेतावनी"},
    "Other":     {"en": "Emergency Alert",   "kn": "ತುರ್ತು ಎಚ್ಚರಿಕೆ",     "hi": "आपातकालीन चेतावनी"},
}

# First sentence of the alert (contains the location).
INTRO = {
    "Flood":     {"en": "Flood warning for {location}.", "kn": "{location} ಗೆ ಪ್ರವಾಹ ಎಚ್ಚರಿಕೆ.", "hi": "{location} के लिए बाढ़ की चेतावनी।"},
    "Storm":     {"en": "Storm warning for {location}.", "kn": "{location} ಗೆ ಬಿರುಗಾಳಿ ಎಚ್ಚರಿಕೆ.", "hi": "{location} के लिए तूफ़ान की चेतावनी।"},
    "Cyclone":   {"en": "Cyclone warning for {location}.", "kn": "{location} ಗೆ ಚಂಡಮಾರುತ ಎಚ್ಚರಿಕೆ.", "hi": "{location} के लिए चक्रवात की चेतावनी।"},
    "Landslide": {"en": "Landslide warning for {location}.", "kn": "{location} ಗೆ ಭೂಕುಸಿತ ಎಚ್ಚರಿಕೆ.", "hi": "{location} के लिए भूस्खलन की चेतावनी।"},
    "Other":     {"en": "Emergency alert for {location}.", "kn": "{location} ಗೆ ತುರ್ತು ಎಚ್ಚರಿಕೆ.", "hi": "{location} के लिए आपातकालीन चेतावनी।"},
}

# What people should do (used alone in SMS to keep it short).
ACTIONS = {
    "Flood": {"en": "Move to higher ground and avoid flooded roads.",
              "kn": "ಎತ್ತರದ ಪ್ರದೇಶಕ್ಕೆ ತೆರಳಿ ಮತ್ತು ನೀರು ತುಂಬಿದ ರಸ್ತೆಗಳನ್ನು ತಪ್ಪಿಸಿ.",
              "hi": "ऊँची जगह पर जाएँ और पानी भरी सड़कों से बचें।"},
    "Storm": {"en": "Stay indoors and keep away from windows and trees.",
              "kn": "ಮನೆಯೊಳಗೆ ಇರಿ ಮತ್ತು ಕಿಟಕಿ ಹಾಗೂ ಮರಗಳಿಂದ ದೂರವಿರಿ.",
              "hi": "घर के अंदर रहें और खिड़कियों व पेड़ों से दूर रहें।"},
    "Cyclone": {"en": "Move to the nearest shelter if you are told to evacuate.",
                "kn": "ಸೂಚನೆ ನೀಡಿದರೆ ಹತ್ತಿರದ ಆಶ್ರಯ ಕೇಂದ್ರಕ್ಕೆ ಸ್ಥಳಾಂತರಗೊಳ್ಳಿ.",
                "hi": "निर्देश मिलने पर नज़दीकी आश्रय स्थल पर चले जाएँ।"},
    "Landslide": {"en": "Stay away from steep slopes and move to safer ground.",
                  "kn": "ಕಡಿದಾದ ಇಳಿಜಾರುಗಳಿಂದ ದೂರವಿರಿ ಮತ್ತು ಸುರಕ್ಷಿತ ಸ್ಥಳಕ್ಕೆ ಹೋಗಿ.",
                  "hi": "ढलानों से दूर रहें और सुरक्षित स्थान पर जाएँ।"},
    "Other": {"en": "Follow official instructions and stay safe.",
              "kn": "ಅಧಿಕೃತ ಸೂಚನೆಗಳನ್ನು ಪಾಲಿಸಿ ಮತ್ತು ಸುರಕ್ಷಿತವಾಗಿರಿ.",
              "hi": "आधिकारिक निर्देशों का पालन करें और सुरक्षित रहें।"},
}

# Full message = first sentence + action.
MESSAGES = {t: {l: INTRO[t][l] + " " + ACTIONS[t][l] for l in LANGUAGES} for t in DISASTER_TYPES}

SAFETY = {
    "Flood": {
        "en": ["Move to higher ground immediately.", "Do not walk or drive through flood water."],
        "kn": ["ತಕ್ಷಣ ಎತ್ತರದ ಪ್ರದೇಶಕ್ಕೆ ಹೋಗಿ.", "ಪ್ರವಾಹದ ನೀರಿನಲ್ಲಿ ನಡೆಯಬೇಡಿ ಅಥವಾ ವಾಹನ ಓಡಿಸಬೇಡಿ."],
        "hi": ["तुरंत ऊँची जगह पर जाएँ।", "बाढ़ के पानी में पैदल या गाड़ी से न जाएँ।"],
    },
    "Storm": {
        "en": ["Stay indoors and away from windows.", "Do not shelter under trees or near electric poles."],
        "kn": ["ಮನೆಯೊಳಗೆ ಇರಿ ಮತ್ತು ಕಿಟಕಿಗಳಿಂದ ದೂರವಿರಿ.", "ಮರಗಳ ಕೆಳಗೆ ಅಥವಾ ವಿದ್ಯುತ್ ಕಂಬಗಳ ಬಳಿ ಆಶ್ರಯ ಪಡೆಯಬೇಡಿ."],
        "hi": ["घर के अंदर रहें और खिड़कियों से दूर रहें।", "पेड़ों के नीचे या बिजली के खंभों के पास शरण न लें।"],
    },
    "Cyclone": {
        "en": ["Follow official evacuation orders without delay.", "Keep an emergency kit with food, water and medicines."],
        "kn": ["ಅಧಿಕೃತ ಸ್ಥಳಾಂತರ ಸೂಚನೆಗಳನ್ನು ತಕ್ಷಣ ಪಾಲಿಸಿ.", "ಆಹಾರ, ನೀರು ಮತ್ತು ಔಷಧಿಗಳಿರುವ ತುರ್ತು ಕಿಟ್ ಸಿದ್ಧವಾಗಿಡಿ."],
        "hi": ["आधिकारिक निकासी आदेशों का तुरंत पालन करें।", "खाना, पानी और दवाइयों वाली आपातकालीन किट तैयार रखें।"],
    },
    "Landslide": {
        "en": ["Move away from steep slopes and river channels.", "Watch for cracks, tilting trees or unusual sounds."],
        "kn": ["ಕಡಿದಾದ ಇಳಿಜಾರು ಮತ್ತು ನದಿ ಹರಿವಿನ ಪ್ರದೇಶಗಳಿಂದ ದೂರ ಸರಿಯಿರಿ.", "ಬಿರುಕುಗಳು, ವಾಲಿದ ಮರಗಳು ಅಥವಾ ಅಸಾಮಾನ್ಯ ಶಬ್ದಗಳ ಬಗ್ಗೆ ಎಚ್ಚರದಿಂದಿರಿ."],
        "hi": ["ढलानों और नदी के रास्तों से दूर जाएँ।", "दरारों, झुके हुए पेड़ों या असामान्य आवाज़ों पर नज़र रखें।"],
    },
    "Other": {
        "en": ["Follow instructions from local authorities.", "Keep your phone charged and stay informed."],
        "kn": ["ಸ್ಥಳೀಯ ಅಧಿಕಾರಿಗಳ ಸೂಚನೆಗಳನ್ನು ಪಾಲಿಸಿ.", "ನಿಮ್ಮ ಫೋನ್ ಚಾರ್ಜ್ ಇರಿಸಿ ಮತ್ತು ಮಾಹಿತಿ ತಿಳಿಯುತ್ತಿರಿ."],
        "hi": ["स्थानीय अधिकारियों के निर्देशों का पालन करें।", "अपना फ़ोन चार्ज रखें और जानकारी लेते रहें।"],
    },
}

# Used when building SMS text.
SEVERITY_LABELS = {
    "Low":      {"en": "Low",      "kn": "ಕಡಿಮೆ",  "hi": "कम"},
    "Medium":   {"en": "Medium",   "kn": "ಮಧ್ಯಮ",  "hi": "मध्यम"},
    "High":     {"en": "High",     "kn": "ಹೆಚ್ಚು",  "hi": "उच्च"},
    "Critical": {"en": "Critical", "kn": "ಗಂಭೀರ",  "hi": "गंभीर"},
}
SMS_LABELS = {
    "area":     {"en": "Area",            "kn": "ಪ್ರದೇಶ",                "hi": "क्षेत्र"},
    "severity": {"en": "Severity",        "kn": "ತೀವ್ರತೆ",               "hi": "गंभीरता"},
    "shelter":  {"en": "Nearest shelter", "kn": "ಹತ್ತಿರದ ಆಶ್ರಯ ಕೇಂದ್ರ",  "hi": "नज़दीकी आश्रय स्थल"},
}
