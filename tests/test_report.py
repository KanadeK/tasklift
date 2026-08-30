from tasklift.model import Rewrite, RunReport
from tasklift.report import render_markdown


def test_markdown_report_encodes_untrusted_table_control_and_html() -> None:
    report = RunReport(
        mode="plan",
        source="source",
        files=("task.xml",),
        findings=(),
        rewrites=(Rewrite("task.xml", "Field", "old|`<script>", "new\nvalue"),),
    )

    markdown = render_markdown(report)

    assert "old&#124;&#96;&lt;script&gt;" in markdown
    assert "new<br>value" in markdown
    assert "<script>" not in markdown
