import markdown
from xhtml2pdf import pisa

# Read markdown file
with open(r'c:\Users\admin\.gemini\antigravity\brain\8f792ea3-33b5-4c90-a358-b71990593ed4\ai_menu_import_guide.md', 'r', encoding='utf-8') as f:
    md_content = f.read()

# Convert markdown to html
html_content = markdown.markdown(md_content, extensions=['tables', 'fenced_code'])

# Add some basic CSS styling for the PDF
styled_html = f"""
<html>
<head>
<style>
    @page {{
        margin: 2cm;
    }}
    body {{
        font-family: Helvetica, Arial, sans-serif;
        color: #333333;
        line-height: 1.5;
    }}
    h1, h2, h3 {{
        color: #1a56db;
    }}
    h1 {{ border-bottom: 2px solid #1a56db; padding-bottom: 5px; }}
    h2 {{ border-bottom: 1px solid #e5e7eb; padding-bottom: 5px; margin-top: 20px; }}
    code {{
        background-color: #f3f4f6;
        padding: 2px 4px;
        border-radius: 4px;
        font-family: "Courier New", Courier, monospace;
        font-size: 12px;
    }}
    pre {{
        background-color: #f8fafc;
        padding: 10px;
        border: 1px solid #e2e8f0;
        border-radius: 5px;
        white-space: pre-wrap;
    }}
    pre code {{
        background-color: transparent;
        padding: 0;
    }}
    table {{
        width: 100%;
        border-collapse: collapse;
        margin-top: 10px;
        margin-bottom: 20px;
    }}
    th, td {{
        border: 1px solid #d1d5db;
        padding: 8px;
        text-align: left;
    }}
    th {{
        background-color: #f3f4f6;
        font-weight: bold;
    }}
</style>
</head>
<body>
{html_content}
</body>
</html>
"""

# Write to PDF
output_filename = "AI_Menu_Import_Frontend_Guide.pdf"
with open(output_filename, "wb") as result_file:
    pisa_status = pisa.CreatePDF(
        styled_html,
        dest=result_file
    )

print(f"PDF generated: {output_filename}")
