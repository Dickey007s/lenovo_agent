import pytest

from scripts.experiments.demo3_rule_dictionary import audit


@pytest.mark.asyncio
async def test_handbook_dictionary_matches_public_controls_and_receipts():
    report = await audit()
    cases = {c["id"]: c for c in report["cases"]}
    assert len(cases) == len(report["cases"]) == 10
    levels = {r["level"] for r in cases.values() if "level" in r}
    assert levels | {cases["catalog"]["policy"]["risk_level"]} == {f"L{i}" for i in range(6)}
    assert (
        cases["outside"]["reject_http"] == 409
        and cases["outside"]["after_receipt"] == "test_message"
    )
    assert (
        cases["sensitive"]["receipt"] == "excerpt_draft"
        and cases["sensitive"]["reject_http"] == 409
    )
    assert cases["unknown"]["scope_assumed"] and not cases["ineligible"]["scope_assumed"]
    assert cases["forbidden"]["reject_http"] == 409
    assert report["approval_engine_only"] == [["L4", "AL2"], ["L4", "AL3"]]
    assert not report["enterprise_approval"]
