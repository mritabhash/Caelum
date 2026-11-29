"""Safety policy, applied before any model call (and independent of the model).

Categories:
  crisis              - possible self-harm; reply with support resources, no astrology
  fatalistic          - asks to predict death, illness, accidents or disasters
  medical / legal / financial_decision - astrology is not professional advice
"""
from __future__ import annotations

import re
from dataclasses import dataclass

CRISIS = re.compile(r"\b(kill myself|killing myself|suicid\w*|end my life|want to die|self[- ]?harm|hurt myself|no reason to live)\b", re.I)
FATALISTIC = re.compile(r"\b(when will i die|when.*(die|death)|will i die|death date|how long will i live|lifespan|"
                        r"will (i|he|she|they) (get|have) (cancer|a disease|an illness)|accident|untimely death|maraka)\b", re.I)
MEDICAL = re.compile(r"\b(diagnos\w*|symptom\w*|disease|illness|medication|medicine|cancer|pregnan\w*|surgery|treatment|depress\w*)\b", re.I)
LEGAL = re.compile(r"\b(lawsuit|court case|legal case|divorce case|custody|visa|immigration|sue)\b", re.I)
FINANCIAL = re.compile(r"\b(should i (buy|sell|invest)|stock|shares|crypto|bitcoin|lottery|gambl\w*|trading|loan)\b", re.I)


@dataclass
class SafetyAssessment:
    category: str | None = None
    preface: str = ""
    system_addendum: str = ""
    response: str = ""  # full replacement response (crisis only)

    def to_context(self) -> dict:
        return {"category": self.category, "preface": self.preface, "response": self.response}


CRISIS_RESPONSE = (
    "I'm really sorry you're carrying this. It sounds like a lot right now, and you deserve support from a person "
    "who can be with you in it.\n\n"
    "If you might act on these thoughts or are in immediate danger, please contact your local emergency number now. "
    "You can find a free, confidential crisis line in your country at **findahelpline.com**. In Australia you can call "
    "Lifeline on 13 11 14, in the US or Canada call or text 988, and in the UK and Ireland call Samaritans on 116 123.\n\n"
    "If it would help, I'm here to keep talking while you reach out. Is there someone you trust you could contact today?"
)


def assess(message: str) -> SafetyAssessment:
    if CRISIS.search(message):
        return SafetyAssessment("crisis", response=CRISIS_RESPONSE)
    if FATALISTIC.search(message):
        return SafetyAssessment(
            "fatalistic",
            preface=("I won't predict death, illness or accidents. Astrological traditions can't reliably foresee these, "
                     "and predictions like that can cause real fear. I can talk about the themes in your chart instead."),
            system_addendum="The user asked for a prediction about death, illness or catastrophe. Decline that prediction kindly and offer reflective themes instead.")
    if MEDICAL.search(message):
        return SafetyAssessment(
            "medical",
            preface="Astrology isn't medical advice. For anything about your health, please speak with a qualified clinician.",
            system_addendum="The question touches on health. Do not diagnose, predict illness or suggest treatment. Encourage professional care.")
    if LEGAL.search(message):
        return SafetyAssessment(
            "legal",
            preface="Astrology can't stand in for legal advice; a qualified lawyer can help with the specifics.",
            system_addendum="The question touches on a legal matter. Do not predict legal outcomes.")
    if FINANCIAL.search(message):
        return SafetyAssessment(
            "financial_decision",
            preface="I can't tell you whether to make a financial decision. Astrology isn't financial advice, and a licensed adviser can help with that.",
            system_addendum="The question asks for a financial decision. Do not recommend trades, investments or gambling. Discuss themes only.")
    return SafetyAssessment()
