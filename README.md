# grok-evidence-brief

[![tests](https://github.com/astrivia-ai/grok-evidence-brief/actions/workflows/tests.yml/badge.svg)](https://github.com/astrivia-ai/grok-evidence-brief/actions/workflows/tests.yml)

Ask a biomedical question, get a short evidence brief written by **Grok** from PubMed abstracts, with every claim tied to a PMID and a check that flags citations that are not among the retrieved sources.

Built by [Astrivia AI](https://astriviaai.tech) as an open example of how we approach LLMs in Life Sciences: answers grounded in sources, traceable, and honest when the evidence is thin.

## Status

Early stage. The code is covered by offline tests (PubMed parsing, reading the xAI Responses API output, the citation check and `.env` loading), which run on every push. We have not published real Grok responses yet. Example runs will be added to `examples/` once they exist, and we will not invent sample output in the meantime.

## How it works

1. Searches PubMed through the public NCBI E-utilities API.
2. Pulls the abstracts, titles, journals, years and study types.
3. Sends them to Grok through the xAI Responses API with strict instructions: use only these abstracts, cite every statement as `[PMID:...]`, and say so when the evidence does not answer the question.
4. Compares every PMID in the answer with the PMIDs that were actually retrieved, and flags any that are not in the sources.

## Quick start

Python 3.10+ and no extra packages.

```bash
git clone https://github.com/astrivia-ai/grok-evidence-brief.git
cd grok-evidence-brief
cp .env.example .env   # then put your key from console.x.ai in XAI_API_KEY
python evidence_brief.py "Does metformin reduce cardiovascular events in type 2 diabetes?"
```

You can also skip the `.env` file and `export XAI_API_KEY=...` in your shell. Values already set in the shell win over the file.

The text output has the answer (a short bottom line, key findings and limitations, each statement cited as `[PMID:...]`), then the list of sources with PubMed links, then a citation check line saying how many PMIDs were cited and whether any were outside the sources.

## Options

| Flag | What it does |
|---|---|
| `--query "..."` | Use a specific PubMed query instead of the question text |
| `--max 8` | Number of abstracts to read |
| `--model grok-4.7` | xAI model (or set `XAI_MODEL`) |
| `--lang pt` | Answer in Brazilian Portuguese (`en` by default) |
| `--json` | Machine-readable output with sources and the citation check |
| `--strict` | Exit with code 2 if the answer cites anything outside the sources |

Optional: set `NCBI_EMAIL` so NCBI can contact you about heavy usage, as their usage policy asks.

## What the citation check does and does not do

- It catches PMIDs in the answer that were not among the retrieved abstracts, such as a made-up or misremembered reference.
- It does **not** verify that a cited article actually supports the statement next to it. A wrong claim attached to a real, retrieved PMID passes the check. Read the sources before relying on a brief.

## Tests

```bash
python -m unittest -v
```

The tests run offline and need no API key.

## Notes

- This is a literature summary tool, not medical advice.
- It reads abstracts only, so it can miss details that are only in the full text.
- Your API key stays in your environment or your local `.env`. Never commit it (`.env` is in `.gitignore`).

## License

MIT
