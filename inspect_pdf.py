#!/usr/bin/env python3
"""
PDF Field Inspector
===================
Utility script to discover and list all form field names in a PDF.
Run this to find the exact field names you need for your FIELD_MAPPING.

Usage:
    python inspect_pdf.py                    # Inspect 'template.pdf'
    python inspect_pdf.py my_form.pdf        # Inspect a specific PDF
    python inspect_pdf.py -v my_form.pdf     # Verbose output with field properties
"""

import sys
import os
from pypdf import PdfReader


def inspect_pdf_fields(pdf_path: str, verbose: bool = False) -> None:
    """
    Print all form field names and details from a PDF.
    
    Args:
        pdf_path: Path to the PDF file
        verbose: If True, print additional field properties
    """
    if not os.path.exists(pdf_path):
        print(f"❌ Error: File not found: {pdf_path}")
        sys.exit(1)
    
    print("=" * 70)
    print(f"📄 PDF Field Inspector")
    print(f"📁 File: {pdf_path}")
    print("=" * 70)
    
    try:
        reader = PdfReader(pdf_path)
    except Exception as e:
        print(f"❌ Error reading PDF: {e}")
        sys.exit(1)
    
    # Get form fields
    fields = reader.get_fields()
    
    if fields is None or len(fields) == 0:
        print("\n⚠️  This PDF has no interactive form fields.")
        print("   The PDF may have been flattened or is not a fillable form.")
        print("\n💡 Tips:")
        print("   - Use Adobe Acrobat to add form fields")
        print("   - Use open-source tools like LibreOffice Draw")
        print("   - Ensure you're using the original editable version")
        return
    
    print(f"\n✅ Found {len(fields)} form field(s)\n")
    print("-" * 70)
    
    # Field type mappings
    field_types = {
        "/Tx": "Text Field",
        "/Btn": "Button/Checkbox/Radio",
        "/Ch": "Choice (Dropdown/List)",
        "/Sig": "Signature"
    }
    
    # Collect fields for sorting
    fields_data = []
    
    for field_name, field_obj in fields.items():
        # Get field type
        field_type = field_obj.get("/FT", "Unknown")
        type_desc = field_types.get(str(field_type), str(field_type))
        
        # Get current value
        value = field_obj.get("/V", "")
        if value:
            value = str(value)
        
        # Get tooltip/alternate name
        tooltip = field_obj.get("/TU", "")
        
        # Get options for choice fields
        options = field_obj.get("/Opt", [])
        
        fields_data.append({
            "name": field_name,
            "type": type_desc,
            "type_raw": str(field_type),
            "value": value,
            "tooltip": str(tooltip) if tooltip else "",
            "options": options,
            "field_obj": field_obj
        })
    
    # Sort by field name
    fields_data.sort(key=lambda x: x["name"].lower())
    
    # Categorize fields
    text_fields = []
    checkbox_fields = []
    choice_fields = []
    other_fields = []
    
    for f in fields_data:
        if "Text" in f["type"]:
            text_fields.append(f)
        elif "Button" in f["type"] or "Checkbox" in f["type"]:
            checkbox_fields.append(f)
        elif "Choice" in f["type"]:
            choice_fields.append(f)
        else:
            other_fields.append(f)
    
    def print_field(f, index):
        print(f"\n  [{index}] {f['name']}")
        print(f"      Type: {f['type']}")
        if f['value']:
            print(f"      Current Value: {f['value']}")
        
        if verbose:
            if f['tooltip']:
                print(f"      Tooltip: {f['tooltip']}")
            if f['options']:
                print(f"      Options: {f['options']}")
    
    index = 1
    
    if text_fields:
        print("\n📝 TEXT FIELDS:")
        print("-" * 40)
        for f in text_fields:
            print_field(f, index)
            index += 1
    
    if checkbox_fields:
        print("\n☑️  CHECKBOXES / RADIO BUTTONS:")
        print("-" * 40)
        for f in checkbox_fields:
            print_field(f, index)
            index += 1
    
    if choice_fields:
        print("\n📋 DROPDOWN / CHOICE FIELDS:")
        print("-" * 40)
        for f in choice_fields:
            print_field(f, index)
            index += 1
    
    if other_fields:
        print("\n📦 OTHER FIELDS:")
        print("-" * 40)
        for f in other_fields:
            print_field(f, index)
            index += 1
    
    # Print summary for easy copying
    print("\n" + "=" * 70)
    print("📋 FIELD NAMES FOR COPY/PASTE INTO FIELD_MAPPING:")
    print("=" * 70)
    print("\nFIELD_MAPPING = {")
    for f in fields_data:
        # Suggest a Typeform ref name based on the PDF field name
        suggested_ref = f["name"].lower().replace(" ", "_").replace("-", "_")
        suggested_ref = "".join(c for c in suggested_ref if c.isalnum() or c == "_")
        print(f'    "{suggested_ref}": "{f["name"]}",')
    print("}")
    
    print("\n" + "=" * 70)
    print("💡 USAGE TIPS:")
    print("=" * 70)
    print("""
1. Copy the FIELD_MAPPING dictionary above into main.py

2. Replace the suggested Typeform ref names (left side) with your actual
   Typeform question 'ref' values. Set these in Typeform's question settings.

3. For checkboxes, the value should be True/False or "Yes"/"Off"

4. Test with the /test endpoint:
   curl -X POST http://localhost:5000/test \\
     -H "Content-Type: application/json" \\
     -d '{"FieldName1": "Value1", "FieldName2": "Value2"}'

5. After filling, check the output PDF in the 'filled_pdfs' folder.
""")


if __name__ == "__main__":
    # Parse arguments
    verbose = False
    pdf_file = "template.pdf"
    
    args = sys.argv[1:]
    
    if "-h" in args or "--help" in args:
        print(__doc__)
        sys.exit(0)
    
    if "-v" in args or "--verbose" in args:
        verbose = True
        args = [a for a in args if a not in ["-v", "--verbose"]]
    
    if args:
        pdf_file = args[0]
    
    inspect_pdf_fields(pdf_file, verbose=verbose)
