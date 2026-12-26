# Zabezpečení repozitáře

**Pravidlo: konfigurace, která spouští kód, prochází kontrolou člověka.**

Některé soubory umí spustit příkaz hned po otevření složky v AI agentovi nebo editoru
(`.claude/`, `.gemini/`, `.cursor/`, `.vscode/`, `.mcp.json`), jiné při sestavení
(`.github/`, `gradlew`). Útok AI Hulud je v prosinci 2026 podstrčil do cizích
repozitářů pomocí ukradených tokenů.

## Jak to tu funguje

Kontrola **kontrola-konfigurace** běží při každém nahrání a jednou denně. Zčervená, když:

- přibyde nebo se změní hlídaný soubor bez schválení,
- se v kterékoli větvi objeví známé stopy útoku.

Schválené soubory mají otisk v `schvalena-konfigurace.sha256`.

## Když je změna v pořádku

1. Přečti si, co se v souboru změnilo a jaké příkazy spouští.
2. Přidej změnu přes `git add` a spusť `python3 .github/kontrola_konfigurace.py --schvalit`.
3. Přidej do commitu i změněný seznam otisků.

AI agent smí otisky obnovit, jen když mu konkrétní změnu schválil majitel repozitáře.

## Když změna není tvoje

1. Repozitář neotvírej v Claude Code, Gemini CLI, Cursoru ani VS Code.
2. Zkontroluj počítač, jestli na něm není složka `.cheopis` v domovském adresáři.
3. Teprve z čistého zařízení zruš tokeny a klíče. Podle zveřejněných rozborů umí škodlivý
   kód po zrušení tokenu smazat domovskou složku, proto až po vyčištění počítače.
4. Projdi bezpečnostní záznam účtu: https://github.com/settings/security-log
