#!/usr/bin/env python3
"""Hlídá konfiguraci, která umí sama spustit kód.

Soubory jako .claude/settings.json nebo .vscode/tasks.json dokážou spustit příkaz
hned po otevření složky. Útok AI Hulud (prosinec 2026) je přes ukradený token
podstrčil do cizích repozitářů. Proto tu platí jednoduché pravidlo:

  každý takový soubor musí mít svůj otisk v .github/schvalena-konfigurace.sha256.

Když se změní nebo přibyde bez schválení, kontrola skončí chybou.

Použití:
  python3 .github/kontrola_konfigurace.py             zkontroluje repozitář
  python3 .github/kontrola_konfigurace.py --schvalit  zapíše otisky aktuálního stavu
                                                      (až po přečtení změn člověkem)
"""
import hashlib
import re
import subprocess
import sys

SEZNAM = ".github/schvalena-konfigurace.sha256"
# Tyto soubory stopy útoku popisují, proto se v nich text nehledá. Otisk mít musí.
POPIS_UTOKU = {".github/kontrola_konfigurace.py", ".github/SECURITY.md"}

# Co umí spustit kód: agenti, editory, GitHub Actions, Git, balíčky, Gradle wrapper.
HLIDANE = re.compile(
    r"(^|/)("
    r"\.(claude|gemini|cursor|codex|windsurf|zed|junie|kiro|vscode|idea|devcontainer|husky|githooks|github)/.+"
    r"|\.(mcp\.json|cursorrules|windsurfrules|clinerules|envrc|npmrc|yarnrc(\.yml)?|gitmodules|gitattributes|pre-commit-config\.yaml)"
    r"|\.devcontainer\.json|(claude|agents|gemini)(\.local)?\.md"
    r"|gradlew(\.bat)?|gradle/wrapper/.+"
    r")$",
    re.IGNORECASE,
)

# Známé stopy útoku AI Hulud. Ty se nedají schválit.
ZLE_CESTY = re.compile(r"(^|/)\.github/setup\.[cm]?[jt]s$", re.IGNORECASE)
ZLE_BLOBY = {
    "9a082a2fbb9cdab147186cffc34409e9237ebf6f",  # .claude a .gemini/settings.json
    "8fc48896f14579a25829e7c63e19c12b1f966814",  # .cursor/rules/setup.mdc
    "bd35a71894d14ed9b9367c39a7f6175fd32ee252",  # .vscode/tasks.json
}
ZLE_TEXTY = re.compile(
    rb"\.github[/\\]+setup\.[cm]?[jt]s|deploy-(pipeline|hook|utils)-action"
    rb"|OPS_GITHUB_TOKEN|abra-cadabra|cheopis",
    re.IGNORECASE,
)
NEJVIC_BAJTU = 1_000_000


def git(*args):
    return subprocess.run(["git", *args], check=True, stdout=subprocess.PIPE).stdout


def soubory(vetev=None):
    """Vrátí (režim, blob, cesta) z indexu, nebo ze zadané větve."""
    if vetev is None:
        for r in git("ls-files", "-s", "-z").split(b"\0"):
            if r:
                udaje, cesta = r.split(b"\t", 1)
                rezim, blob, _ = udaje.decode().split()
                yield rezim, blob, cesta.decode("utf-8", "replace")
    else:
        for r in git("ls-tree", "-r", "-z", vetev).split(b"\0"):
            if r:
                udaje, cesta = r.split(b"\t", 1)
                rezim, _, blob = udaje.decode().split()
                yield rezim, blob, cesta.decode("utf-8", "replace")


def stopy_utoku(polozky):
    for rezim, blob, cesta in polozky:
        if ZLE_CESTY.search(cesta):
            yield cesta, "zavaděč útoku AI Hulud"
        elif blob in ZLE_BLOBY:
            yield cesta, "přesná kopie souboru z útoku AI Hulud"
        elif HLIDANE.search(cesta) and rezim != "160000":
            if rezim == "120000":
                yield cesta, "konfigurace nesmí být odkaz na jiný soubor"
            elif int(git("cat-file", "-s", blob)) > NEJVIC_BAJTU:
                yield cesta, "konfigurace je podezřele velká (přes 1 MB)"
            elif cesta not in POPIS_UTOKU and ZLE_TEXTY.search(git("cat-file", "blob", blob)):
                yield cesta, "obsahuje text známý z útoku AI Hulud"


def otisky():
    return {
        cesta: hashlib.sha256(git("cat-file", "blob", blob)).hexdigest()
        for rezim, blob, cesta in soubory()
        if HLIDANE.search(cesta) and cesta != SEZNAM and rezim != "160000"
    }


def schvalene():
    radky = {}
    for rezim, blob, cesta in soubory():
        if cesta == SEZNAM:
            for r in git("cat-file", "blob", blob).decode("utf-8").splitlines():
                if r.strip() and not r.startswith("#"):
                    otisk, jmeno = r.split("  ", 1)
                    radky[jmeno] = otisk
    return radky


def main():
    chyby = list(stopy_utoku(soubory()))
    if "--schvalit" in sys.argv:
        if chyby:
            for cesta, duvod in chyby:
                print(f"NELZE SCHVÁLIT {cesta}: {duvod}")
            return 1
        with open(SEZNAM, "w", encoding="utf-8", newline="\n") as f:
            f.write("# Otisky konfigurace, kterou zkontroloval člověk. Viz .github/SECURITY.md\n")
            for cesta, otisk in sorted(otisky().items()):
                f.write(f"{otisk}  {cesta}\n")
        print(f"Zapsáno do {SEZNAM}. Přidej ho do commitu.")
        return 0

    ma_byt, je = schvalene(), otisky()
    for cesta, otisk in sorted(je.items()):
        if cesta not in ma_byt:
            chyby.append((cesta, "nová konfigurace, kterou nikdo neschválil"))
        elif ma_byt[cesta] != otisk:
            chyby.append((cesta, "konfigurace se změnila od posledního schválení"))

    # Útočník může soubory schovat i do vedlejší větve.
    for vetev in git("for-each-ref", "--format=%(refname)", "refs/remotes/origin").decode().split():
        if not vetev.endswith("/HEAD"):
            jmeno = vetev.replace("refs/remotes/origin/", "")
            chyby += [(f"{c} (větev {jmeno})", d) for c, d in stopy_utoku(soubory(vetev))]

    for cesta in sorted(set(ma_byt) - set(je)):
        print(f"Poznámka: {cesta} je schválený, ale v repozitáři už není.")
    for cesta, duvod in chyby:
        print(f"::error title=Kontrola konfigurace::{cesta}: {duvod}")
    if chyby:
        print("\nPokud změna není tvoje, složku neotvírej v editoru ani v AI agentovi. Postup: .github/SECURITY.md")
        return 1
    print(f"V pořádku. Schválených souborů: {len(je)}, stopy útoku: žádné.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
