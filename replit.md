# PDF Filler Backend for Typeform

## Overview
A Flask-based web application that receives Typeform webhook payloads and fills California Court Fee Waiver (FW-001) PDF forms. The app provides both a web UI for manual form filling and a webhook endpoint for automated Typeform integrations.

## Project Structure
```
├── main.py              # Flask application with PDF filling logic
├── template.pdf         # California FW-001 court form template
├── templates/
│   └── index.html       # Web UI for manual form filling
├── filled_pdfs/         # Output directory for generated PDFs
├── requirements.txt     # Python dependencies
├── sample_payload.json  # Example Typeform webhook payload
└── sample_payload_hardship.json  # Example hardship payload
```

## Key Components

### Flask Routes
- `GET /` - Web UI form for manual data entry
- `POST /webhook` - Typeform webhook endpoint
- `GET /api` - API information
- `GET /health` - Health check
- `GET /fields` - List PDF template fields
- `GET /download/<filename>` - Download filled PDF
- `POST /test` - Test endpoint for direct field filling

### PDF Processing
Uses pypdf library to:
1. Extract form field names from PDF templates
2. Map Typeform answers to PDF field names
3. Fill text fields and checkboxes
4. Generate output PDFs

### Field Mapping
The `FIELD_MAPPING` dictionary maps Typeform question refs to PDF form field names. The `BENEFIT_CHECKBOXES` dictionary handles multiple-choice benefit selections.

## Running the Application
The Flask server runs on `0.0.0.0:5000` with debug mode enabled.

## Dependencies
- flask >= 2.3.0
- pypdf >= 4.0.0
- cryptography >= 3.1
