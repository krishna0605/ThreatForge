"""The emails ThreatForge sends. Styles are written into the tags, because mail apps ignore the rest."""
from html import escape

INK, BODY, MUTE, LINE, BRAND = '#10192b', '#46536a', '#66738a', '#dfe5ef', '#204fff'
LEVEL_COLORS = {'clean': '#0a7a4b', 'critical': '#c0262d', 'high': '#c0262d'}
UNCLEAR_COLOR = '#9a5b00'
FONT = "font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
MOST_FINDINGS = 5


def level_color(level: str) -> str:
    """Green only for a scan that ran completely and found nothing."""
    if level == 'clean':
        return '#22c55e'
    return '#ef4444' if level in ('critical', 'high') else '#f59e0b'


def scan_complete_email(scan_id: str, filename: str, total_findings: int,
                        threat_level: str, duration_seconds: float) -> dict:
    """Generate scan completion email content."""
    color = level_color(threat_level)
    if threat_level == 'incomplete':
        status = 'INCOMPLETE, SOME CHECKS COULD NOT RUN'
    else:
        status = f'{threat_level.upper()}, {total_findings} FINDING(S)'

    mins = int(duration_seconds // 60)
    secs = int(duration_seconds % 60)
    duration = f'{mins}m {secs}s' if mins > 0 else f'{secs}s'

    content = f"""
    <div style="margin-bottom:24px;">
      <span style="display:inline-block;padding:4px 12px;background:{color}20;color:{color};font-size:11px;letter-spacing:2px;font-weight:bold;border:1px solid {color}40;">
        ✓ SCAN COMPLETE
      </span>
    </div>

    <p style="color:#d1d5db;font-size:13px;line-height:1.6;margin:0 0 16px;">
      Your file scan has completed processing. Here's a summary:
    </p>

    <table style="width:100%;border-collapse:collapse;">
      <tr style="background:#0d1117;">
        <td style="padding:10px 12px;color:#6b7280;font-size:10px;letter-spacing:1px;">FILE</td>
        <td style="padding:10px 12px;color:#fff;font-size:12px;">{escape(filename)}</td>
      </tr>
      <tr>
        <td style="padding:10px 12px;color:#6b7280;font-size:10px;letter-spacing:1px;">SCAN ID</td>
        <td style="padding:10px 12px;color:#9ca3af;font-size:11px;font-family:monospace;">{scan_id[:8]}...</td>
      </tr>
      <tr style="background:#0d1117;">
        <td style="padding:10px 12px;color:#6b7280;font-size:10px;letter-spacing:1px;">DURATION</td>
        <td style="padding:10px 12px;color:#9ca3af;font-size:12px;">{duration}</td>
      </tr>
      <tr>
        <td style="padding:10px 12px;color:#6b7280;font-size:10px;letter-spacing:1px;">RESULT</td>
        <td style="padding:10px 12px;">
          <span style="color:{color};font-weight:bold;font-size:13px;">{status}</span>
        </td>
      </tr>
    </table>
    """

    return {
        'subject': f'Scan complete: {filename} — {status}',
        'html': _base_wrapper(content),
    }


def weekly_digest_email(total_scans: int, total_threats: int,
                        critical_count: int, high_count: int,
                        recent_scans: list) -> dict:
    """Generate weekly digest email content."""
    scans_html = ''
    for s in recent_scans[:10]:
        sev = s.get('threat_level') or 'not rated'
        color = level_color(sev)
        scans_html += f"""
        <tr>
          <td style="padding:6px 12px;border-bottom:1px solid #1f2937;color:#d1d5db;font-size:11px;">{escape(s.get('filename') or 'Unknown')}</td>
          <td style="padding:6px 12px;border-bottom:1px solid #1f2937;">
            <span style="color:{color};font-size:10px;font-weight:bold;">{sev.upper()}</span>
          </td>
          <td style="padding:6px 12px;border-bottom:1px solid #1f2937;color:#6b7280;font-size:10px;">{s.get('created_at', '')[:10]}</td>
        </tr>"""

    content = f"""
    <div style="margin-bottom:24px;">
      <span style="display:inline-block;padding:4px 12px;background:#3b82f620;color:#3b82f6;font-size:11px;letter-spacing:2px;font-weight:bold;border:1px solid #3b82f640;">
        📊 WEEKLY SECURITY DIGEST
      </span>
    </div>

    <p style="color:#d1d5db;font-size:13px;line-height:1.6;margin:0 0 24px;">
      Here's your security summary for the past 7 days.
    </p>

    <!-- Stats Grid -->
    <table style="width:100%;border-collapse:collapse;margin-bottom:24px;">
      <tr>
        <td style="width:25%;padding:16px;text-align:center;background:#0d1117;border:1px solid #1f2937;">
          <div style="color:#3b82f6;font-size:24px;font-weight:bold;">{total_scans}</div>
          <div style="color:#6b7280;font-size:9px;letter-spacing:2px;margin-top:4px;">SCANS</div>
        </td>
        <td style="width:25%;padding:16px;text-align:center;background:#0d1117;border:1px solid #1f2937;">
          <div style="color:#f59e0b;font-size:24px;font-weight:bold;">{total_threats}</div>
          <div style="color:#6b7280;font-size:9px;letter-spacing:2px;margin-top:4px;">THREATS</div>
        </td>
        <td style="width:25%;padding:16px;text-align:center;background:#0d1117;border:1px solid #1f2937;">
          <div style="color:#ef4444;font-size:24px;font-weight:bold;">{critical_count}</div>
          <div style="color:#6b7280;font-size:9px;letter-spacing:2px;margin-top:4px;">CRITICAL</div>
        </td>
        <td style="width:25%;padding:16px;text-align:center;background:#0d1117;border:1px solid #1f2937;">
          <div style="color:#f97316;font-size:24px;font-weight:bold;">{high_count}</div>
          <div style="color:#6b7280;font-size:9px;letter-spacing:2px;margin-top:4px;">HIGH</div>
        </td>
      </tr>
    </table>

    <h3 style="color:#fff;font-size:11px;letter-spacing:2px;margin:0 0 12px;">RECENT SCANS</h3>
    <table style="width:100%;border-collapse:collapse;">
      <tr style="background:#0d1117;">
        <th style="padding:8px 12px;text-align:left;color:#6b7280;font-size:9px;letter-spacing:1px;">FILE</th>
        <th style="padding:8px 12px;text-align:left;color:#6b7280;font-size:9px;letter-spacing:1px;">STATUS</th>
        <th style="padding:8px 12px;text-align:left;color:#6b7280;font-size:9px;letter-spacing:1px;">DATE</th>
      </tr>
      {scans_html}
    </table>
    """

    return {
        'subject': f'ThreatForge Weekly Digest — {total_scans} scans, {total_threats} threats',
        'html': _base_wrapper(content),
    }
