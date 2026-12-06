import os
import tempfile
import unittest
from unittest import mock

import evidence_brief as eb

SAMPLE_XML = b"""<?xml version="1.0"?>
<PubmedArticleSet>
  <PubmedArticle>
    <MedlineCitation>
      <PMID>11111111</PMID>
      <Article>
        <Journal><JournalIssue><PubDate><Year>2024</Year></PubDate></JournalIssue><Title>Test Journal</Title></Journal>
        <ArticleTitle>A <i>randomized</i> trial</ArticleTitle>
        <Abstract>
          <AbstractText Label="BACKGROUND">Something matters.</AbstractText>
          <AbstractText Label="RESULTS">It worked in 120 patients.</AbstractText>
        </Abstract>
        <PublicationTypeList><PublicationType>Randomized Controlled Trial</PublicationType></PublicationTypeList>
      </Article>
    </MedlineCitation>
  </PubmedArticle>
  <PubmedArticle>
    <MedlineCitation>
      <PMID>22222222</PMID>
      <Article>
        <Journal><JournalIssue><PubDate><MedlineDate>2019 Jan-Feb</MedlineDate></PubDate></JournalIssue><Title>Other</Title></Journal>
        <ArticleTitle>No abstract here</ArticleTitle>
      </Article>
    </MedlineCitation>
  </PubmedArticle>
</PubmedArticleSet>"""


class ParseTests(unittest.TestCase):
    def test_parse(self):
        arts = eb.parse_pubmed_xml(SAMPLE_XML)
        self.assertEqual(len(arts), 2)
        a = arts[0]
        self.assertEqual(a["pmid"], "11111111")
        self.assertEqual(a["title"], "A randomized trial")
        self.assertEqual(a["year"], "2024")
        self.assertIn("RESULTS: It worked in 120 patients.", a["abstract"])
        self.assertEqual(arts[1]["year"], "2019")
        self.assertEqual(arts[1]["abstract"], "")


class OutputTests(unittest.TestCase):
    def test_extract_output_text(self):
        payload = {"output": [
            {"type": "reasoning", "summary": []},
            {"type": "message", "role": "assistant",
             "content": [{"type": "output_text", "text": "Bottom line [PMID:11111111]."}]},
        ]}
        self.assertEqual(eb.extract_output_text(payload), "Bottom line [PMID:11111111].")


class CitationTests(unittest.TestCase):
    def test_flags_invented_pmid(self):
        answer = "Works [PMID:11111111]. Also [PMID: 99999999] and again [PMID:11111111]."
        check = eb.check_citations(answer, ["11111111", "33333333"])
        self.assertEqual(check["cited"], ["11111111", "99999999"])
        self.assertEqual(check["unknown"], ["99999999"])
        self.assertEqual(check["unused"], ["33333333"])

    def test_clean_answer(self):
        check = eb.check_citations("Fine [PMID:1].", ["1"])
        self.assertEqual(check["unknown"], [])


class DotenvTests(unittest.TestCase):
    def test_loads_values_without_overriding_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, ".env")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("# comment\nXAI_API_KEY='from-file'\nexport XAI_MODEL=grok-test\nNCBI_EMAIL=\nEXISTING=from-file\n")
            with mock.patch.dict(os.environ, {"EXISTING": "from-env"}, clear=True):
                eb.load_dotenv(path)
                self.assertEqual(os.environ["XAI_API_KEY"], "from-file")
                self.assertEqual(os.environ["XAI_MODEL"], "grok-test")
                self.assertEqual(os.environ["EXISTING"], "from-env")
                self.assertNotIn("NCBI_EMAIL", os.environ)

    def test_missing_file_is_ignored(self):
        eb.load_dotenv("/nonexistent/.env")


if __name__ == "__main__":
    unittest.main()
