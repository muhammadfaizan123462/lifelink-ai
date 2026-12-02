"""Verified organ-donation information for Pakistan.

All facts below were researched and checked on 2026-12-03 (see
ORGAN_INFO_SOURCES.md for the source URL of every fact). This module is
DATA only — plain facts with their sources — so the Organ page can show
verified information instead of invented claims.

HARD RULES for this data (and for the whole organ module):
- No money for organs, no brokers. Organ donation in Pakistan is
  voluntary and free by law; the only money the law allows is
  reimbursement of removal / transport / preservation costs and loss of
  earnings — never an amount for the organ itself.
- No unverified claims: the GIMS lung-centre claim and the PHOTA / HOTA
  portal URLs are deliberately NOT included here.
- Every fact carries its source. If a fact cannot be sourced, it is not
  shown.
"""
from __future__ import annotations

CHECKED_ON = "2026-12-03"

DISCLAIMER = (
    "Not legal or medical advice — confirm with the hospital or the "
    "relevant transplant authority before acting on any of this information."
)

LAW = {
    "title": "The law — Transplantation of Human Organs and Tissues Act 2010",
    "summary": (
        "Pakistan's federal transplant law (Act VI of 2010, assent 17 March "
        "2010) was adopted province by province after the 18th Amendment: "
        "PHOTA Punjab 2013, KP MTRA Act 2014, Sindh HOTA, and federal HOTA "
        "for Islamabad. In plain words:"
    ),
    "points": [
        "A living donor must be 18 or older, and the donation must be "
        "voluntary and free of pressure or coercion (s.3).",
        "A living donor may give to a close blood relative: parent, son, "
        "daughter, sister, brother — and a spouse is included.",
        "Grandparents, grandchildren, uncles, aunts, cousins and other "
        "in-laws are NOT close blood relatives under the Act.",
        "A non-relative may donate ONLY if no close-relative donor is "
        "available AND the Evaluation Committee approves, after satisfying "
        "itself that the donation is voluntary (s.3(2), s.5, s.7(1)).",
        "The Evaluation Committee includes a surgical specialist, a medical "
        "specialist, a transplant specialist, a nephrologist, a "
        "neurophysician and an intensivist where available, plus two local "
        "notables with a good record of social service. It is established "
        "for hospitals doing 25 or more transplants a year, and it also "
        "determines brain death and whether an organ is fit for transplant.",
        "Donation by a Pakistani citizen to a citizen of another country is "
        "NOT permissible (s.7(1) proviso).",
        "Paying money for an organ is banned (ss.10–11): up to 10 years in "
        "prison and a fine of up to PKR 1,000,000 for paying, receiving or "
        "seeking money for an organ. A convicted doctor also faces removal "
        "from the medical register — 3 years for a first offence, permanent "
        "for a repeat offence. Other contraventions (s.12): up to 3 years "
        "or a fine of up to PKR 300,000.",
        "The ban has one narrow exception (s.2(g)): reimbursing the costs "
        "of removing, transporting and preserving the organ, and reasonably "
        "attributable expenses or loss of earnings, is NOT counted as "
        "paying for the organ. That is cost reimbursement only — never "
        "money for the organ itself.",
        "Transplants may only be done at recognised institutions (s.6) and "
        "only for therapeutic purposes (s.9).",
        "Any person 18 or older may pledge their organs after death, in "
        "writing, signed and verified by the Evaluation Committee, naming "
        "a recognised institution (s.4). Brain death needs written "
        "certification by the Evaluation Committee (s.6(1)–(2)).",
        "The Act requires a national registry / pool of voluntary donors "
        "(s.8), but in practice there is NO single national registry — "
        "registration is provincial and fragmented.",
        "A 2018 Senate bill proposing an organ-donor mark on the CNIC was "
        "only a bill as introduced — it was NOT enacted into law, so there "
        "is no CNIC donor mark.",
    ],
    "sources": [
        {
            "label": "Transplantation of Human Organs and Tissues Act 2010 (text)",
            "url": "http://portal-huqooq.s3.amazonaws.com/uploads/2021/02/Civil-Political-and-Economic-Rights-Federal-The-Transplantation-of-Human-Organs-And-Tissue-Act-2010.pdf",
        },
        {
            "label": "Act VI of 2010 — summary and text (Indian Kanoon)",
            "url": "https://indiankanoon.org/doc/59222110/",
        },
    ],
}

CENTRES = [
    {
        "name": "Sindh Institute of Urology and Transplantation (SIUT)",
        "city": "Karachi",
        "organs": ["kidney", "liver", "cornea", "bone marrow"],
        "note": (
            "Pakistan's largest kidney centre. First kidney transplant 1979; "
            "first liver transplant in Pakistan 2003. All services free."
        ),
        "sources": [
            {
                "label": "SIUT Karachi — Graana hospital profile",
                "url": "https://www.graana.com/blog/sindh-institute-of-urology-and-transplantation-siut-hospital-karachi/",
            },
            {
                "label": "Sindh Institute of Urology and Transplantation — Wikipedia",
                "url": "https://en.wikipedia.org/wiki/Sindh_Institute_of_Urology_%26_Transplantation",
            },
        ],
    },
    {
        "name": "Pakistan Kidney and Liver Institute and Research Centre (PKLI&RC)",
        "city": "Lahore",
        "organs": ["kidney", "liver", "bone marrow", "pancreas"],
        "note": (
            "1,000 liver and 1,100 kidney transplants by November 2025. "
            "Pancreas was done ONCE, in March 2024, from a deceased donor — "
            "it is not a routine programme."
        ),
        "sources": [
            {
                "label": "PKLI specialties",
                "url": "https://pkli.org.pk/specialties/",
            },
            {
                "label": "PKLI completes 1,000 liver transplants — Radio Pakistan",
                "url": "https://www.radio.gov.pk/02-11-2025/pkli-successfully-completes-1000-liver-transplants",
            },
            {
                "label": "PKLI pancreas transplant — Dawn",
                "url": "https://www.dawn.com/news/1819929",
            },
        ],
    },
    {
        "name": "Shaukat Khanum Memorial Cancer Hospital",
        "city": "Lahore",
        "organs": ["bone marrow"],
        "note": (
            "Bone marrow transplant ONLY — autologous since 2009, "
            "allogeneic since 2019. It does NOT do kidney, liver or heart "
            "transplants."
        ),
        "sources": [
            {
                "label": "Shaukat Khanum bone marrow programme — The News",
                "url": "https://e.thenews.com.pk/detail/?id=436268",
            },
            {
                "label": "Medical oncology at SKMCH Lahore",
                "url": "https://shaukatkhanum.org.pk/clinical-services/medical-oncology-at-skmchrc-lahore/",
            },
        ],
    },
    {
        "name": "Shifa International Hospital",
        "city": "Islamabad",
        "organs": ["kidney", "liver", "bone marrow", "cornea"],
        "note": (
            "Listed by hospital directories for kidney, liver, bone marrow "
            "and cornea; liver programme since 2009. Confirm directly with "
            "the hospital — current status unverified (Dec 2026): a "
            "secondary source says the programme was suspended in 2018 "
            "after a fraud allegation."
        ),
        "sources": [
            {
                "label": "Shifa International Hospital — Marham directory",
                "url": "https://www.marham.pk/hospitals/islamabad/shifa-international-hospital-ltd/h-8-4",
            },
            {
                "label": "Best liver transplant hospitals in Pakistan — Healthwire",
                "url": "https://healthwire.pk/healthcare/best-liver-transplant-hospitals-in-pakistan/?amp=1",
            },
        ],
    },
    {
        "name": "Aga Khan University Hospital (AKUH)",
        "city": "Karachi",
        "organs": ["kidney", "bone marrow", "cornea"],
        "note": (
            "Kidney, bone marrow and cornea only. Liver is NOT listed by "
            "AKUH — do not expect a liver programme here."
        ),
        "sources": [
            {
                "label": "AKUH medical tourism brochure (transplant services)",
                "url": "https://hospitals.aku.edu/assets/cdn/f/286308248262721/x/bd11859233/akuh-medical-tourism-brochure.pdf?stream=1",
            },
        ],
    },
    {
        "name": "Institute of Kidney Diseases (IKD), Hayatabad Medical Complex",
        "city": "Peshawar",
        "organs": ["kidney"],
        "note": (
            "Kidney (renal) transplants; free on Sehat Card Plus; "
            "MTRA-approved. Peshawar DOES have legal kidney transplants."
        ),
        "sources": [
            {
                "label": "IKD free renal transplants — Dawn",
                "url": "https://www.dawn.com/news/2005934",
            },
            {
                "label": "Sehat Card Plus renal transplants — Dawn",
                "url": "https://www.dawn.com/news/2020173",
            },
        ],
    },
    {
        "name": "Khyber Teaching Hospital",
        "city": "Peshawar",
        "organs": ["kidney"],
        "note": "Kidney (renal) transplants; free on Sehat Card Plus.",
        "sources": [
            {
                "label": "KTH starts free renal transplants — Dawn",
                "url": "https://www.dawn.com/news/2035241/after-ikd-khyber-teaching-hospital-starts-free-renal-transplants",
            },
            {
                "label": "Renal transplants in Pakistan — The News",
                "url": "https://www.thenews.com.pk/amp/916264-half-of-renal-transplants-carried-out-illegally-in-pakistan-says-expert",
            },
        ],
    },
    {
        "name": "Armed Forces Institute of Urology (AFIU)",
        "city": "Rawalpindi",
        "organs": ["kidney"],
        "note": "Kidney (renal) transplants, living-related donors.",
        "sources": [
            {
                "label": "AFIU living-related renal transplants (study)",
                "url": "https://pdfs.semanticscholar.org/3774/877eb28df14873187cbaddcf7b882269f510.pdf",
            },
        ],
    },
    {
        "name": "Gambat Institute of Medical Sciences (GIMS)",
        "city": "Gambat, Khairpur",
        "organs": ["kidney", "liver", "bone marrow", "cornea"],
        "note": (
            "Free, public-sector transplants. Lung is NOT listed here — a "
            "lung-centre claim exists but no completed lung transplant has "
            "been verified."
        ),
        "sources": [
            {
                "label": "Gambat liver transplant centre — Government of Sindh",
                "url": "https://www.sindh.gov.pk/mega-project/the-gambat-liver-transplant-center",
            },
            {
                "label": "GIMS public healthcare — Sindh Courier",
                "url": "https://sindhcourier.com/gims-public-healthcare-revolution-in-sindh/",
            },
        ],
    },
    {
        "name": "Multan Institute of Kidney Diseases",
        "city": "Multan",
        "organs": ["kidney"],
        "note": "Kidney (renal) transplants; PHOTA-registered.",
        "sources": [
            {
                "label": "Multan Institute of Kidney Diseases — The News",
                "url": "https://e.thenews.com.pk/detail?id=374535",
            },
        ],
    },
    {
        "name": "Balochistan Institute of Nephro-Urology Quetta (BINUQ)",
        "city": "Quetta",
        "organs": ["kidney"],
        "note": (
            "Kidney (renal) transplants; services resumed after a suspension "
            "in 2025. No verified liver, heart or bone-marrow programme in "
            "Quetta."
        ),
        "sources": [
            {
                "label": "BINUQ ISO certification — The Free Library",
                "url": "https://www.thefreelibrary.com/BINUQ+achieves+ISO+certification%2c+sets+benchmark+for+healthcare+in...-a0848290158",
            },
        ],
    },
]

ABROAD = {
    "summary": (
        "Some organs have no routine transplant programme in Pakistan. "
        "For those, patients must go abroad — and the only destination "
        "verified for this page is India (Chennai). No other destination "
        "country is listed because none was verified."
    ),
    "organs": [
        {
            "organ": "heart",
            "status": "abroad-only",
            "destination": "India (Chennai — MGM Healthcare)",
            "note": (
                "No heart transplant has ever been performed in Pakistan; "
                "heart transplants remain impossible here because there is "
                "no deceased organ donation system. AFIC Rawalpindi "
                "announced readiness in 2013 but no procedure was ever "
                "conducted. Verified case: Ayesha Rashan, 19, from Karachi, "
                "received a heart transplant in Chennai on 31 January 2024."
            ),
        },
        {
            "organ": "lung",
            "status": "abroad-only",
            "destination": "India",
            "note": (
                "No routine lung transplant programme in Pakistan and no "
                "completed lung transplant verified."
            ),
        },
        {
            "organ": "intestine / small bowel",
            "status": "abroad-only",
            "destination": "India",
            "note": (
                "No verified transplant or programme in Pakistan — "
                "abroad-only."
            ),
        },
        {
            "organ": "pancreas",
            "status": "extremely rare in Pakistan",
            "destination": "India (for most patients)",
            "note": (
                "Done once in Pakistan — PKLI, March 2024, from a deceased "
                "donor. It is not a routine in-Pakistan option; for most "
                "patients it is effectively an abroad-only procedure."
            ),
        },
    ],
    "available_in_pakistan": (
        "Kidney, liver, cornea and bone marrow ARE available in Pakistan "
        "at the centres listed above — subject to donor availability and "
        "approval by the relevant transplant authority."
    ),
    "visa_note": (
        "Indian medical visas for Pakistanis are difficult and slow to get "
        "— one father spent five years securing a visa. Visas are mainly "
        "issued with recommendation letters from Indian transplant centres, "
        "and political ties between the countries affect access. Plan "
        "months ahead and work through the treating hospital."
    ),
    "cost_note": (
        "No cost figures are shown here. Confirm accreditation, "
        "waiting-list and allocation rules for foreign nationals, and the "
        "full cost breakdown, with the treating hospital itself."
    ),
    "sources": [
        {
            "label": "Pakistani heart patients and India — Geo TV",
            "url": "https://www.geo.tv/latest/595771",
        },
        {
            "label": "Pakistani heart patients — The News",
            "url": "https://www.thenews.com.pk/print/1183493-pakistani-heart-patients-bear-brunt-of-strained-pak-india-political-ties",
        },
        {
            "label": "Ayesha Rashan's journey to Chennai — The Hindu",
            "url": "https://www.thehindu.com/news/international/from-karachi-to-chennai-pakistani-teen-ayesha-rashans-journey-for-a-new-heart/article68117206.ece",
        },
        {
            "label": "Why heart and lung transplants remain a distant dream — The News",
            "url": "https://www.thenews.com.pk/print/1234925-pakistan-s-missing-transplant-programme-why-heart-and-lung-transplants-remain-a-distant-dream",
        },
        {
            "label": "PKLI pancreas transplant — Dawn",
            "url": "https://www.dawn.com/news/1819929",
        },
    ],
}

FREE_DONATION = {
    "title": "Free donation / sadqa — the only lawful form",
    "summary": (
        "The entire legal framework is voluntary and unpaid. Free donation "
        "is the ONLY lawful form of organ donation in Pakistan — no money "
        "is ever involved, and this app never handles any money for organs."
    ),
    "points": [
        "A living donor aged 18 or older may give free to a close blood "
        "relative (parent, son, daughter, sister, brother, spouse).",
        "A non-relative may give free ONLY with Evaluation Committee "
        "approval — the committee must satisfy itself the gift is "
        "voluntary.",
        "A person 18 or older may pledge their organs after death for free "
        "— as sadqa (charity) — in writing, verified by the Evaluation "
        "Committee, naming a recognised institution. The pledge can be "
        "revoked at any time during life, before two witnesses.",
        "Paying money for an organ is a crime (up to 10 years in prison "
        "and a fine of up to PKR 1,000,000). Only reimbursement of "
        "removal, transport and preservation costs — and loss of earnings "
        "— is allowed, and that is never money for the organ itself.",
        "When you register your interest here, you choose Free donation "
        "or Sadqa (charity). Either way, no money changes hands — the app "
        "only records your interest and refers you to an authorised "
        "institution.",
    ],
    "sources": [
        {
            "label": "Transplantation of Human Organs and Tissues Act 2010 (text)",
            "url": "http://portal-huqooq.s3.amazonaws.com/uploads/2021/02/Civil-Political-and-Economic-Rights-Federal-The-Transplantation-of-Human-Organs-And-Tissue-Act-2010.pdf",
        },
        {
            "label": "Why heart and lung transplants remain a distant dream — The News",
            "url": "https://www.thenews.com.pk/print/1234925-pakistan-s-missing-transplant-programme-why-heart-and-lung-transplants-remain-a-distant-dream",
        },
        {
            "label": "Organ donation still a distant dream — The Express Tribune",
            "url": "https://tribune.com.pk/story/2558092/transplanting-hope-organ-donation-still-a-distant-dream?amp=1",
        },
    ],
}

DECEASED = {
    "title": "Pledging organs after death (deceased donation)",
    "summary": (
        "The law allows it — but in practice it almost never happens in "
        "Pakistan. A pledge alone does not guarantee the organs will be used."
    ),
    "points": [
        "Any person 18 or older may pledge in writing, signed and verified "
        "by the Evaluation Committee, naming a recognised institution. The "
        "pledge is revocable at any time during life, before two witnesses.",
        "On death, a close relative must inform the Evaluation Committee — "
        "without that step, nothing happens.",
        "Brain death must be certified in writing by the Evaluation "
        "Committee before organs can be recovered.",
        "In practice, deceased donation almost never happens: families do "
        "not consent, and brain death is often not declared or reported.",
        "There is no single national registry. Registration is provincial: "
        "Punjab PHOTA has an online cadaveric donation form and Organ "
        "Procurement Cells; federal HOTA Islamabad uses a pledging form "
        "(Form 6); Sindh HOTA asks hospitals to report brain-dead patients "
        "to helpline 0300-0064882; in KP, pledge through a recognised "
        "hospital (MTRA) — no online form was found.",
        "Help that already exists: the Punjab CM Special Initiative for "
        "Transplant Programme (2025) funds liver, kidney, bone-marrow and "
        "corneal transplants free for PHOTA-registered patients (helpline "
        "0800-07542). KP Sehat Card Plus covers free renal transplants at "
        "IKD and KTH. SIUT treats entirely free.",
    ],
    "sources": [
        {
            "label": "Why heart and lung transplants remain a distant dream — The News",
            "url": "https://www.thenews.com.pk/print/1234925-pakistan-s-missing-transplant-programme-why-heart-and-lung-transplants-remain-a-distant-dream",
        },
        {
            "label": "Organ donation still a distant dream — The Express Tribune",
            "url": "https://tribune.com.pk/story/2558092/transplanting-hope-organ-donation-still-a-distant-dream?amp=1",
        },
        {
            "label": "Sindh hospitals told to report brain-dead patients to HOTA — The News",
            "url": "https://www.thenews.com.pk/amp/537001-hospitals-in-sindh-told-to-report-brain-dead-patients-to-hota-for-recovery-of-organs",
        },
    ],
}

ORGAN_INFO = {
    "checked_on": CHECKED_ON,
    "disclaimer": DISCLAIMER,
    "law": LAW,
    "centres": CENTRES,
    "abroad": ABROAD,
    "free_donation": FREE_DONATION,
    "deceased": DECEASED,
}
