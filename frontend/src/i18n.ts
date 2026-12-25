export type UiLang = 'en' | 'hi' | 'mr'

export const SUPPORTED_LANGUAGES = [
  { code: 'en', name: 'English', speech: 'en-IN', uiReady: true },
  { code: 'hi', name: 'हिन्दी (Hindi)', speech: 'hi-IN', uiReady: true },
  { code: 'mr', name: 'मराठी (Marathi)', speech: 'mr-IN', uiReady: true },
  { code: 'bn', name: 'বাংলা (Bengali)', speech: 'bn-IN', uiReady: false },
  { code: 'gu', name: 'ગુજરાતી (Gujarati)', speech: 'gu-IN', uiReady: false },
  { code: 'ta', name: 'தமிழ் (Tamil)', speech: 'ta-IN', uiReady: false },
  { code: 'te', name: 'తెలుగు (Telugu)', speech: 'te-IN', uiReady: false },
  { code: 'kn', name: 'ಕನ್ನಡ (Kannada)', speech: 'kn-IN', uiReady: false },
  { code: 'ml', name: 'മലയാളം (Malayalam)', speech: 'ml-IN', uiReady: false },
  { code: 'pa', name: 'ਪੰਜਾਬੀ (Punjabi)', speech: 'pa-IN', uiReady: false },
  { code: 'ur', name: 'اردو (Urdu)', speech: 'ur-IN', uiReady: false },
  { code: 'or', name: 'ଓଡ଼ିଆ (Odia)', speech: 'or-IN', uiReady: false },
] as const

export function toUiLang(code: string): UiLang {
  return code === 'hi' || code === 'mr' ? code : 'en'
}

export function speechCodeFor(code: string): string {
  return SUPPORTED_LANGUAGES.find((l) => l.code === code)?.speech || 'en-IN'
}

const DICT: Record<UiLang, Record<string, string>> = {
  en: {
    dashboard: 'Dashboard',
    records: 'Medical Records',
    translate: 'Translate & Simplify',
    assistant: 'AI Assistant',
    voice: 'Voice Assistant',
    symptoms: 'Symptom Guide',
    reminders: 'Medication Reminders',
    appointments: 'Appointments',
    facilities: 'Find Facilities',
    education: 'Health Education',
    emergency: 'Emergency Help',
    profile: 'My Profile',
    logout: 'Log out',
    online: 'System online',
    offline: 'Offline mode',
    greeting: 'Welcome back',
    disclaimer: 'Information support only. Not a substitute for qualified medical care.',
  },
  hi: {
    dashboard: 'डैशबोर्ड',
    records: 'चिकित्सा रिकॉर्ड',
    translate: 'अनुवाद और सरलीकरण',
    assistant: 'AI सहायक',
    voice: 'वॉइस सहायक',
    symptoms: 'लक्षण गाइड',
    reminders: 'दवा रिमाइंडर',
    appointments: 'अपॉइंटमेंट',
    facilities: 'स्वास्थ्य केंद्र खोजें',
    education: 'स्वास्थ्य शिक्षा',
    emergency: 'आपातकालीन सहायता',
    profile: 'मेरी प्रोफ़ाइल',
    logout: 'लॉग आउट',
    online: 'सिस्टम ऑनलाइन',
    offline: 'ऑफ़लाइन मोड',
    greeting: 'वापसी पर स्वागत है',
    disclaimer: 'केवल जानकारी के लिए। योग्य डॉक्टर की सलाह का विकल्प नहीं है।',
  },
  mr: {
    dashboard: 'डॅशबोर्ड',
    records: 'वैद्यकीय नोंदी',
    translate: 'भाषांतर आणि सोपे स्पष्टीकरण',
    assistant: 'AI सहाय्यक',
    voice: 'व्हॉइस सहाय्यक',
    symptoms: 'लक्षण मार्गदर्शक',
    reminders: 'औषध स्मरणपत्रे',
    appointments: 'डॉक्टर भेटी',
    facilities: 'आरोग्य केंद्रे शोधा',
    education: 'आरोग्य शिक्षण',
    emergency: 'आपत्कालीन मदत',
    profile: 'माझी प्रोफाईल',
    logout: 'लॉग आउट',
    online: 'सिस्टम ऑनलाइन',
    offline: 'ऑफलाइन मोड',
    greeting: 'पुन्हा स्वागत आहे',
    disclaimer: 'केवळ माहितीसाठी. तज्ज्ञ डॉक्टरांच्या सल्ल्याला पर्याय नाही.',
  },
}

export function t(lang: UiLang, key: string): string {
  return DICT[lang]?.[key] || DICT.en[key] || key
}
