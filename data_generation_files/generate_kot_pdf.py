import markdown
from xhtml2pdf import pisa

with open(r"c:\Users\admin\.gemini\antigravity\brain\8f792ea3-33b5-4c90-a358-b71990593ed4\kot_frontend_guide.md", "r", encoding="utf-8") as f:
    md_text = f.read()

html_body = markdown.markdown(md_text, extensions=['fenced_code', 'codehilite'])

html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
    @page {{ size: a4; margin: 2cm; }}
    body {{ font-family: Helvetica, Arial, sans-serif; color: #333; line-height: 1.5; }}
    h1 {{ color: #f97316; font-size: 24px; border-bottom: 2px solid #f97316; padding-bottom: 10px; margin-bottom: 20px; }}
    h2 {{ color: #1e293b; font-size: 18px; margin-top: 30px; }}
    h3 {{ color: #334155; font-size: 16px; margin-top: 20px; }}
    p, li {{ font-size: 12px; margin-bottom: 10px; }}
    code {{ background-color: #f1f5f9; padding: 2px 4px; font-family: monospace; color: #e11d48; font-size: 11px; }}
    pre {{ background-color: #1e293b; padding: 10px; border-radius: 4px; }}
    pre code {{ background-color: transparent; color: #f8fafc; font-size: 10px; }}
</style>
</head>
<body>
{html_body}
</body>
</html>
"""

with open(r"c:\Users\admin\Desktop\Personal\Projects\POS App\Phase 1\pos\KOT_Frontend_Integration_Guide.pdf", "w+b") as result_file:
    pisa.CreatePDF(html, dest=result_file)
