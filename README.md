# PDF Filler Backend for Typeform Legal Interviews

A Flask application that receives Typeform webhook payloads and automatically fills PDF court forms with the submitted data.

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Add Your PDF Template

Place your fillable PDF form in the project root as `template.pdf`.

### 3. Discover PDF Field Names

Run the inspector to see all form fields in your PDF:

```bash
python inspect_pdf.py template.pdf
```

This outputs:
- All field names organized by type (text, checkbox, dropdown)
- A ready-to-use `FIELD_MAPPING` dictionary you can copy into `main.py`

### 4. Configure Field Mapping

Edit `main.py` and update the `FIELD_MAPPING` dictionary to map your Typeform question refs to PDF field names:

```python
FIELD_MAPPING = {
    # Typeform 'ref' tag  -> PDF field name
    "plaintiff_name":     "PlaintiffName_Text",
    "filing_date":        "FilingDate_Text",
    "jury_demand":        "JuryDemand_Checkbox",
}
```

### 5. Run the Server

```bash
python main.py
```

Server starts at `http://localhost:5000`

### 6. Configure Typeform Webhook

In your Typeform:
1. Go to **Connect** → **Webhooks**
2. Add your server URL: `https://your-server.com/webhook`
3. Enable the webhook

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Health check and API info |
| `/webhook` | POST | Receive Typeform webhooks |
| `/fields` | GET | List all PDF template fields |
| `/test` | POST | Test PDF filling with direct data |
| `/download/<filename>` | GET | Download a filled PDF |

## Setting Up Typeform Questions

For the mapping to work, set **ref** tags on your Typeform questions:

1. In Typeform, click on a question
2. Open question settings (gear icon)
3. Under **Question reference**, set a memorable ref like `plaintiff_name`
4. Use this ref in `FIELD_MAPPING`

## Testing

### Test with Direct Data

```bash
curl -X POST http://localhost:5000/test \
  -H "Content-Type: application/json" \
  -d '{"PlaintiffName_Text": "John Doe", "FilingDate_Text": "2024-01-15"}'
```

### Test with Sample Typeform Payload

```bash
curl -X POST http://localhost:5000/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "event_type": "form_response",
    "form_response": {
      "token": "test123",
      "answers": [
        {
          "field": {"ref": "plaintiff_name"},
          "type": "text",
          "text": "Jane Smith"
        },
        {
          "field": {"ref": "filing_date"},
          "type": "date",
          "date": "2024-03-15"
        }
      ]
    }
  }'
```

## Typeform Answer Types Supported

| Type | Extraction |
|------|------------|
| `text` | Direct text value |
| `email` | Email string |
| `number` | Converted to string |
| `boolean` | True/False (for checkboxes) |
| `date` | Date string |
| `choice` | Selected label |
| `choices` | Comma-separated labels |
| `phone_number` | Phone string |
| `url` | URL string |

## PDF Checkbox Handling

For checkboxes, use boolean values from Typeform yes/no questions:

```python
FIELD_MAPPING = {
    "jury_demand": "JuryDemand_Checkbox",  # Boolean → checkbox
}
```

Values that activate a checkbox:
- `True`
- `"Yes"`
- `"On"`
- `"1"` or `1`

## Output

Filled PDFs are saved to the `filled_pdfs/` directory with filenames like:
```
output_20240315_143022_abc12def.pdf
```

## Troubleshooting

### "No answers extracted from payload"
- Ensure your Typeform questions have `ref` tags set
- Check the server logs to see the raw payload

### "No field mappings matched"
- Run `python inspect_pdf.py` to see actual PDF field names
- Update `FIELD_MAPPING` with correct field names
- Typeform refs are case-sensitive

### "PDF has no form fields"
- Your PDF may be flattened (not editable)
- Use Adobe Acrobat or LibreOffice to add form fields
- Ensure you have the original editable version

### Fields not visible in output PDF
- The `NeedAppearances` flag is set automatically
- Some PDF viewers require clicking into fields
- Try opening in Adobe Acrobat Reader

## File Structure

```
├── main.py              # Flask application
├── inspect_pdf.py       # PDF field discovery tool
├── template.pdf         # Your PDF template (add this)
├── requirements.txt     # Python dependencies
├── filled_pdfs/         # Output directory (created automatically)
└── README.md
```

## Production Deployment

For production (e.g., on Replit, Railway, Heroku):

1. Set `debug=False` in `main.py`
2. Use a production WSGI server:
   ```bash
   pip install gunicorn
   gunicorn main:app
   ```
3. Set up HTTPS (required for Typeform webhooks)
4. Consider adding webhook signature verification for security

