"""Create static bilingual quiz pages from the reviewed JSON sources."""
from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "scripts/quizzes"
LOCALES = {
    "en": dict(switcher="Switch language", score="Live score", mode="Learning Mode",
               toggle="Switch learning and test modes", references="Primary source",
               options="Quiz settings", controls="Answer reveal controls",
               explain="Show explanation immediately", reveal="Show all answers",
               results="Show Answers & Score", theme="Light", home="Home",
               kind="Multiple Choice", explanation="Explanation"),
    "ja": dict(switcher="言語切替", score="現在の得点", mode="学習モード",
               toggle="学習モードとテストモードを切り替える", references="一次資料",
               options="クイズの設定", controls="解答の表示設定", explain="回答直後に解説を表示",
               reveal="すべての解答を表示", results="解答とスコアを表示", theme="ライト",
               home="ホーム", kind="単一選択", explanation="解説"),
}


def text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected nonempty quiz text")
    return html.escape(value, quote=True)


def filename(rfc, lang):
    return f"quiz_rfc{rfc}{'_ja' if lang == 'ja' else ''}.html"


def article(q, number, lang):
    i = f"Q{number}"
    answer, level, section = q["answer"], q["level"], q["section"]
    if level not in ("L1", "L2", "L3", "L4") or not re.fullmatch(r"[a-f](?:,[a-f])*", answer):
        raise ValueError(f"{i}: invalid answer or level")
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*(?:, [0-9]+(?:\.[0-9]+)*)*", section):
        raise ValueError(f"{i}: invalid section")
    x = q[lang]
    choices, reasons = x["choices"], x["reasons"]
    n = len(choices)
    if not 3 <= n <= 6 or len(set(choices)) != n or len(reasons) != n:
        raise ValueError(f"{i}: need three to six distinct choices with reasons")
    if len(q["en"]["choices"]) != len(q["ja"]["choices"]):
        raise ValueError(f"{i}: bilingual choice counts differ")
    answers = answer.split(",")
    if answers != sorted(set(answers)) or not set(answers) < set("abcdef"[:n]):
        raise ValueError(f"{i}: expected a sorted, nonempty proper subset of choices")
    multi = len(answers) > 1
    input_type, kind = ("checkbox", "ms") if multi else ("radio", "mc")
    if any(choice.rstrip().endswith((".", "。")) for choice in choices):
        raise ValueError(f"{i}: sentence punctuation on a choice")
    if lang == "ja" and re.search("[。、]", json.dumps(x, ensure_ascii=False)):
        raise ValueError(f"{i}: Japanese RFC punctuation")
    labels, rationale = [], []
    for letter, choice, reason in zip("abcdef", choices, reasons):
        labels.append(f'            <label class="choice"><input type="{input_type}" name="{i}" '
                      f'value="{letter}"> {letter.upper()}. {text(choice)}</label>')
        mark = ("Correct. " if lang == "en" else "正解. ") if letter in answers else ""
        rationale.append(f"{letter.upper()}: {mark}{text(reason)}")
    locale = LOCALES[lang]
    label = ("Select all that apply" if lang == "en" else "複数選択") if multi else locale["kind"]
    reference = ("Sections " if "," in section else "Section ") + section
    summary = f'{text(x["lesson"])} ({reference})' if "lesson" in x else reference
    return "\n".join([
        f'      <article class="q card" data-id="{i}" data-type="{kind}" data-answer="{answer}" '
        f'data-difficulty="{level}" data-hint="{text(x["hint"])}">',
        f'        <header><h4>{i}: {text(x["stem"])}</h4><span class="type">{label}</span></header>',
        '        <div class="body">',
        f'          <p class="question-premise">{text(x["premise"])}</p>',
        '          <fieldset class="choices">', *labels,
        f'          </fieldset><div class="explain">**{locale["explanation"]}**',
        summary,
        "", *rationale,
        '          </div>', '        </div>', '      </article>',
    ])


def render(doc, lang):
    rfc, version = doc["rfc"], doc["progress_version"]
    if type(rfc) is not int or not 0 < rfc <= 99999 or type(version) is not int or version < 1:
        raise ValueError("Expected a positive RFC number and progress version")
    if not doc["questions"]:
        raise ValueError("Empty quiz")
    config = dict(SKILL_NAME=f"RFC {rfc}", SKILL_SUBTITLE=doc[lang]["subtitle"],
                  LEARNING_MODE_DEFAULT=True, PROGRESS_VERSION=version,
                  BRAND_NAME="ToppyMicroServices", BRAND_LOGO="og-brand-clean.min.png",
                  BRAND_URL="../index.html")
    encoded = json.dumps(config, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    links = []
    for code, label in [("en", "English"), ("ja", "日本語")]:
        active = ' class="active" aria-current="page"' if code == lang else ""
        links.append(f'<a{active} aria-label="{label}" data-lang="{code}" '
                     f'href="{filename(rfc, code)}">{code.upper()}</a>')
    context = {k: text(v) for k, v in LOCALES[lang].items()}
    related = []
    for number in doc.get("related", []):
        if type(number) is not int or not 0 < number <= 99999 or number == rfc:
            raise ValueError("Invalid related RFC")
        related.append(f'<li><a href="https://www.rfc-editor.org/rfc/rfc{number}" '
                       f'target="_blank" rel="noopener noreferrer">RFC {number}</a></li>')
    context["related"] = "".join(related)
    context.update(lang=lang, title=f"RFC {rfc} Quiz ({lang.upper()})", rfc=rfc,
                   filename=filename(rfc, lang), languages="".join(links), settings=encoded,
                   description=text(doc[lang]["description"]), subtitle=text(doc[lang]["subtitle"]),
                   articles="\n".join(article(q, i, lang) for i, q in enumerate(doc["questions"], 1)))
    return Template((DATA/"page.html.in").read_text(encoding="utf-8")).substitute(context)


def pages():
    for source in sorted(DATA.glob("rfc*.json")):
        doc = json.loads(source.read_text(encoding="utf-8"))
        if source.stem != f'rfc{doc["rfc"]}':
            raise ValueError(f"Filename and RFC disagree in {source}")
        for lang in LOCALES:
            yield ROOT/"education"/filename(doc["rfc"], lang), render(doc, lang)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail on missing or stale pages")
    args = parser.parse_args()
    generated = list(pages())
    if not generated:
        raise SystemExit("No quiz data files")
    for path, output in generated:
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != output:
                raise SystemExit(f"Run python3 scripts/render_quizzes.py to update {path.name}")
        else:
            path.write_text(output, encoding="utf-8")
    print(f"{len(generated)} quiz pages {'checked' if args.check else 'rendered'}")


if __name__ == "__main__":
    main()
