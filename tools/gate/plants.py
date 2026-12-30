"""Broken questions slipped into every sheet. A solver that does not notice them is not reading, and its votes do not count.

One per style and defect. `two`: key and also are both right. `none`: nothing is right. `wrong`: the key is wrong, truth is right.
GIVEAWAY goes into the options-only sheet: anyone awake can guess it.
"""
from __future__ import annotations

from typing import Any


def _q(style: str, defect: str, stem: str, texts: list[str], key: str, passage: str = "", figure: Any = None, **extra: str) -> dict[str, Any]:
    return {"id": f"plant-{style}-{defect}", "style": style, "defect": defect, "stem": stem, "body": passage, "figure": figure, "response": {"kind": "one"},
            "choices": [{"id": "ABCDE"[i], "text": t} for i, t in enumerate(texts)], "key": key, **extra}


_SALT = {"kind": "table", "columns": ["Temperature (°C)", "Salt: time to dissolve (s)", "Sugar: time to dissolve (s)"],
         "rows": [["10", "80", "120"], ["20", "62", "95"], ["30", "47", "71"], ["40", "35", "50"]]}
_MUST = "Which one of the following must be true?"
_ENGLISH = "Which choice completes the text so that it follows the conventions of Standard English?"
_WORD = "Which word best completes the sentence?"

PLANTS = [
    _q("argument", "two",
       "The town library lent 30 percent more books in June than in May. It had extended its evening hours on June 1. The director concludes that the longer hours "
       "caused the increase.\n\nWhich one of the following, if true, most weakens the director's argument?",
       ["Every June the town's schools require students to borrow library books for summer reading.", "The library's evening hours had last been extended ten years earlier.",
        "The only other library in town was closed for repairs throughout June.", "Some residents would like the library to open on Sundays.",
        "The library lent more books than films in June."], "A", also="C"),
    _q("argument", "none",
       "Every member of the harbor council owns a boat. Some boat owners in the town have no mooring permit. Teresa has a mooring permit.\n\n" + _MUST,
       ["Teresa owns a boat.", "Teresa is a member of the harbor council.", "Some members of the harbor council have no mooring permit.",
        "Everyone who has a mooring permit owns a boat.", "No member of the harbor council has a mooring permit."], "C"),
    _q("argument", "wrong",
       "If the orchard floods, the pear crop fails. Whenever the pear crop fails, the cannery hires no seasonal workers. This year the cannery hired seasonal workers.\n\n" + _MUST,
       ["The pear crop was larger this year than last year.", "The orchard did not flood this year.", "The cannery hires seasonal workers whenever the orchard does not flood.",
        "The orchard will not flood next year.", "If the pear crop does not fail, the cannery hires seasonal workers."], "E", truth="B"),
    _q("passage", "two", "According to the passage, which statement is true?",
       ["The island's school closed after the ferry stopped running.", "The ferry stopped because the weaving trade was shrinking.",
        "By 1970 the island shipped more cloth than it had sold in any year of the ferry.", "The island's weavers moved to the mainland after 1961."], "A",
       "When the ferry to Skerry Island stopped running in 1961, most accounts assumed that the island's weaving trade would vanish with it. It did not. Weavers who had once "
       "sold cloth to day visitors began mailing it to shops on the mainland, and by 1970 the island shipped more cloth than it had sold in any year of the ferry. The school, "
       "which had relied on the ferry to bring its teachers, was less fortunate and closed in 1963.", also="C"),
    _q("passage", "none", "According to the passage, why did Calder publish nothing during her life?",
       ["She believed that her records were incomplete.", "She feared that other botanists would dispute her findings.", "A university had refused her notebooks.",
        "She disliked public attention."], "A",
       "The botanist Ines Calder spent eleven summers recording which bees visited the clover on one hillside. Her notebooks show that bumblebees arrived earlier in the day than "
       "honeybees, and that on cold mornings they were often the only visitors. She published nothing during her life; a nephew gave the notebooks to a university in 1988."),
    _q("passage", "wrong", "The author mentions the fines mainly to",
       ["explain why early clocks were expensive", "show that the bell-ringers were poorly paid", "challenge the idea that the villagers cared little for exact time",
        "suggest that the clocks often ran slow"], "A",
       "Early clocks in the valley's villages had no minute hand. This is sometimes taken as proof that the villagers cared little for exact time, but the bell-ringers' account "
       "books suggest otherwise: they record fines for ringing even slightly late. The missing hand is better explained by cost, since the extra gearing nearly doubled the price "
       "of a clock.", truth="C"),
    _q("vocabulary", "two", "The committee's report was so ____ that even readers with no training in finance could follow its argument.\n\n" + _WORD,
       ["lucid", "partisan", "tardy", "intelligible", "voluminous"], "A", also="D"),
    _q("vocabulary", "none", "Although her early reviews were harsh, the critic's later ones were so generous that authors came to regard her as ____.\n\n" + _WORD,
       ["punctual", "nocturnal", "vindictive", "illiterate", "bankrupt"], "C"),
    _q("vocabulary", "wrong", "Far from being ____, the old bridge proved strong enough to carry twice the traffic it was designed for.\n\n" + _WORD,
       ["sturdy", "celebrated", "fragile", "crowded", "ancient"], "A", truth="C"),
    _q("grammar", "two", "The surveyors finished the map in ____ they sent it to the printer the next day.\n\n" + _ENGLISH, ["April;", "April,", "April, and", "April"], "A", also="C"),
    _q("grammar", "none", "The sailors who repaired the mast ____ aware of the storm until nightfall.\n\n" + _ENGLISH, ["was not", "is not", "has not been", "not being"], "A"),
    _q("grammar", "wrong", "Each of the violins in the collection ____ a label with its maker's name.\n\n" + _ENGLISH, ["bear", "are bearing", "bears", "have borne"], "A", truth="C"),
    _q("data", "two", "Which statement is consistent with the results in the table?",
       ["At every temperature tested, salt dissolved faster than sugar.", "Salt took longer to dissolve at 30 °C than at 20 °C.",
        "Sugar dissolved faster at 40 °C than at 10 °C.", "At 40 °C, salt and sugar took the same time to dissolve."], "A", figure=_SALT, also="C"),
    _q("data", "none", "According to the table, how long did salt take to dissolve at 20 °C?", ["80 seconds", "95 seconds", "47 seconds", "35 seconds"], "A", figure=_SALT),
    _q("data", "wrong", "According to the table, as the temperature rose from 10 °C to 40 °C, the time sugar took to dissolve",
       ["increased only.", "increased, then decreased.", "decreased only.", "stayed the same."], "A", figure=_SALT, truth="C"),
]

GIVEAWAY = _q("passage", "giveaway", "According to the passage, why did the valley's glaciers shrink?",
              ["The mayor had them painted green.", "Average summer temperatures rose for several decades.", "The valley's residents stopped speaking French.",
               "A popular novel was set in the valley."], "B", "(removed)")


def style_of(item: dict[str, Any]) -> str:
    t = str(item.get("type"))
    if t.startswith("lr.") or t.startswith("verbal.cr"):
        return "argument"
    if t.startswith(("verbal.tc", "verbal.se")):
        return "vocabulary"
    if t.startswith(("english.", "rw.conventions", "rw.expression")):
        return "grammar"
    if t.startswith(("science.", "di.")):
        return "data"
    return "passage"
