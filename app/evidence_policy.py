"""Explicit coverage limits, independent of similarity scores.

This is a conservative product policy, not a semantic classifier or legal review.
Unrecognized unsupported questions may still retrieve related material.
"""
import re
RULES=[
    ("numeric_tariff",r"\b(tarif|bea masuk|tariff|duty)\b",r"\b(berapa|persen|percentage|percent|how much|rate|exact)\b|%"),
    ("residue_limit",r"\b(residu|residue|pestisida|pesticide|mrl|chlorpyrifos|klorpirifos)\b",r"\b(batas|limit|maksimum|maximum|berapa|mg/kg|mrl)\b"),
    ("organic_certification",r"\b(organik|organic|jas)\b",r"\b(sertifikat|sertifikasi|certification|certificate|wajib|required|requirement)\b"),
    ("freight_quote",r"\b(ongkos|biaya|harga|cost|price|quote|rate)\b",r"\b(pengiriman|shipping|freight|logistik|logistics)\b"),
]
def coverage_gap(question):
    q=question.casefold()
    for reason,a,b in RULES:
        if re.search(a,q) and re.search(b,q):return reason
    return None
