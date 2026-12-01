from src.report_check import check_report, unsourced_number_lines


def test_flags_a_result_without_a_source():
    tex = "\\begin{document}\nRecall was 0.60 on the test season.\n"
    assert unsourced_number_lines(tex) == [(2, "Recall was 0.60 on the test season.")]


def test_source_comment_clears_the_line():
    tex = "Recall was 0.60. % src: reports/results_final.csv\n"
    assert unsourced_number_lines(tex) == []


def test_names_labels_years_and_sizes_are_not_results():
    tex = "\n".join([
        "PM2.5 at site M6 in 2025 \\cite{alli2021accra}, see Fig.~\\ref{fig:3}.",
        "\\includegraphics[width=0.9\\columnwidth]{figures/01_missing_days.png}",
        "\\section{Results 2}",
        "% 0.60 in a comment only",
        "\\YOURWORDS{about 150 words}",
    ])
    assert unsourced_number_lines(tex) == []


def test_escaped_percent_is_text_not_a_comment():
    tex = "Recall rose by 5\\% overall.\n"
    assert unsourced_number_lines(tex) == [(1, "Recall rose by 5\\% overall.")]


def test_preamble_is_skipped():
    tex = "\\setlength{\\x}{12}\n\\begin{document}\nNo numbers here.\n"
    assert unsourced_number_lines(tex) == []


def test_check_report_walks_tex_files(tmp_path):
    (tmp_path / "sections").mkdir()
    (tmp_path / "sections" / "a.tex").write_text("We had 48 unhealthy days.\n")
    (tmp_path / "b.tex").write_text("Nothing to see.\n")
    results = check_report(tmp_path)
    assert list(results) == [tmp_path / "sections" / "a.tex"]


def test_placeholder_spanning_lines_is_ignored():
    tex = "\\YOURWORDS{the label is above 35\nand covers 3 seasons}\nThen 12 more.\n"
    assert unsourced_number_lines(tex) == [(3, "Then 12 more.")]
