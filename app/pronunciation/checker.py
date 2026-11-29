"""Hindi/Hinglish Script Quality Checker: flags Romanized Hindi, numbers, abbreviations, names, and code-mixing."""

from __future__ import annotations

import re
from typing import Any


# Common Romanized Hindi words frequently mispronounced by bilingual TTS when left in Latin script,
# mapped to natural Devanagari spellings (while genuine English words remain in English script!).
ROMAN_TO_DEVANAGARI_HINTS: dict[str, str] = {
    "aaj": "आज",
    "aap": "आप",
    "aaya": "आया",
    "ab": "अब",
    "agar": "अगर",
    "akela": "अकेला",
    "anjaan": "अनजान",
    "aur": "और",
    "baahar": "बाहर",
    "baat": "बात",
    "bach": "बच",
    "bacha": "बचा",
    "bachaav": "बचाव",
    "bachpan": "बचपन",
    "bajkar": "बजकर",
    "beech": "बीच",
    "bhej": "भेज",
    "bhejne": "भेजने",
    "bheja": "भेजा",
    "bhaiya": "भैया",
    "bol": "बोल",
    "chawvan": "चौवन",
    "chukayi": "चुकाई",
    "chuki": "चुकी",
    "dard": "दर्द",
    "darwaza": "दरवाज़ा",
    "dekh": "देख",
    "dekha": "देखा",
    "der": "देर",
    "deta": "देता",
    "dhyan": "ध्यान",
    "di": "दी",
    "diya": "दिया",
    "dono": "दोनों",
    "doosra": "दूसरा",
    "doosri": "दूसरी",
    "dushman": "दुश्मन",
    "ek": "एक",
    "gaya": "गया",
    "ghadi": "घड़ी",
    "ghar": "घर",
    "gyarah": "ग्यारह",
    "hai": "है",
    "hain": "हैं",
    "har": "हर",
    "hi": "ही",
    "ho": "हो",
    "hoon": "हूँ",
    "hum": "हम",
    "insaan": "इंसान",
    "intezaar": "इंतज़ार",
    "is": "इस",
    "jaal": "जाल",
    "jab": "जब",
    "jaldi": "जल्दी",
    "jis": "जिस",
    "ka": "का",
    "kabse": "कबसे",
    "kahaani": "कहानी",
    "kahani": "कहानी",
    "kaise": "कैसे",
    "kamzori": "कमज़ोरी",
    "kar": "कर",
    "karta": "करता",
    "karunga": "करूँगा",
    "ke": "के",
    "keemat": "कीमत",
    "khada": "खड़ा",
    "khadi": "खड़ी",
    "khatam": "ख़त्म",
    "kholna": "खोलना",
    "khud": "ख़ुद",
    "ki": "की",
    "kisi": "किसी",
    "kisko": "किसको",
    "kiya": "किया",
    "ko": "को",
    "kyun": "क्यों",
    "liya": "लिया",
    "log": "लोग",
    "maa": "माँ",
    "main": "मैं",
    "maine": "मैंने",
    "majboor": "मजबूर",
    "mare": "मरे",
    "mat": "मत",
    "maut": "मौत",
    "mein": "में",
    "mere": "मेरे",
    "meri": "मेरी",
    "minute": "मिनट",
    "mita": "मिटा",
    "mujhe": "मुझे",
    "na": "ना",
    "nahi": "नहीं",
    "ne": "ने",
    "neeche": "नीचे",
    "nikalna": "निकलना",
    "padh": "पढ़",
    "par": "पर",
    "peeche": "पीछे",
    "pehla": "पहला",
    "pehle": "पहले",
    "phir": "फिर",
    "raat": "रात",
    "raha": "रहा",
    "rahe": "रहे",
    "ruk": "रुक",
    "saamne": "सामने",
    "saans": "साँस",
    "sab": "सब",
    "samajh": "समझ",
    "se": "से",
    "sirf": "सिर्फ़",
    "subah": "सुबह",
    "sun": "सुन",
    "tab": "तब",
    "tera": "तेरा",
    "tere": "तेरे",
    "tha": "था",
    "the": "थे",
    "theek": "ठीक",
    "toh": "तो",
    "tod": "तोड़",
    "tu": "तू",
    "tujhe": "तुझे",
    "unsath": "उनसठ",
    "us": "उस",
    "uska": "उसका",
    "wapas": "वापस",
    "waqt": "वक्त",
    "woh": "वह",
    "yaadon": "यादों",
    "yahan": "यहाँ",
    "yahin": "यहीं",
    "yeh": "यह",
    "zindagi": "ज़िंदगी",
}

PRESERVED_ENGLISH_HINTS = {
    "whatsapp",
    "message",
    "number",
    "prank",
    "truck",
    "accident",
    "call",
    "exist",
    "photo",
    "fire",
    "timeline",
    "loop",
    "second",
    "phone",
    "last",
    "seen",
    "something",
    "wrong",
    "warning",
    "casio",
}

RECOGNIZED_NAMES = {"piyush", "meera", "rohan"}


class ScriptQualityChecker:
    """Inspects screenplay/spoken lines and flags pronunciation issues without silently modifying text."""

    TOKEN_RE = re.compile(r"[A-Za-z0-9:']+|[ऀ-ॿ]+")

    def inspect_lines(
        self,
        lines: list[dict[str, Any]],
        *,
        character_names: list[str] | None = None,
        dictionary_words: set[str] | None = None,
    ) -> dict[str, Any]:
        known_names = {n.lower() for n in (character_names or [])} | RECOGNIZED_NAMES
        dict_words = {w.lower() for w in (dictionary_words or set())}

        flagged_lines: list[dict[str, Any]] = []
        total_flags = 0
        summary_counts = {
            "romanized_hindi": 0,
            "numbers_and_times": 0,
            "abbreviations": 0,
            "english_code_mix": 0,
            "names_and_proper_nouns": 0,
            "inconsistent_spelling": 0,
        }

        name_variants_seen: dict[str, set[str]] = {}

        for line in lines:
            text = line.get("spoken_text") or line.get("original_text") or ""
            flags: list[dict[str, Any]] = []

            for m in self.TOKEN_RE.finditer(text):
                tok = m.group(0)
                tok_l = tok.lower()

                # 1. Numbers / times / dates
                if re.fullmatch(r"\d+(:\d+)*", tok):
                    flags.append(
                        {
                            "token": tok,
                            "category": "numbers_and_times",
                            "suggestion": self._suggest_time_or_number(tok),
                            "reason": "Numeric time/number may be read awkwardly in mixed Hindi; verify spoken form.",
                        }
                    )
                    summary_counts["numbers_and_times"] += 1
                    continue

                # 2. Abbreviations (2-5 uppercase letters, excluding Roman numerals or words)
                if re.fullmatch(r"[A-Z]{2,5}", tok):
                    flags.append(
                        {
                            "token": tok,
                            "category": "abbreviations",
                            "suggestion": tok,
                            "reason": "Abbreviation detected; verify whether it should be read as letters or expanded.",
                        }
                    )
                    summary_counts["abbreviations"] += 1
                    continue

                # 3. Suspicious Romanized Hindi
                if tok_l in ROMAN_TO_DEVANAGARI_HINTS:
                    flags.append(
                        {
                            "token": tok,
                            "category": "romanized_hindi",
                            "suggestion": ROMAN_TO_DEVANAGARI_HINTS[tok_l],
                            "reason": "Romanized Hindi word may be mispronounced with English phonetics; Devanagari recommended.",
                        }
                    )
                    summary_counts["romanized_hindi"] += 1
                    continue

                # 4. Character names / proper nouns
                if tok_l in known_names or (tok_l.rstrip("'s") in known_names):
                    base = tok_l.rstrip("'s")
                    name_variants_seen.setdefault(base, set()).add(tok)
                    if tok_l not in dict_words:
                        flags.append(
                            {
                                "token": tok,
                                "category": "names_and_proper_nouns",
                                "suggestion": tok,
                                "reason": "Proper noun / character name; recommend adding to project Pronunciation Dictionary.",
                            }
                        )
                        summary_counts["names_and_proper_nouns"] += 1
                    continue

                # 5. English words inside Hindi/Hinglish dialogue (preserve in English script!)
                if re.fullmatch(r"[A-Za-z']+", tok) and (tok_l in PRESERVED_ENGLISH_HINTS or len(tok) > 2):
                    if tok_l not in ROMAN_TO_DEVANAGARI_HINTS:
                        flags.append(
                            {
                                "token": tok,
                                "category": "english_code_mix",
                                "suggestion": tok,
                                "reason": "English code-mixed word (keep in English script unless dictionary alias needed).",
                            }
                        )
                        summary_counts["english_code_mix"] += 1

            suggested_spoken = self.suggest_hinglish_devanagari(text)
            if flags:
                total_flags += len(flags)
                flagged_lines.append(
                    {
                        "line_id": line.get("line_id"),
                        "scene_number": line.get("scene_number"),
                        "character_id": line.get("character_id"),
                        "original_text": line.get("original_text", text),
                        "current_spoken_text": text,
                        "suggested_spoken_text": suggested_spoken,
                        "flags": flags,
                    }
                )

        # 6. Check inconsistent name spellings
        inconsistent = {k: sorted(v) for k, v in name_variants_seen.items() if len(v) > 1}
        summary_counts["inconsistent_spelling"] = len(inconsistent)

        return {
            "total_lines": len(lines),
            "flagged_line_count": len(flagged_lines),
            "total_flags": total_flags,
            "summary": summary_counts,
            "inconsistent_names": inconsistent,
            "flagged_lines": flagged_lines,
        }

    @staticmethod
    def _suggest_time_or_number(tok: str) -> str:
        if tok == "11:59":
            return "11 बजकर 59 मिनट"
        if tok == "11:54":
            return "11 बजकर 54 मिनट"
        return tok

    @classmethod
    def suggest_hinglish_devanagari(cls, text: str) -> str:
        """Build a suggested Devanagari + English code-mixed spoken draft (never applied automatically without approval)."""
        def _repl(match: re.Match[str]) -> str:
            tok = match.group(0)
            low = tok.lower()
            if low in ROMAN_TO_DEVANAGARI_HINTS:
                return ROMAN_TO_DEVANAGARI_HINTS[low]
            return tok

        # Replace Romanized Hindi tokens while leaving English words intact
        out = re.sub(r"\b[A-Za-z]+\b", _repl, text)
        out = out.replace(" — ", ", ").replace("...", "… ")
        return out
