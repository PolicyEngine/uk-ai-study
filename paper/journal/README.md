# Journal version (draft for discussion)

Target: *The Journal of Economic Inequality* (Springer, journal 10888). Nothing here changes the working paper in `paper/main.tex`.

## Files

- `main.tex`: abstract, body, statements, references, then the online appendix.
- `sections/{intro,literature,methods,results,dynamics,conclusions,declarations}.tex`: written for this version.
- `sections/oa_*.tex`: whole subsections copied unchanged from `paper/sections/` by `extract.py`. Do not edit them. Floats that the body prints are left out of the copies.
- `online_appendix.tex`: A data and methods, B benchmark scenario, C five-year paths, D the working paper's appendix (input live).

Results come from `paper/values_generated.tex` and `paper/dynamics_tables/`. After any change to `paper/sections/`, run `python3 paper/journal/extract.py`. Tables 1 to 5 and Figure 1 in the body are copies of the working paper's floats, so copy any change to their layout or notes by hand.

Build with `tectonic -o OUTDIR paper/journal/main.tex`, or run `paper/journal/build_check.sh OUTDIR`, which also lists label problems, wide lines and pending values. The body ends at the label `pg:mainend`; the online appendix starts on its own page and can be split off there.

Word count: `python3 paper/journal/count_words.py FILES`. It counts captions, notes and footnotes, one word per macro and two per citation, and leaves out table cells and equations.

## Journal rules

The official page, <https://link.springer.com/journal/10888/submission-guidelines>, returned HTTP 503 on every attempt on 26 and 27 December 2026. **No rule below has been read on that page.** Check it before submission.

| Rule | What I found | Status |
|---|---|---|
| Length | A search summary of the official page says there is no strict limit, and that very long papers can be returned for shortening | Not verified |
| Format | The same summary: double spacing, 2.5 cm margins | Not verified |
| Data | A summary that appears to come from the journal's deposit policy (<https://link.springer.com/journal/10888/updates/27808054>): accepted papers normally deposit replication materials in a public repository | Not verified |
| Declarations | A summary of the official page: competing interests and funding must be disclosed | Not verified |
| Abstract and keywords | Third-party sites only: 150 to 250 words, 4 to 6 keywords, JEL codes | Not verified |
| Anonymous review | Nothing found | Unknown |

If review is anonymous, remove the author, the acknowledgements, the competing-interests line and the PolicyEngine repository links in `sections/declarations.tex` and `sections/oa_methods.tex`.

## What the text says about Doorley et al. (2026)

Read in the report itself (ESRI JR16, <https://www.esri.ie/system/files/publications/JR16_0.pdf>, 26 December 2026), printed pages 9 to 17, 24 to 28 and the contents: exposure rule, 50 draws, displaced workers past their contributory benefits with no re-employment (pp. 14-15), Exchequer effect from income tax, social security and welfare (p. 24), Gini (p. 25), dynamic effects left to future work (p. 28). Their contents list no poverty results, but the whole report was not read, so the text does not say that they lack them.

## Open

- `sections/results.tex`, "Pay cuts and job losses": TODO, with one sentence that points to the benchmark comparison.
- `sections/results.tex`, "Where the loss falls": uses the benchmark scenario, because no main-case results by decile exist.
- `sections/oa_dynamics.tex` (copied): the check of the five-year model against the one-year result has typed numbers (8.74/8.73, 18.03/18.02, 0.71) that predate the National Insurance correction. Body section 5.1 relies on that check.
- Sentences that assume a sign, to recheck after the five-year rerun: the end of the abstract, "What firms save" and "The one sign that changes" in `sections/dynamics.tex`.
- `sections/declarations.tex`: author to complete.
