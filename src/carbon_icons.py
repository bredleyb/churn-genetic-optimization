"""Geometria dos ícones Carbon (IBM, Apache-2.0).
Originais e licença em static/carbon; removidas áreas transparentes e IDs.
"""
GEOMETRY = {
    "launch": "<path d=\"M26,28H6a2.0027,2.0027,0,0,1-2-2V6A2.0027,2.0027,0,0,1,6,4H16V6H6V26H26V16h2V26A2.0027,2.0027,0,0,1,26,28Z\"/> <polygon points=\"20 2 20 4 26.586 4 18 12.586 19.414 14 28 5.414 28 12 30 12 30 2 20 2\"/>",
    "information": "<polygon points=\"17 22 17 14 13 14 13 16 15 16 15 22 12 22 12 24 20 24 20 22 17 22\"/> <path d=\"M16,8a1.5,1.5,0,1,0,1.5,1.5A1.5,1.5,0,0,0,16,8Z\"/> <path d=\"M16,30A14,14,0,1,1,30,16,14,14,0,0,1,16,30ZM16,4A12,12,0,1,0,28,16,12,12,0,0,0,16,4Z\"/>",
    "play": "<path d=\"M7,28a1,1,0,0,1-1-1V5a1,1,0,0,1,1.4819-.8763l20,11a1,1,0,0,1,0,1.7525l-20,11A1.0005,1.0005,0,0,1,7,28ZM8,6.6909V25.3088L24.9248,16Z\" transform=\"translate(0)\"/>",
    "activity": "<path d=\"M12,29a1,1,0,0,1-.92-.62L6.33,17H2V15H7a1,1,0,0,1,.92.62L12,25.28,20.06,3.65A1,1,0,0,1,21,3a1,1,0,0,1,.93.68L25.72,15H30v2H25a1,1,0,0,1-.95-.68L21,7,12.94,28.35A1,1,0,0,1,12,29Z\"/>",
    "checkmark": "<polygon points=\"13 24 4 15 5.414 13.586 13 21.171 26.586 7.586 28 9 13 24\"/>",
    "renew": "<path d=\"M12,10H6.78A11,11,0,0,1,27,16h2A13,13,0,0,0,6,7.68V4H4v8h8Z\"/><path d=\"M20,22h5.22A11,11,0,0,1,5,16H3a13,13,0,0,0,23,8.32V28h2V20H20Z\"/>",
    "warning--alt": "<path d=\"M16,23a1.5,1.5,0,1,0,1.5,1.5A1.5,1.5,0,0,0,16,23Z\"/> <rect x=\"15\" y=\"12\" width=\"2\" height=\"9\"/> <path d=\"M29,30H3a1,1,0,0,1-.8872-1.4614l13-25a1,1,0,0,1,1.7744,0l13,25A1,1,0,0,1,29,30ZM4.6507,28H27.3493l.002-.0033L16.002,6.1714h-.004L4.6487,27.9967Z\"/>",
    "close": "<polygon points=\"17.4141 16 24 9.4141 22.5859 8 16 14.5859 9.4143 8 8 9.4141 14.5859 16 8 22.5859 9.4143 24 16 17.4141 22.5859 24 24 22.5859 17.4141 16\"/>",
    "undo": "<path d=\"M20,10H7.8149l3.5874-3.5859L10,5,4,11,10,17l1.4023-1.4146L7.8179,12H20a6,6,0,0,1,0,12H12v2h8a8,8,0,0,0,0-16Z\"/>",
    "trash-can": "<rect x=\"12\" y=\"12\" width=\"2\" height=\"12\"/><rect x=\"18\" y=\"12\" width=\"2\" height=\"12\"/><path d=\"M4,6V8H6V28a2,2,0,0,0,2,2H24a2,2,0,0,0,2-2V8h2V6ZM8,28V8H24V28Z\"/><rect x=\"12\" y=\"2\" width=\"8\" height=\"2\"/>",
    "download": "<path d=\"M26,24v4H6V24H4v4H4a2,2,0,0,0,2,2H26a2,2,0,0,0,2-2h0V24Z\"/> <polygon points=\"26 14 24.59 12.59 17 20.17 17 2 15 2 15 20.17 7.41 12.59 6 14 16 24 26 14\"/>",
    "chevron--down": "<polygon points=\"16,22 6,12 7.4,10.6 16,19.2 24.6,10.6 26,12 \"/>",
    "add": "<polygon points=\"17,15 17,8 15,8 15,15 8,15 8,17 15,17 15,24 17,24 17,17 24,17 24,15 \"/>",
    "subtract": "<rect x=\"8\" y=\"15\" width=\"16\" height=\"2\"/>",
}


def carbon_icon(name: str) -> str:
    return ('<svg viewBox="0 0 32 32" fill="currentColor" aria-hidden="true" '
            'focusable="false">' + GEOMETRY[name] + '</svg>')


# Moldura Scan do Figma (325:6044), 40 × 40 dentro da caixa de 42 × 42.
_SCAN = (
    "M 0 11 L 0 5 C 0 1.666667 1.666667 0 5 0 L 11 0 "
    "M 29 0 L 35 0 C 38.333333 0 40 1.666667 40 5 L 40 11 "
    "M 40 29 L 40 35 C 40 38.333333 38.333333 40 35 40 L 29 40 "
    "M 11 40 L 5 40 C 1.666667 40 0 38.333333 0 35 L 0 29"
)


def status_icon(name: str) -> str:
    """Moldura original e glifo Carbon, ambos na cor semântica do estado."""
    transform = {
        "play": "translate(9.66675 10.3335) scale(.666667)",
        "activity": "translate(11.85693 11.85718) scale(.571429)",
        "checkmark": "translate(10.3335 10.47144) scale(.666667)",
    }.get(name, "translate(10.333333 10.333333) scale(.666667)")
    glyph = ('<rect class="n3-scan-line" x="9" y="20" width="24" height="2" rx="1" '
             'fill="currentColor"/>'
             if name == "activity" else f'<g transform="{transform}">{GEOMETRY[name]}</g>')
    return (
        '<svg viewBox="0 0 42 42" fill="currentColor" aria-hidden="true" focusable="false">'
        f'<path d="{_SCAN}" transform="translate(1 1)" fill="none" '
        'stroke="currentColor" stroke-width="1.5"/>'
        + glyph + '</svg>'
    )
