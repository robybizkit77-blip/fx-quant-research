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


if __name__ == "__main__":
    test_injects_inside_main_script_at_anchor()
    test_double_integration_refused()
    test_missing_anchor_refused()
    print("CONTROL_HOME_INJECTION_PASS")
