"""Tests for prompts 17z and 17za's nine new questions and answers, HQ's words as written (22 December 2026): each on
its own page and nowhere else, in HQ's order, its links and sources, the structured data in the same words, and the
sums. Standard library only:

    python -m unittest discover -s tests -v

17za added the ninth, on the documents for registering a death, with Leeds City Council's page as its source: 17z's
wouldn't open to be checked, and an answer goes in only once every source has been read.
"""

import html
import json
import re
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import build  # noqa: E402
from test_site import (BUDGET_PAGE, CHART_PAGE, DEBT_PAGE, EW_PAGE, LINKS_17Z, PAGES, SAVINGS_PAGE,  # noqa: E402
                       US_PAGE, Page, build_into)

QUESTIONS = {
    EW_PAGE: {
        "How long does probate take, and are there deadlines?": [
            "In England and Wales, you'll usually get probate within 12 weeks of applying, or longer if more information "
            "is needed. Between July and September 2026 it took about five weeks on average where there was a will and "
            "an executor, and about 11 weeks where there was no will.",
            "The deadlines to watch are for Inheritance Tax, if any is due. It has to be paid by the end of the sixth "
            "month after the person died, and the full forms sent within 12 months. A clear list of what you own and "
            "where it is gives your family a head start."],
        "What will my executor have to do?": [
            "Your executor works out what you owned and owed, reports it for Inheritance Tax if that's needed, applies "
            "for probate if it's needed, pays what you owed, and passes on the rest as your will says.",
            "You can make it much easier. Tell them you've named them, tell them where the signed will is, and keep one "
            "up-to-date list of your accounts, policies, debts and the people to contact."],
        "What documents will my family need to register my death?": [
            "In England and Wales, the medical examiner usually sends the cause of death certificate straight to the "
            "registrar, so your family doesn't normally have to collect it. The death then needs to be registered "
            "within five days, unless a coroner is involved.",
            "It helps to bring things like your birth certificate or passport, your marriage or civil partnership "
            "certificate, a deed poll if you changed your name, a bill showing your address, and something with your NHS "
            "number on it. It's fine if some are missing. Each register office has its own list, so your family should "
            "check when they book. Writing down where yours are kept saves a search."],
        "What if the solicitors who hold my will have closed?": [
            "Look the firm up on the Solicitors Register, which shows firms the Solicitors Regulation Authority has "
            "closed down. If it closed yours, it may have your papers, and you can ask for them with a form. If the firm "
            "shut or changed hands another way, the Law Society's library has a guide to tracing past firms.",
            "This covers solicitors, not separate will-writing companies. Once you've found your will, write down where "
            "it is now and tell your executor."]},
    DEBT_PAGE: {
        "Should buy now, pay later go in my payoff plan?": [
            "Yes. Write each plan down as its own debt, with what's left to pay and the date of every instalment. Treat "
            "those instalments as fixed payments, like your minimums, and point anything extra at the debt you've chosen "
            "to clear first.",
            "Missing a payment can add charges and interest. Interest-free plans from third-party lenders taken out "
            "since 15 July 2026 are regulated by the Financial Conduct Authority, so the lender has to contact you if "
            "you miss one. If you can't make a payment, tell the lender and get free debt advice."],
        "Does snowball or avalanche matter on a debt management plan?": [
            "Usually not while you're on one. A debt management plan is an agreement with the people you owe. If a "
            "company runs it, you pay the company and it shares the money out, so you aren't choosing which debt to "
            "clear first.",
            "Some companies charge a fee. If you're thinking about a plan, or yours isn't working, talk to a free debt "
            "adviser first."],
        "A debt collector has written about a debt I don't recognise. Where can I get free help?": [
            "Please don't ignore it. National Debtline and StepChange both give free advice, and both explain how to ask "
            "for proof that a debt is yours.",
            'If the letter is headed "letter of claim" or "letter before claim", get advice straight away. You have 30 '
            "days to reply from the date it was sent."]},
    BUDGET_PAGE: {
        "How do I make December's pay last until January payday?": [
            "Count the weeks to your next payday, not the days left in the month. Take out every bill due before then, "
            "including the ones in early January, and set that money aside. Divide what's left by the number of weeks, "
            "and only spend one week's share at a time.",
            "For example, if you were paid on 18 December and are next paid on 29 January, that's six weeks. £900 left "
            "after bills is £150 a week. If it won't stretch, contact whoever you owe before a payment is missed, and "
            "MoneyHelper can point you to free help."]},
    CHART_PAGE: {
        "What's the 52-week envelope challenge?": [
            "It's the 52-week challenge done with cash. Number 52 envelopes from 1 to 52, then put £1 in the first, £2 "
            "in the second, and so on up to £52. Fill one a week, in order or picked at random, and you'll have £1,378 "
            "by the end. Our free chart works for it too: tick off each week as you fill its envelope. It's safer to "
            "move the cash to the bank now and then."]},
}
# straight after this question, or None for first in the section
AFTER = {EW_PAGE: "What happens if someone dies without a will?", DEBT_PAGE: "What if I can't afford the minimum payments?",
         BUDGET_PAGE: None, CHART_PAGE: "Can I do it if I'm paid monthly?"}
CHANGED = [EW_PAGE, DEBT_PAGE, BUDGET_PAGE, SAVINGS_PAGE, CHART_PAGE]
CONTENT = {name: ROOT / "content" / ("pages" if name == CHART_PAGE else "guides") / f"{name.split('/')[0]}.json"
           for name in CHANGED}


class NewQuestions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.raw = {p: (cls.out / p).read_text(encoding="utf-8") for p in PAGES}
        cls.pages = {p: Page(t) for p, t in cls.raw.items()}
        cls.json = {name: json.loads(path.read_text(encoding="utf-8")) for name, path in CONTENT.items()}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def section(self, name: str, which: str) -> str:
        return re.search(rf'<section class="{which}" id="[\w-]+">.*?</section>', self.raw[name], re.S).group(0)

    def test_each_question_is_an_h3_once_on_its_own_page_with_hqs_words_under_it(self):
        for home, questions in QUESTIONS.items():
            faq = self.section(home, "faq")
            for q, paras in questions.items():
                where = {name: page.headings["h3"].count(q) for name, page in self.pages.items()
                         if q in page.headings["h3"]}
                self.assertEqual(where, {home: 1}, q)
                heading = build.keep_hyphenated_words(f"<h3>{build.esc(q)}</h3>").removeprefix("<h3>")        # 17x
                block = re.search(rf"<h3[^>]*>{re.escape(heading)}\n((?:<p>.*?</p>\n)+)", faq).group(1)
                self.assertEqual([html.unescape(re.sub(r"<[^>]+>", "", p))
                                  for p in re.findall(r"<p>.*?</p>", block)], paras, q)

    def test_they_come_in_hqs_order_where_hq_put_them(self):
        for name, questions in QUESTIONS.items():
            asked = [q for q, _ in self.pages[name].faq]
            start = 0 if AFTER[name] is None else asked.index(AFTER[name]) + 1
            self.assertEqual(asked[start:start + len(questions)], list(questions), name)

    def test_the_structured_data_has_the_same_questions_and_answers(self):
        for name in QUESTIONS:
            graph = [i for _, block in self.pages[name].jsonld for i in json.loads(block)["@graph"]]
            marked = [[q["name"], q["acceptedAnswer"]["text"]] for i in graph if i["@type"] == "FAQPage"
                      for q in i["mainEntity"]]
            self.assertEqual(marked, self.pages[name].faq, name)
            for q, paras in QUESTIONS[name].items():
                self.assertIn([q, " ".join(paras)], marked)

    def test_every_link_goes_where_hq_says_and_is_a_source_checked_that_day(self):
        for name, questions in QUESTIONS.items():
            found = [m for q in self.json[name]["faq"] if q["q"] in questions
                     for m in build.LINK.findall(q["a"])]
            self.assertEqual(found, LINKS_17Z.get(name, []), name)
            sources = {s["url"]: s["checked"] for s in self.json[name].get("sources", [])}
            already = {"https://www.moneyhelper.org.uk/en/money-troubles/dealing-with-debt/debt-advice-locator"
                       } if name == DEBT_PAGE else set()          # the debt guide listed it before 17z
            for _, url in found:
                self.assertIn(url, sources, name)
                if url not in already:
                    self.assertEqual(sources[url], "2026-12-22", url)
                    self.assertRegex(self.raw[name], re.escape(f'<li><a href="{url}" rel="noopener">')
                                     + r"[^<]+</a>, checked 22 December 2026</li>")
        # the executor's jobs were checked against the step-by-step guide the page already listed
        step = next(s for s in self.json[EW_PAGE]["sources"] if s["url"] == "https://www.gov.uk/when-someone-dies")
        self.assertEqual(step["checked"], "2026-12-22")

    def test_the_two_sentences_that_lead_to_them(self):
        affairs = self.raw[EW_PAGE]
        self.assertIn('<p>For how long probate takes and what an executor does, see <a href="#how-long-does-probate-take">'
                      'the questions below</a>.</p>\n</section>', affairs)
        self.assertIn('<h3 id="how-long-does-probate-take">How long does probate take, and are there deadlines?</h3>',
                      affairs)
        section = re.search(r'<section id="what-your-family-does-afterwards">.*?</section>', affairs, re.S).group(0)
        self.assertTrue(section.endswith("the questions below</a>.</p>\n</section>"), "it closes the section")
        fit = re.search(r'<section id="making-the-100-envelope-challenge-fit">.*?</section>', self.raw[SAVINGS_PAGE],
                        re.S).group(0)
        self.assertTrue(fit.endswith(
            '</ul>\n<p>There&#x27;s a <a href="/52-week-savings-challenge/">52-week version</a> too: 52 envelopes, from £1 '
            'to £52, which adds up to £1,378.</p>\n</section>'), fit)

    def test_probate_is_on_the_affairs_guide_and_each_changed_page_is_reviewed(self):
        self.assertIn("probate", self.pages[EW_PAGE].visible)
        self.assertNotIn("probate", self.pages[US_PAGE].visible.lower(), "the US guide isn't touched")
        for name in CHANGED:
            day = {BUDGET_PAGE: 22, SAVINGS_PAGE: 30, CHART_PAGE: 30}.get(name, 28)         # 17zh, 17zj: changed since
            self.assertEqual(self.json[name]["reviewed"], f"2026-12-{day}", name)
            self.assertIn(f"{day} December 2026", self.pages[name].visible, name)

    def test_there_are_nine_and_17zas_changes_are_everywhere(self):
        """17za: the source that wouldn't open isn't used, and the chart's boxes are ticked, not coloured in."""
        self.assertEqual(sum(len(questions) for questions in QUESTIONS.values()), 9)
        for path in self.out.rglob("*"):
            if path.suffix in (".html", ".txt", ".xml"):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("lancashire.gov.uk", text, path.name)
                self.assertNotIn("colour in each week", text, path.name)
        self.assertEqual(self.raw[CHART_PAGE].count("tick off each week as you fill its envelope"), 2,
                         "on the page and in its structured data")

    def test_the_sums(self):
        self.assertEqual(sum(range(1, 53)), 1378)
        self.assertEqual((date(2027, 1, 29) - date(2026, 12, 18)).days, 42)
        self.assertEqual((42 // 7, 900 / 6), (6, 150))

    def test_no_links_words_are_only_its_https_address(self):
        """PageSpeed marks a page down for a link whose words are only its own address."""
        for name, raw in self.raw.items():
            self.assertEqual(re.findall(r"<a [^>]*>\s*https?://[^<\s]*\s*</a>", raw), [], name)

    def test_a_blank_line_in_an_answer_is_a_new_paragraph(self):
        site = build.Site(ROOT)
        faq = [{"q": "A?", "a": "One.\n\n[Two](/money/)."}, {"q": "B?", "id": "b", "a": "Three."}]
        self.assertEqual(site.questions(faq), '<h3>A?</h3>\n<p>One.</p>\n<p><a href="/money/">Two</a>.</p>\n'
                                              '<h3 id="b">B?</h3>\n<p>Three.</p>\n')
        self.assertEqual([q["acceptedAnswer"]["text"] for q in site.faq_page(faq)["mainEntity"]], ["One. Two.", "Three."])


if __name__ == "__main__":
    unittest.main()
