"""
PDF Generator for Hackathon Submission Plan
==========================================
Creates a professional PDF from the markdown plan document
"""

import markdown
import pdfkit
from pathlib import Path
import os

def create_submission_pdf():
    """Convert the markdown plan to a professional PDF"""
    
    # Read the markdown file
    plan_file = Path("HACKATHON_SUBMISSION_PLAN.md")
    
    if not plan_file.exists():
        print("❌ Plan file not found!")
        return False
        
    with open(plan_file, 'r', encoding='utf-8') as f:
        markdown_content = f.read()
    
    # Convert markdown to HTML
    html = markdown.markdown(markdown_content, extensions=['tables', 'toc'])
    
    # Add professional CSS styling
    css_styles = """
    <style>
    body {
        font-family: 'Arial', sans-serif;
        line-height: 1.6;
        color: #333;
        max-width: 800px;
        margin: 0 auto;
        padding: 20px;
    }
    h1 {
        color: #2c3e50;
        border-bottom: 3px solid #3498db;
        padding-bottom: 10px;
    }
    h2 {
        color: #34495e;
        border-left: 4px solid #3498db;
        padding-left: 15px;
        margin-top: 30px;
    }
    h3 {
        color: #2980b9;
        margin-top: 25px;
    }
    table {
        border-collapse: collapse;
        width: 100%;
        margin: 15px 0;
    }
    table, th, td {
        border: 1px solid #ddd;
    }
    th {
        background-color: #3498db;
        color: white;
        padding: 12px;
        text-align: left;
    }
    td {
        padding: 8px 12px;
    }
    tr:nth-child(even) {
        background-color: #f9f9f9;
    }
    .emoji {
        font-size: 1.2em;
    }
    blockquote {
        background-color: #ecf0f1;
        border-left: 5px solid #3498db;
        margin: 15px 0;
        padding: 15px;
        font-style: italic;
    }
    code {
        background-color: #f8f9fa;
        border: 1px solid #e9ecef;
        border-radius: 4px;
        padding: 2px 4px;
        font-family: 'Courier New', monospace;
    }
    pre {
        background-color: #f8f9fa;
        border: 1px solid #e9ecef;
        border-radius: 4px;
        padding: 15px;
        overflow-x: auto;
    }
    ul, ol {
        margin: 10px 0;
        padding-left: 30px;
    }
    li {
        margin: 5px 0;
    }
    .highlight {
        background-color: #fff3cd;
        border: 1px solid #ffeaa7;
        border-radius: 4px;
        padding: 10px;
        margin: 10px 0;
    }
    .success {
        background-color: #d4edda;
        border: 1px solid #00b894;
        border-radius: 4px;
        padding: 10px;
        margin: 10px 0;
    }
    .header-info {
        background-color: #e8f5e8;
        border: 2px solid #27ae60;
        border-radius: 8px;
        padding: 20px;
        margin: 20px 0;
        text-align: center;
    }
    .deadline-alert {
        background-color: #ffebee;
        border: 2px solid #e74c3c;
        border-radius: 8px;
        padding: 15px;
        margin: 20px 0;
        text-align: center;
        font-weight: bold;
    }
    @media print {
        body { font-size: 12px; }
        .page-break { page-break-before: always; }
    }
    </style>
    """
    
    # Combine CSS and HTML
    full_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Hackathon Submission Plan - September 14th</title>
        {css_styles}
    </head>
    <body>
        <div class="deadline-alert">
            🚨 HACKATHON SUBMISSION DEADLINE: SEPTEMBER 14th - 8 DAYS REMAINING! 🚨
        </div>
        {html}
        <div style="text-align: center; margin-top: 50px; font-style: italic; color: #7f8c8d;">
            <p>Generated on {os.popen('date').read().strip()}</p>
            <p>🏆 READY TO WIN THE HACKATHON! 🏆</p>
        </div>
    </body>
    </html>
    """
    
    # PDF options for professional output
    options = {
        'page-size': 'A4',
        'margin-top': '0.75in',
        'margin-right': '0.75in', 
        'margin-bottom': '0.75in',
        'margin-left': '0.75in',
        'encoding': "UTF-8",
        'no-outline': None,
        'enable-local-file-access': None,
        'print-media-type': None,
        'disable-smart-shrinking': None
    }
    
    try:
        # Generate PDF
        output_path = "HACKATHON_SUBMISSION_PLAN.pdf"
        pdfkit.from_string(full_html, output_path, options=options)
        
        print("✅ SUCCESS: PDF created successfully!")
        print(f"📁 Location: {Path(output_path).absolute()}")
        print(f"📄 File size: {os.path.getsize(output_path) / 1024:.1f} KB")
        
        return True
        
    except Exception as e:
        print(f"❌ Error creating PDF: {e}")
        print("💡 Tip: Install wkhtmltopdf for PDF generation")
        print("   - macOS: brew install wkhtmltopdf")
        print("   - Ubuntu: sudo apt-get install wkhtmltopdf")
        
        # Fallback: Create HTML version
        html_output = "HACKATHON_SUBMISSION_PLAN.html"
        with open(html_output, 'w', encoding='utf-8') as f:
            f.write(full_html)
        
        print(f"✅ Fallback: HTML version created at {html_output}")
        return False

if __name__ == "__main__":
    print("🏆 Hackathon Submission Plan - PDF Generator")
    print("=" * 50)
    create_submission_pdf()