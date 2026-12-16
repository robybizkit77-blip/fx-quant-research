"""Rebind the archived Dark Desk photographs to the three active headers.

Only the first CSS block is touched. Existing data, JS, markup and dimensions
are not altered. The image data URIs and historical gradient rules are reused.
"""
import re

MARKER = b"/* FXQ Dark Desk photographs: current header bindings */"
MACRO = b".m07.mv01>.mv-top"
RATES = b".rv10>header"
FOREX = b".fv01>header.mv-top"
TARGETS = b",".join((MACRO, RATES, FOREX))
PSEUDOS = b",".join(x+b"::before" for x in (MACRO, RATES, FOREX))
SWAPS = (
    (b".macro-hero{--macro-port:", b".macro-hero,"+MACRO+b"{--macro-port:", 1),
    (b".macro-hero::before{", b".macro-hero::before,"+MACRO+b"::before{", 2),
    (b".hero-rates::before{", b".hero-rates::before,"+RATES+b"::before{", 1),
    (b".hero-forex::before{", b".hero-forex::before,"+FOREX+b"::before{", 2),
)
# Replace both the standalone Forex rule and the shared mobile rule. The
# latter also needs the active Rates selector.
MOBILE = (b".hero-rates::before,.hero-forex::before,"+FOREX+b"::before{",
          b".hero-rates::before,.hero-forex::before,"+RATES+b"::before,"+FOREX+b"::before{")

def integrate_dark_desk(raw):
    match = re.search(rb"<style>(.*?)</style>", raw, re.S)
    if not match:
        raise ValueError("Missing canonical first stylesheet")
    css = match.group(1)
    if MARKER in css:
        raise ValueError("Dark Desk already integrated")
    original = css
    for old, new, expected in SWAPS:
        if css.count(old) != expected:
            raise ValueError("Dark Desk selector contract: "+old.decode())
        css = css.replace(old, new)
    if css.count(MOBILE[0]) != 1:
        raise ValueError("Dark Desk mobile selector contract")
    css = css.replace(*MOBILE)
    # No min-height, padding, margin, display, font, grid or DOM changes.
    css += b"\n"+MARKER+b"\n"+TARGETS+b"{position:relative;isolation:isolate;background-color:#101e2d;border-radius:9px}\n"+PSEUDOS+b"{content:'';position:absolute;inset:0;z-index:-1;pointer-events:none;border-radius:inherit}\n"
    images = lambda b: re.findall(rb"data:image/[^\s\)\"'<>]+", b)
    if len(images(original)) != 9 or images(css) != images(original):
        raise ValueError("Original photograph bytes changed")
    return raw[:match.start(1)] + css + raw[match.end(1):]
