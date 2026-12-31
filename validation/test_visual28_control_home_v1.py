"""Control home injection contract.

The clean Control Room must be injected inside the main script at the
canonical anchor shared with the editorial and Forex-home layers, where
day/esc/D/portfolio are in scope. A separate script before </body> left
render throwing, boot in loading state and the archive stamp unreadable
(publication run 53009101275).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.visual28_control_home_v1 import integrate_control_home

ANCHOR = "</script><script>\n(function(root){\n'use strict';\nconst repo='robybizkit77-blip/global-macro-fx-quant'"


def synthetic():
    # An earlier </body> inside a JS string must never be the injection point.
    return (
        "<html><head><title>t</title></head><body>"
        "<script>const tpl='</body>';function portfolio(){return 'legacy'}"
        + ANCHOR
        + ";})(window);</script></body></html>"
    ).encode("utf-8")


def test_injects_inside_main_script_at_anchor():
    out = integrate_control_home(synthetic()).decode("utf-8")
    assert out.count("fxqControlHomeV1") >= 2
    # JS lands immediately before the canonical anchor, inside the main script.
    assert out.index("portfolio=function(){return fxqControlHomeV1();};") < out.index(ANCHOR)
    # The early </body> inside the JS string is untouched and no separate
    # script element is appended before the real </body>.
    assert "const tpl='</body>';" in out
    assert out.count("<script>") == synthetic().decode("utf-8").count("<script>")
    # CSS goes to head, like the Forex home layer.
    assert out.index("#fxq-control-home") < out.index("</head>")


def test_double_integration_refused():
    out = integrate_control_home(synthetic())
    try:
        integrate_control_home(out)
    except ValueError:
        return
    raise AssertionError("double integration must be refused")


def test_missing_anchor_refused():
    try:
        integrate_control_home(b"<html><head></head><body></body></html>")
    except ValueError:
        return
    raise AssertionError("missing canonical anchor must be refused")


def test_stamp_waited_before_read():
    # Runs 53009101275/53010038030: stamp read right after load raced the
    # async boot (rail hidden while loading) and came back empty. Both
    # browser validators must wait for the visible dated stamp first.
    root = Path(__file__).resolve().parents[1]
    for name in ("visual28_pricing_browser_v1.py", "visual28_editorial_browser_v1.py"):
        src = (root / "validation" / name).read_text(encoding="utf-8")
        assert "wait_for_function" in src and "Archivio" in src, name
        assert src.index("wait_for_function") < src.index("removeprefix"), name
    # Dead typeof guard on a possibly-TDZ const must stay out of the home JS.
    home = (root / "tools" / "visual28_control_home_v1.py").read_text(encoding="utf-8")
    assert "cotArchive" not in home


def test_home_has_boot_h1():
    # Run 53010631788: stamp present but invisible, body empty, no page
    # errors. The startup-final script requires '#page h1' (legacy
    # portfolio rendered '<h1>Briefing del desk</h1>'); the clean home
    # rendered only h2/h3, so boot threw after render, main stayed
    # visibility:hidden in loading state and inner_text read empty.
    out = integrate_control_home(synthetic()).decode("utf-8")
    assert "<h1>Briefing del desk</h1>" in out
    assert out.index("<h1>Briefing del desk</h1>") < out.index("esc(c.title)")


def test_atlas_wrapper_passes_clean_home():
    # Run 53011602227: after the h1 fix the stamp was still invisible
    # within 30s. Startup-final requires fxqStartupReadyV1, render(),
    # '#page h1' and '#nav a'; render() runs the desk section chain,
    # whose Atlas wrapper throws 'Missing canonical Atlas desk' when
    # '.c3-detail' is absent -- exactly what the clean home removes.
    # The home layer must wrap that wrapper: clean home passes through,
    # legacy desk html keeps the original requirement.
    out = integrate_control_home(synthetic()).decode("utf-8")
    assert "fxqControlPriorAtlasV1" in out
    assert "html.includes('id=\"fxq-control-home\"')?html:fxqControlPriorAtlasV1(html)" in out
    assert out.index("portfolio=function(){return fxqControlHomeV1();};") < out.index("fxqControlPriorAtlasV1")


if __name__ == "__main__":
    test_injects_inside_main_script_at_anchor()
    test_double_integration_refused()
    test_missing_anchor_refused()
    test_stamp_waited_before_read()
    test_home_has_boot_h1()
    test_atlas_wrapper_passes_clean_home()
    print("CONTROL_HOME_INJECTION_PASS")
