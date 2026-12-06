#!/usr/bin/env python3
"""
grok-evidence-brief: answer a biomedical question from PubMed abstracts using Grok,
with every claim tied to a PMID and an automatic check that no citation was invented.

Standard library only. Requires XAI_API_KEY, set in the environment or in a .env file.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
XAI_RESPONSES_URL = "https://api.x.ai/v1/responses"
DEFAULT_MODEL = "grok-4.7"
TIMEOUT = 60

SYSTEM_PROMPT = """You are a careful biomedical evidence assistant.
Answer the user's question using ONLY the PubMed abstracts provided.
Rules:
- Cite every factual statement with the PMID in the form [PMID:12345678].
- Never cite a PMID that is not in the provided list.
- If the abstracts do not answer the question, say so plainly instead of guessing.
- Point out study type (e.g. RCT, cohort, review, animal, in vitro) and sample size when given.
- Note conflicting findings and important limitations.
- This is a literature summary, not medical advice.
Structure: a 2-3 sentence bottom line, then key findings as bullets, then limitations."""

LANG_HINT = {
    "en": "Write the answer in English.",
    "pt": "Escreva a resposta em português do Brasil.",
}

PMID_PATTERN = re.compile(r"PMID:\s*(\d+)")


def load_dotenv(path: str = ".env") -> None:
    """Read KEY=VALUE lines from a .env file into os.environ.

    Variables already set in the environment win. Missing file is fine.
    """
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            if key.startswith("export "):
                key = key[len("export "):].strip()
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            if key and value and key not in os.environ:
                os.environ[key] = value


def _get(url: str, params: dict) -> bytes:
    params = {**params, "tool": "grok-evidence-brief"}
    email = os.environ.get("NCBI_EMAIL")
    if email:
        params["email"] = email
    full = f"{url}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(full, timeout=TIMEOUT) as resp:
        return resp.read()


def search_pubmed(query: str, max_results: int) -> list[str]:
    """Return PMIDs for a PubMed query, most relevant first."""
    raw = _get(f"{EUTILS}/esearch.fcgi", {
        "db": "pubmed", "term": query, "retmax": max_results,
        "sort": "relevance", "retmode": "json",
    })
    return json.loads(raw)["esearchresult"].get("idlist", [])


def parse_pubmed_xml(xml_bytes: bytes) -> list[dict]:
    """Turn an efetch XML payload into a list of article dicts."""
    root = ET.fromstring(xml_bytes)
    articles = []
    for node in root.findall(".//PubmedArticle"):
        pmid = node.findtext(".//MedlineCitation/PMID", default="").strip()
        title = "".join(node.find(".//ArticleTitle").itertext()).strip() if node.find(".//ArticleTitle") is not None else ""
        journal = node.findtext(".//Journal/Title", default="").strip()
        year = (node.findtext(".//JournalIssue/PubDate/Year")
                or node.findtext(".//JournalIssue/PubDate/MedlineDate", default="")[:4])
        parts = []
        for ab in node.findall(".//Abstract/AbstractText"):
            label = ab.get("Label")
            text = "".join(ab.itertext()).strip()
            if text:
                parts.append(f"{label}: {text}" if label else text)
        pub_types = [pt.text for pt in node.findall(".//PublicationType") if pt.text]
        articles.append({
            "pmid": pmid, "title": title, "journal": journal, "year": year,
            "abstract": " ".join(parts), "publication_types": pub_types,
        })
    return articles


def fetch_abstracts(pmids: list[str]) -> list[dict]:
    if not pmids:
        return []
    raw = _get(f"{EUTILS}/efetch.fcgi", {"db": "pubmed", "id": ",".join(pmids), "retmode": "xml"})
    articles = parse_pubmed_xml(raw)
    return [a for a in articles if a["abstract"]]


def build_context(articles: list[dict]) -> str:
    blocks = []
    for a in articles:
        types = ", ".join(a["publication_types"]) or "n/a"
        blocks.append(
            f"PMID:{a['pmid']} | {a['title']} | {a['journal']} ({a['year']}) | Type: {types}\n{a['abstract']}"
        )
    return "\n\n---\n\n".join(blocks)


def ask_grok(question: str, context: str, model: str, lang: str) -> str:
    api_key = os.environ.get("XAI_API_KEY")
    if not api_key:
        sys.exit("Set XAI_API_KEY in your environment or in a .env file (see .env.example).")
    body = {
        "model": model,
        "input": [
            {"role": "system", "content": f"{SYSTEM_PROMPT}\n{LANG_HINT[lang]}"},
            {"role": "user", "content": f"Question: {question}\n\nPubMed abstracts:\n\n{context}"},
        ],
    }
    req = urllib.request.Request(
        XAI_RESPONSES_URL,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        return extract_output_text(json.loads(resp.read()))


def extract_output_text(response: dict) -> str:
    """Pull the assistant text out of a Responses API payload."""
    chunks = []
    for item in response.get("output", []):
        if item.get("type") != "message":
            continue
        for part in item.get("content", []):
            if part.get("type") == "output_text":
                chunks.append(part.get("text", ""))
    return "\n".join(chunks).strip()


def check_citations(answer: str, known_pmids: list[str]) -> dict:
    """Compare PMIDs cited in the answer with the PMIDs we actually retrieved."""
    cited = list(dict.fromkeys(PMID_PATTERN.findall(answer)))
    known = set(known_pmids)
    return {
        "cited": cited,
        "unknown": [p for p in cited if p not in known],
        "unused": [p for p in known_pmids if p not in set(cited)],
    }


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    p = argparse.ArgumentParser(description="Evidence brief from PubMed, written by Grok, with citation checks.")
    p.add_argument("question", help="Your question, in plain language")
    p.add_argument("--query", help="PubMed search query (defaults to the question)")
    p.add_argument("--max", type=int, default=8, help="How many abstracts to read (default 8)")
    p.add_argument("--model", default=os.environ.get("XAI_MODEL", DEFAULT_MODEL))
    p.add_argument("--lang", choices=sorted(LANG_HINT), default="en")
    p.add_argument("--json", action="store_true", help="Print a JSON result instead of text")
    p.add_argument("--strict", action="store_true", help="Exit with code 2 if any citation is not in the sources")
    args = p.parse_args(argv)

    pmids = search_pubmed(args.query or args.question, args.max)
    articles = fetch_abstracts(pmids)
    if not articles:
        print("No PubMed abstracts found for this query. Try --query with simpler terms.")
        return 1

    answer = ask_grok(args.question, build_context(articles), args.model, args.lang)
    check = check_citations(answer, [a["pmid"] for a in articles])

    if args.json:
        print(json.dumps({
            "question": args.question, "model": args.model, "answer": answer,
            "sources": [{k: a[k] for k in ("pmid", "title", "journal", "year")} for a in articles],
            "citation_check": check,
        }, ensure_ascii=False, indent=2))
    else:
        print(answer)
        print("\nSources")
        for a in articles:
            mark = "*" if a["pmid"] in check["cited"] else " "
            print(f" {mark} PMID:{a['pmid']}  {a['title']} ({a['journal']}, {a['year']})")
            print(f"     https://pubmed.ncbi.nlm.nih.gov/{a['pmid']}/")
        status = "OK" if not check["unknown"] else f"WARNING, not in sources: {', '.join(check['unknown'])}"
        print(f"\nCitation check: {len(check['cited'])} cited, {status}")

    return 2 if (args.strict and check["unknown"]) else 0


if __name__ == "__main__":
    sys.exit(main())
