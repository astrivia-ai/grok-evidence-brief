# grok-evidence-brief

Ask a biomedical question, get a short evidence brief written by **Grok** from real PubMed abstracts, with every claim tied to a PMID and an automatic check that no citation was made up.

Built by [Astrivia AI](https://astriviaai.tech) as an open example of how we use LLMs in Life Sciences: answers grounded in sources, traceable, and honest when the evidence is thin.

## How it works

1. Searches PubMed through the public NCBI E-utilities API.
2. Pulls the abstracts, titles, journals, years and study types.
3. Sends them to Grok through the xAI Responses API with strict instructions: use only these abstracts, cite every statement as `[PMID:...]`, say so when the evidence does not answer the question.
4. Checks every PMID in the answer against the PMIDs that were actually retrieved, and flags any that are not in the sources.

## Quick start

Python 3.9+ and no extra packages.

```bash
git clone https://github.com/astrivia-ai/grok-evidence-brief.git
cd grok-evidence-brief
export XAI_API_KEY="your-key-from-console.x.ai"
python evidence_brief.py "Does metformin reduce cardiovascular events in type 2 diabetes?"
```

Example output shape:

```text
Bottom line: ... [PMID:...]

- Key finding ... [PMID:...]
- Key finding ... [PMID:...]

Limitations: ...

Sources
 * PMID:...  Title (Journal, Year)
     https://pubmed.ncbi.nlm.nih.gov/.../

Citation check: 5 cited, OK
```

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

## Tests

```bash
python -m unittest -v
```

The tests cover PubMed XML parsing, reading the Responses API output and the citation check. They run offline.

## Notes

- This is a literature summary tool, not medical advice.
- It reads abstracts only, so it can miss details that are only in the full text.
- Your API key stays in your environment. Never commit it.

## License

MIT
