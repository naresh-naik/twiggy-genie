"""Small ordering vocabulary for Hindi speech transcripts and Roman Hinglish."""

import re

WORDS = {
    "मुझे": "mujhe",
    "मेरा": "mera",
    "एक": "ek",
    "दो": "do",
    "तीन": "teen",
    "चार": "four",
    "डोसा": "dosa",
    "डोसे": "dosa",
    "मसाला": "masala",
    "इडली": "idli",
    "पनीर": "paneer",
    "बिरयानी": "biryani",
    "चावल": "rice",
    "थाली": "thali",
    "चाट": "chaat",
    "रोल": "roll",
    "वेज": "veg",
    "शाकाहारी": "veg",
    "जैन": "jain",
    "तीखा": "teekha",
    "कम": "kam",
    "मिर्च": "mirch",
    "बिना": "bina",
    "मूंगफली": "moongfali",
    "मूँगफली": "moongfali",
    "दूध": "doodh",
    "अंडा": "anda",
    "नहीं": "nahi",
    "मत": "mat",
    "डालना": "daalna",
    "और": "and",
    "चाहिए": "chahiye",
    "रुपये": "rupees",
    "रुपए": "rupees",
    "के": "ke",
    "अंदर": "andar",
    "नीचे": "neeche",
    "मिनट": "min",
    "में": "mein",
    "दिखाओ": "dikhao",
    "बताओ": "batao",
    "कर": "kar",
    "करो": "karo",
    "कार्ट": "cart",
    "हटा": "hata",
    "इसे": "ise",
    "ऐड": "add",
    "ऑर्डर": "order",
    "कहाँ": "kahan",
    "है": "hai",
    "हाँ": "haan",
    "हां": "haan",
    "जी": "ji",
}
COMMANDS = {
    "cart dikhao": "review cart",
    "mera cart dikhao": "review cart",
    "ise add karo": "add it",
    "ye add karo": "add it",
    "isko add kar do": "add it",
    "mera order kahan hai": "track order",
    "order kahan hai": "track order",
    "order cancel karo": "cancel order",
    "rehne do": "no",
    "nahi chahiye": "no",
    "mera usual": "my usual",
}


def normalize(text):
    s = text.lower().translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    s = re.sub(r"[ऀ-ॣ॰-ॿ]+", lambda m: WORDS.get(m[0], m[0]), s)
    s = " ".join(s.split()).rstrip("।.! ")
    s = re.sub(r"^mujhe +", "", s)
    s = re.sub(r"\b(?:rupaye|rupay|rupe|rs)\b", "rupees", s)
    s = re.sub(r"\b(?:aur)\b", "and", s)
    s = re.sub(r"\b(?:dikhao|batao|sujhao)\b", "suggest", COMMANDS.get(s, s))
    s = re.sub(r"^(?:ise |isko )?(ek|do|teen|four|\d+) kar (?:do|karo)$", r"make it \1", s)
    s = re.sub(r"\bhata (?:do|karo)$", "remove", s)
    return s
