"""The emails ThreatForge sends. Styles are written into the tags, because mail apps ignore the rest."""
from html import escape

INK, BODY, MUTE, LINE, BRAND = '#10192b', '#46536a', '#66738a', '#dfe5ef', '#204fff'
LEVEL_COLORS = {'clean': '#0a7a4b', 'critical': '#c0262d', 'high': '#c0262d'}
UNCLEAR_COLOR = '#9a5b00'
FONT = "font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
MOST_FINDINGS = 5


def level_color(level: str) -> str:
    """Green only for a scan that ran completely and found nothing."""
    return LEVEL_COLORS.get(level, UNCLEAR_COLOR)


def level_text(level: str) -> str:
    return f'{level.capitalize()} risk' if level in ('critical', 'high', 'medium') else level.capitalize()


def page(title: str, text: str, body: str = '', link: str = '', action: str = '', settings: str = '') -> str:
    """One email: a title, a sentence, an optional table and an optional button."""
    button = (
        f'<p style="margin:28px 0 0"><a href="{escape(link)}" style="display:inline-block;padding:11px 18px;'
        f'border-radius:10px;background:{BRAND};color:#ffffff;font-weight:600;text-decoration:none">'
        f'{escape(action)}</a></p>'
    ) if link else ''
    choose = f'<a href="{escape(settings)}" style="color:{MUTE}">Choose which emails you get</a>' if settings else ''
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"></head>'
        f'<body style="margin:0;padding:32px 16px;background:#f4f7fc;{FONT};font-size:15px;line-height:24px;'
        f'color:{BODY}"><div style="max-width:560px;margin:0 auto">'
        f'<p style="margin:0 0 16px;color:{INK};font-size:17px;font-weight:600">ThreatForge</p>'
        f'<div style="padding:28px;border:1px solid {LINE};border-radius:14px;background:#ffffff">'
        f'<h1 style="margin:0 0 8px;color:{INK};font-size:20px;line-height:28px;font-weight:600">{escape(title)}</h1>'
        f'<p style="margin:0">{escape(text)}</p>{body}{button}</div>'
        f'<p style="margin:16px 0 0;color:{MUTE};font-size:13px">{choose}</p></div></body></html>'
    )


def _table(rows: list[tuple[str, str, str]]) -> str:
    """Rows of a label, a value and the color of the value."""
    cells = ''.join(
        f'<tr><td style="padding:10px 12px 10px 0;border-top:1px solid {LINE};color:{BODY};'
        f'overflow-wrap:anywhere">{escape(label)}</td>'
        f'<td style="padding:10px 0;border-top:1px solid {LINE};color:{color};font-weight:600;text-align:right;'
        f'white-space:nowrap">{escape(value)}</td></tr>'
        for label, value, color in rows
    )
    return f'<table role="presentation" style="width:100%;margin-top:20px;border-collapse:collapse">{cells}</table>'


def scan_email(title: str, text: str, findings: list[dict], link: str, settings: str) -> dict:
    """The result of one scan, with its most serious findings."""
    rows = [
        (finding.get('title') or 'Finding', (finding.get('severity') or 'info').capitalize(),
         level_color(finding.get('severity') or 'info'))
        for finding in findings[:MOST_FINDINGS]
    ]
    return {
        'subject': title,
        'html': page(title, text, _table(rows) if rows else '', link, 'Open the result', settings),
    }


def weekly_email(text: str, scans: list[dict], link: str, settings: str) -> dict:
    """The scans of the last seven days."""
    rows = [
        (scan.get('filename') or 'Unknown file', level_text(scan['threat_level']), level_color(scan['threat_level']))
        for scan in scans
    ]
    return {
        'subject': 'Your week in ThreatForge',
        'html': page('Your week in ThreatForge', text, _table(rows) if rows else '', link, 'Open your scans', settings),
    }
