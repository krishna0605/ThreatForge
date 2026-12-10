"""One scan with everything that belongs to it, for its page, its report and shared links."""
from concurrent.futures import ThreadPoolExecutor

from .report_research_evidence import assemble_research_evidence, indexed_model_output
from .scan_results import detail, load_files, load_findings, load_scan


def whole_scan(scan_id: str, user_id: str | None = None, shared: bool = False) -> dict | None:
    """None when the scan does not exist or belongs to someone else.

    All parts are asked for at once. What was found is only used after the scan itself has
    turned out to belong to this person.
    """
    with ThreadPoolExecutor(max_workers=3) as beside:
        files = beside.submit(load_files, scan_id)
        findings = beside.submit(load_findings, scan_id)
        indexed = beside.submit(indexed_model_output, scan_id)
        scan = load_scan(scan_id, user_id)
        if not scan:
            return None
        answer = detail(scan, files.result(), findings.result(), shared)
        answer['research_evidence'] = assemble_research_evidence(
            indexed.result(), answer['findings'], answer['files'], answer['score'])
    return answer
