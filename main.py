"""
PDF Filler Backend for Typeform Legal Interview
================================================
Receives Typeform webhook payloads, extracts answers, and fills PDF court forms.
"""

import os
import json
from datetime import datetime
from flask import Flask, request, jsonify, send_file, render_template
from pypdf import PdfReader, PdfWriter
from pypdf.constants import AnnotationDictionaryAttributes

app = Flask(__name__, template_folder='templates')

# =============================================================================
# CONFIGURATION
# =============================================================================

TEMPLATE_PDF = "template.pdf"
OUTPUT_DIR = "filled_pdfs"

# Ensure output directory exists
os.makedirs(OUTPUT_DIR, exist_ok=True)

# =============================================================================
# FIELD MAPPING - California Fee Waiver (FW-001)
# =============================================================================
# Maps Typeform question refs to PDF form field names.
# Set these exact "ref" values in your Typeform question settings.
#
# IMPORTANT: When building your Typeform, set the "ref" for each question
# to match the keys below (left side of the colon).

FIELD_MAPPING = {
    # =========================================================================
    # SECTION 1: CLAIMANT INFORMATION (Required for everyone)
    # =========================================================================
    "full_name":                "FW-001[0].Page1[0].List1[0].item1[0].PetitionerName1[0]",
    "street_address":           "FW-001[0].Page1[0].List1[0].item1[0].PetitionerStrAddress[0]",
    "city":                     "FW-001[0].Page1[0].List1[0].item1[0].PetitionerCity[0]",
    "state":                    "FW-001[0].Page1[0].List1[0].item1[0].PetitionerState[0]",
    "zip_code":                 "FW-001[0].Page1[0].List1[0].item1[0].PetitionerZip[0]",
    "phone_number":             "FW-001[0].Page1[0].List1[0].item1[0].PetitionerTel[0]",
    "case_number":              "FW-001[0].Page1[0].RightCaption[0].CaseNumber[0]",
    "case_name":                "FW-001[0].Page1[0].RightCaption[0].CaseName[0]",
    "court_name":               "FW-001[0].Page1[0].RightCaption[0].CourtInfo[0]",
    
    # Employment info
    "job_title":                "FW-001[0].Page1[0].List2[0].item2[0].PetitionerJobTitle[0]",
    "employer_name":            "FW-001[0].Page1[0].List2[0].item2[0].PetitionerEmployerName[0]",
    "employer_address":         "FW-001[0].Page1[0].List2[0].item2[0].PetitionerEmployerAdd[0]",
    
    # Lawyer info (conditional - if has_lawyer is Yes)
    "lawyer_info":              "FW-001[0].Page1[0].List3[0].PetitionerLawyerInfo[0]",
    
    # =========================================================================
    # SECTION 2: QUALIFICATION METHOD (The "Logic Jump")
    # These are radio buttons - only ONE should be checked based on user choice
    # =========================================================================
    # Option A: Public Benefits
    "qualifies_public_benefits":    "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitReceived[0]",
    # Option B: Low Income (below poverty limit)
    "qualifies_low_income":         "FW-001[0].Page1[0].List5[0].Lib[0].GrossMonthIncomeLess[0]",
    # Option C: Financial Hardship (insufficient income)
    "qualifies_hardship":           "FW-001[0].Page1[0].List5[0].Lic[0].IncomeInsufficientRequest[0]",
    
    # =========================================================================
    # GROUP A: PUBLIC BENEFITS CHECKBOXES
    # (Show only if qualification_method = "public_benefits")
    # =========================================================================
    "benefit_medical":          "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitMediCal[0]",
    "benefit_food_stamps":      "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitSNAP[0]",
    "benefit_ssi":              "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitSSI[0]",
    "benefit_ssp":              "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitSSP[0]",
    "benefit_county_relief":    "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitCtyGA[0]",
    "benefit_ihss":             "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitIHHS[0]",
    "benefit_calworks":         "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitCalWORKSTANF[0]",
    "benefit_capi":             "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitCAPI11[0]",
    
    # =========================================================================
    # GROUP B & C: INCOME INFORMATION (Sections 7, 8, 9)
    # (Show for low_income or hardship paths)
    # =========================================================================
    # Section 7: Income fluctuation
    "income_fluctuates":        "FW-001[0].Page2[0].List7[0].item7[0].IncomeFluctuates[0]",
    
    # Section 8: Your gross monthly income (up to 4 sources)
    "income_source_1":          "FW-001[0].Page2[0].List8[0].Lia[0].IncomeSource1[0]",
    "income_amount_1":          "FW-001[0].Page2[0].List8[0].Lia[0].IncomeAmount1[0]",
    "income_source_2":          "FW-001[0].Page2[0].List8[0].Lia[0].IncomeSource2[0]",
    "income_amount_2":          "FW-001[0].Page2[0].List8[0].Lia[0].IncomeAmount2[0]",
    "income_source_3":          "FW-001[0].Page2[0].List8[0].Lia[0].IncomeSource3[0]",
    "income_amount_3":          "FW-001[0].Page2[0].List8[0].Lia[0].IncomeAmount3[0]",
    "income_source_4":          "FW-001[0].Page2[0].List8[0].Lia[0].IncomeSource4[0]",
    "income_amount_4":          "FW-001[0].Page2[0].List8[0].Lia[0].IncomeAmount4[0]",
    "total_monthly_income":     "FW-001[0].Page2[0].List8[0].Lib[0].TotalIncome[0]",
    
    # Section 9: Household member income (up to 4 members)
    "household_name_1":         "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeName1[0]",
    "household_age_1":          "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeAge1[0]",
    "household_relationship_1": "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeRel1[0]",
    "household_income_1":       "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeAmount1[0]",
    "household_name_2":         "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeName2[0]",
    "household_age_2":          "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeAge2[0]",
    "household_relationship_2": "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeRel2[0]",
    "household_income_2":       "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeAmount2[0]",
    "household_name_3":         "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeName3[0]",
    "household_age_3":          "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeAge3[0]",
    "household_relationship_3": "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeRel3[0]",
    "household_income_3":       "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeAmount3[0]",
    "household_name_4":         "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeName4[0]",
    "household_age_4":          "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeAge4[0]",
    "household_relationship_4": "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeRel4[0]",
    "household_income_4":       "FW-001[0].Page2[0].List9[0].Lia[0].HouseholdIncomeAmount4[0]",
    "household_total_income":   "FW-001[0].Page2[0].List9[0].Lib[0].HouseholdTotalncome[0]",
    "total_all_income":         "FW-001[0].Page2[0].List9[0].Lib[0].TotalAllIncome[0]",
    
    # =========================================================================
    # GROUP C: FINANCIAL HARDSHIP - ASSETS (Section 10)
    # (Show only for hardship path)
    # =========================================================================
    # 10a: Cash
    "cash_amount":              "FW-001[0].Page2[0].List10[0].Lia[0].Cash[0]",
    
    # 10b: Bank accounts (up to 3)
    "bank_name_1":              "FW-001[0].Page2[0].List10[0].Lib[0].FinanialAccountName1[0]",
    "bank_amount_1":            "FW-001[0].Page2[0].List10[0].Lib[0].FinancialAccountAmount1[0]",
    "bank_name_2":              "FW-001[0].Page2[0].List10[0].Lib[0].FinanialAccountName2[0]",
    "bank_amount_2":            "FW-001[0].Page2[0].List10[0].Lib[0].FinancialAccountAmount2[0]",
    "bank_name_3":              "FW-001[0].Page2[0].List10[0].Lib[0].FinanialAccountName3[0]",
    "bank_amount_3":            "FW-001[0].Page2[0].List10[0].Lib[0].FinancialAccountAmount3[0]",
    
    # 10c: Vehicles (up to 3)
    "vehicle_1":                "FW-001[0].Page2[0].List10[0].Lic[0].VehicleMakeYr1[0]",
    "vehicle_value_1":          "FW-001[0].Page2[0].List10[0].Lic[0].VehicleFairMarketVal1[0]",
    "vehicle_owed_1":           "FW-001[0].Page2[0].List10[0].Lic[0].VehicleAmountOwed1[0]",
    "vehicle_2":                "FW-001[0].Page2[0].List10[0].Lic[0].VehicleMakeYr2[0]",
    "vehicle_value_2":          "FW-001[0].Page2[0].List10[0].Lic[0].VehicleFairMarketVal2[0]",
    "vehicle_owed_2":           "FW-001[0].Page2[0].List10[0].Lic[0].VehicleAmountOwed2[0]",
    "vehicle_3":                "FW-001[0].Page2[0].List10[0].Lic[0].VehicleMakeYr3[0]",
    "vehicle_value_3":          "FW-001[0].Page2[0].List10[0].Lic[0].VehicleFairMarketVal3[0]",
    "vehicle_owed_3":           "FW-001[0].Page2[0].List10[0].Lic[0].VehicleAmountOwed3[0]",
    
    # 10d: Real estate (up to 2)
    "real_estate_address_1":    "FW-001[0].Page2[0].List10[0].Lid[0].RealEstateAdd1[0]",
    "real_estate_value_1":      "FW-001[0].Page2[0].List10[0].Lid[0].RealEstateFairMarketVal1[0]",
    "real_estate_owed_1":       "FW-001[0].Page2[0].List10[0].Lid[0].RealEstateAmountOwed1[0]",
    "real_estate_address_2":    "FW-001[0].Page2[0].List10[0].Lid[0].RealEstateAdd2[0]",
    "real_estate_value_2":      "FW-001[0].Page2[0].List10[0].Lid[0].RealEstateFairMarketVal2[0]",
    "real_estate_owed_2":       "FW-001[0].Page2[0].List10[0].Lid[0].RealEstateAmountOwed2[0]",
    
    # 10e: Other property (up to 2)
    "other_property_desc_1":    "FW-001[0].Page2[0].List10[0].Lie[0].OtherPropertyDesc1[0]",
    "other_property_value_1":   "FW-001[0].Page2[0].List10[0].Lie[0].OtherPropertyFairMarketVal1[0]",
    "other_property_owed_1":    "FW-001[0].Page2[0].List10[0].Lie[0].OtherPropertyAmountOwed1[0]",
    "other_property_desc_2":    "FW-001[0].Page2[0].List10[0].Lie[0].OtherPropertyDesc2[0]",
    "other_property_value_2":   "FW-001[0].Page2[0].List10[0].Lie[0].OtherPropertyFairMarketVal2[0]",
    "other_property_owed_2":    "FW-001[0].Page2[0].List10[0].Lie[0].OtherPropertyAmountOwed2[0]",
    
    # =========================================================================
    # GROUP C: FINANCIAL HARDSHIP - MONTHLY EXPENSES (Section 11)
    # =========================================================================
    "expense_rent":             "FW-001[0].Page2[0].List11[0].Lib[0].ExpenseHousing[0]",
    "expense_food":             "FW-001[0].Page2[0].List11[0].Lic[0].ExpenseFoodSupplies[0]",
    "expense_utilities":        "FW-001[0].Page2[0].List11[0].Lid[0].ExpenseUtilitiesPhone[0]",
    "expense_clothing":         "FW-001[0].Page2[0].List11[0].Lie[0].ExpenseClothes[0]",
    "expense_laundry":          "FW-001[0].Page2[0].List11[0].Lif[0].ExpenseLaundry[0]",
    "expense_medical":          "FW-001[0].Page2[0].List11[0].Lig[0].ExpenseMedicalDental[0]",
    "expense_insurance":        "FW-001[0].Page2[0].List11[0].Lih[0].ExpenseInsurance[0]",
    "expense_childcare":        "FW-001[0].Page2[0].List11[0].Lii[0].ExpenseSchoolChildCare[0]",
    "expense_support":          "FW-001[0].Page2[0].List11[0].Lij[0].ExpenseSupport[0]",
    "expense_transportation":   "FW-001[0].Page2[0].List11[0].Lik[0].ExpenseTransportation[0]",
    
    # Installment payments (up to 3 creditors)
    "installment_to_1":         "FW-001[0].Page2[0].List11[0].Lil[0].InstallmentPaymentTo1[0]",
    "installment_amount_1":     "FW-001[0].Page2[0].List11[0].Lil[0].InstallmentPaymentAmount1[0]",
    "installment_to_2":         "FW-001[0].Page2[0].List11[0].Lil[0].InstallmentPaymentTo2[0]",
    "installment_amount_2":     "FW-001[0].Page2[0].List11[0].Lil[0].InstallmentPaymentAmount2[0]",
    "installment_to_3":         "FW-001[0].Page2[0].List11[0].Lil[0].InstallmentPaymentTo3[0]",
    "installment_amount_3":     "FW-001[0].Page2[0].List11[0].Lil[0].InstallmentPaymentAmount3[0]",
    
    "expense_wage_withholding": "FW-001[0].Page2[0].List11[0].Lim[0].EarningsWithholding[0]",
    "total_monthly_expenses":   "FW-001[0].Page2[0].List11[0].Total[0].Totalmonthlyexpenses[0]",
    
    # =========================================================================
    # SIGNATURE SECTION (Required for everyone)
    # =========================================================================
    "signature_name":           "FW-001[0].Page1[0].Sign[0].PetitionerName[0]",
    "signature_date":           "FW-001[0].Page1[0].Sign[0].SigDate[0]",
    
    # Page 2 header (auto-populated from page 1 data)
    "page2_name":               "FW-001[0].Page2[0].pXCaption[0].PetitionerName1[0]",
    "page2_case_number":        "FW-001[0].Page2[0].pXCaption[0].CaseNumber[0]",
}


# =============================================================================
# BENEFIT CHECKBOX MAPPING (for multiple choice benefits question)
# =============================================================================
# Maps Typeform choice labels to PDF checkbox field names
BENEFIT_CHECKBOXES = {
    "Medi-Cal":                 "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitMediCal[0]",
    "Food Stamps (CalFresh)":   "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitSNAP[0]",
    "Food Stamps":              "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitSNAP[0]",
    "CalFresh":                 "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitSNAP[0]",
    "SSI":                      "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitSSI[0]",
    "SSI / SSP":                "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitSSI[0]",
    "SSP":                      "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitSSP[0]",
    "County Relief / General Assistance": "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitCtyGA[0]",
    "County Relief":            "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitCtyGA[0]",
    "General Assistance":       "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitCtyGA[0]",
    "IHSS":                     "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitIHHS[0]",
    "IHSS (In-Home Supportive Services)": "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitIHHS[0]",
    "In-Home Supportive Services": "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitIHHS[0]",
    "CalWORKS":                 "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitCalWORKSTANF[0]",
    "CalWORKS / Tribal TANF":   "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitCalWORKSTANF[0]",
    "Tribal TANF":              "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitCalWORKSTANF[0]",
    "CAPI":                     "FW-001[0].Page1[0].List5[0].Lia[0].PublicBenefitCAPI11[0]",
}


# =============================================================================
# PDF UTILITIES
# =============================================================================

def get_pdf_fields(pdf_path: str) -> dict:
    """
    Extract all form field names and their current values from a PDF.
    
    Returns:
        dict: {field_name: {"value": current_value, "type": field_type}}
    """
    fields = {}
    try:
        reader = PdfReader(pdf_path)
        
        if reader.get_fields() is None:
            return fields
        
        for field_name, field_data in reader.get_fields().items():
            field_type = field_data.get("/FT", "Unknown")
            value = field_data.get("/V", "")
            
            # Clean up field type names
            type_map = {
                "/Tx": "Text",
                "/Btn": "Checkbox/Button",
                "/Ch": "Choice/Dropdown",
                "/Sig": "Signature"
            }
            field_type_str = type_map.get(str(field_type), str(field_type))
            
            fields[field_name] = {
                "value": str(value) if value else "",
                "type": field_type_str
            }
            
    except Exception as e:
        print(f"Error reading PDF fields: {e}")
        import traceback
        traceback.print_exc()
    
    return fields


def fill_pdf(template_path: str, output_path: str, data: dict) -> bool:
    """
    Fill a PDF form with the provided data.
    
    Args:
        template_path: Path to the template PDF
        output_path: Path for the filled PDF output
        data: Dictionary mapping PDF field names to values
        
    Returns:
        bool: True if successful, False otherwise
    """
    from pypdf.generic import NameObject, TextStringObject
    
    try:
        reader = PdfReader(template_path)
        writer = PdfWriter()
        
        # Use clone_reader_document_root to properly copy entire document including forms
        writer.clone_reader_document_root(reader)
        
        # Get field info to determine types
        field_info = reader.get_fields() or {}
        
        # Separate text fields and checkboxes
        text_data = {}
        checkbox_data = {}
        
        for field_name, value in data.items():
            if field_name in field_info:
                field_type = field_info[field_name].get("/FT", "")
                
                if str(field_type) == "/Btn":
                    # Checkbox
                    if value in (True, "Yes", "On", "1", 1, "true", "True"):
                        checkbox_data[field_name] = "/Yes"
                    else:
                        checkbox_data[field_name] = "/Off"
                else:
                    # Text field
                    text_data[field_name] = str(value)
            else:
                # Field not found in info, treat as text
                text_data[field_name] = str(value)
        
        # Update text fields using pypdf's built-in method
        if text_data:
            writer.update_page_form_field_values(
                writer.pages[0],
                text_data,
                auto_regenerate=False
            )
            if len(writer.pages) > 1:
                writer.update_page_form_field_values(
                    writer.pages[1],
                    text_data,
                    auto_regenerate=False
                )
        
        # Update checkbox fields directly in the AcroForm
        if checkbox_data and "/AcroForm" in writer._root_object:
            acroform = writer._root_object["/AcroForm"].get_object()
            if "/Fields" in acroform:
                _set_checkbox_values(acroform["/Fields"], checkbox_data)
        
        # Write output
        with open(output_path, "wb") as f:
            writer.write(f)
        
        return True
        
    except Exception as e:
        print(f"Error filling PDF: {e}")
        import traceback
        traceback.print_exc()
        return False


def _set_checkbox_values(fields, checkbox_data: dict):
    """Recursively find and set checkbox values."""
    from pypdf.generic import NameObject
    
    for field_ref in fields:
        field = field_ref.get_object() if hasattr(field_ref, 'get_object') else field_ref
        
        # Build full field name
        full_name = _get_full_field_name(field)
        
        # Check if this is a checkbox we need to update
        if full_name in checkbox_data:
            value = checkbox_data[full_name]
            # Set both /V and /AS for proper checkbox display
            field[NameObject("/V")] = NameObject(value)
            field[NameObject("/AS")] = NameObject(value)
        
        # Recurse into kids
        if "/Kids" in field:
            _set_checkbox_values(field["/Kids"], checkbox_data)


def _get_full_field_name(field_obj) -> str:
    """Build full hierarchical field name."""
    parts = []
    current = field_obj
    
    while current is not None:
        if "/T" in current:
            parts.insert(0, str(current["/T"]))
        
        if "/Parent" in current:
            parent_ref = current["/Parent"]
            current = parent_ref.get_object() if hasattr(parent_ref, 'get_object') else parent_ref
        else:
            current = None
    
    return ".".join(parts)


# =============================================================================
# TYPEFORM PAYLOAD PARSING
# =============================================================================

def extract_typeform_answers(payload: dict) -> dict:
    """
    Extract answers from Typeform webhook payload.
    
    Typeform webhook structure:
    {
        "event_id": "...",
        "event_type": "form_response",
        "form_response": {
            "form_id": "...",
            "token": "...",
            "submitted_at": "...",
            "definition": {
                "fields": [
                    {"id": "...", "ref": "...", "title": "...", "type": "..."}
                ]
            },
            "answers": [
                {
                    "field": {"id": "...", "ref": "...", "type": "..."},
                    "type": "text|email|number|boolean|choice|choices|date|...",
                    "text": "..." | "email": "..." | "number": N | "boolean": bool | ...
                }
            ]
        }
    }
    
    Returns:
        dict: {typeform_ref: answer_value}
    """
    answers = {}
    
    try:
        form_response = payload.get("form_response", {})
        raw_answers = form_response.get("answers", [])
        
        for answer in raw_answers:
            field_info = answer.get("field", {})
            
            # Prefer 'ref' over 'id' for mapping (ref is more human-readable)
            field_key = field_info.get("ref") or field_info.get("id")
            
            if not field_key:
                continue
            
            answer_type = answer.get("type", "")
            value = None
            
            # Handle different answer types
            if answer_type == "text":
                value = answer.get("text", "")
            
            elif answer_type == "email":
                value = answer.get("email", "")
            
            elif answer_type == "number":
                value = str(answer.get("number", ""))
            
            elif answer_type == "boolean":
                value = answer.get("boolean", False)
            
            elif answer_type == "date":
                value = answer.get("date", "")
            
            elif answer_type == "choice":
                # Single choice (dropdown, multiple choice with single select)
                choice = answer.get("choice", {})
                value = choice.get("label") or choice.get("other", "")
            
            elif answer_type == "choices":
                # Multiple choices
                choices = answer.get("choices", {})
                labels = choices.get("labels", [])
                other = choices.get("other", "")
                if other:
                    labels.append(other)
                value = ", ".join(labels)
            
            elif answer_type == "phone_number":
                value = answer.get("phone_number", "")
            
            elif answer_type == "url":
                value = answer.get("url", "")
            
            elif answer_type == "file_url":
                value = answer.get("file_url", "")
            
            elif answer_type == "payment":
                payment = answer.get("payment", {})
                value = f"{payment.get('amount', '')} {payment.get('currency', '')}"
            
            else:
                # Fallback: try to extract any value
                for key in ["text", "email", "number", "boolean", "date", "url"]:
                    if key in answer:
                        value = answer[key]
                        break
            
            if value is not None:
                answers[field_key] = value
                
    except Exception as e:
        print(f"Error extracting Typeform answers: {e}")
        import traceback
        traceback.print_exc()
    
    return answers


def map_to_pdf_fields(typeform_answers: dict) -> dict:
    """
    Map Typeform answers to PDF field names using FIELD_MAPPING.
    
    Args:
        typeform_answers: {typeform_ref: answer_value}
        
    Returns:
        dict: {pdf_field_name: value}
    """
    pdf_data = {}
    
    # Standard field mapping
    for typeform_ref, pdf_field in FIELD_MAPPING.items():
        if typeform_ref in typeform_answers:
            pdf_data[pdf_field] = typeform_answers[typeform_ref]
    
    # Handle benefits multiple choice question
    # The "benefits" ref should contain a comma-separated list of selected benefits
    if "benefits" in typeform_answers:
        benefits_value = typeform_answers["benefits"]
        
        # Handle both string (comma-separated) and list formats
        if isinstance(benefits_value, str):
            selected_benefits = [b.strip() for b in benefits_value.split(",")]
        elif isinstance(benefits_value, list):
            selected_benefits = benefits_value
        else:
            selected_benefits = [str(benefits_value)]
        
        # Check each selected benefit against our mapping
        for benefit in selected_benefits:
            benefit_clean = benefit.strip()
            if benefit_clean in BENEFIT_CHECKBOXES:
                pdf_data[BENEFIT_CHECKBOXES[benefit_clean]] = True
            else:
                # Try partial matching for flexibility
                for label, pdf_field in BENEFIT_CHECKBOXES.items():
                    if benefit_clean.lower() in label.lower() or label.lower() in benefit_clean.lower():
                        pdf_data[pdf_field] = True
                        break
    
    # Handle qualification method choice
    # Maps the single choice to the appropriate checkbox
    if "qualification_method" in typeform_answers:
        method = typeform_answers["qualification_method"]
        method_lower = method.lower() if isinstance(method, str) else ""
        
        if "public benefits" in method_lower or "option a" in method_lower or method_lower == "a":
            pdf_data[FIELD_MAPPING["qualifies_public_benefits"]] = True
        elif "poverty" in method_lower or "low income" in method_lower or "option b" in method_lower or method_lower == "b":
            pdf_data[FIELD_MAPPING["qualifies_low_income"]] = True
        elif "hardship" in method_lower or "basic needs" in method_lower or "option c" in method_lower or method_lower == "c":
            pdf_data[FIELD_MAPPING["qualifies_hardship"]] = True
    
    # Auto-populate Page 2 header fields from Page 1 data
    if FIELD_MAPPING["full_name"] in pdf_data:
        pdf_data[FIELD_MAPPING["page2_name"]] = pdf_data[FIELD_MAPPING["full_name"]]
    if FIELD_MAPPING["case_number"] in pdf_data:
        pdf_data[FIELD_MAPPING["page2_case_number"]] = pdf_data[FIELD_MAPPING["case_number"]]
    
    return pdf_data


# =============================================================================
# FLASK ROUTES
# =============================================================================

@app.route("/", methods=["GET"])
def index():
    """Serve the test UI."""
    return render_template("index.html")


@app.route("/api", methods=["GET"])
def api_info():
    """API information endpoint."""
    return jsonify({
        "status": "ok",
        "service": "PDF Filler for Typeform",
        "endpoints": {
            "/": "GET - Test UI form",
            "/webhook": "POST - Receive Typeform webhook and fill PDF",
            "/fields": "GET - List PDF template field names",
            "/health": "GET - Health check",
            "/download/<filename>": "GET - Download filled PDF"
        }
    })


@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint."""
    template_exists = os.path.exists(TEMPLATE_PDF)
    return jsonify({
        "status": "healthy",
        "template_exists": template_exists,
        "template_path": TEMPLATE_PDF
    })


@app.route("/fields", methods=["GET"])
def list_fields():
    """List all form fields in the template PDF."""
    if not os.path.exists(TEMPLATE_PDF):
        return jsonify({
            "error": f"Template PDF not found: {TEMPLATE_PDF}"
        }), 404
    
    fields = get_pdf_fields(TEMPLATE_PDF)
    return jsonify({
        "template": TEMPLATE_PDF,
        "field_count": len(fields),
        "fields": fields
    })


@app.route("/webhook", methods=["POST"])
def webhook():
    """
    Receive Typeform webhook, fill PDF, and return success response.
    """
    # Get the JSON payload
    payload = request.get_json(force=True, silent=True)
    
    if not payload:
        return jsonify({
            "success": False,
            "error": "No JSON payload received"
        }), 400
    
    # Log the incoming payload (for debugging)
    print("=" * 60)
    print("Received Typeform Webhook")
    print("=" * 60)
    print(json.dumps(payload, indent=2)[:2000])  # Truncate for logging
    print("=" * 60)
    
    # Check if template exists
    if not os.path.exists(TEMPLATE_PDF):
        return jsonify({
            "success": False,
            "error": f"Template PDF not found: {TEMPLATE_PDF}"
        }), 500
    
    # Extract answers from Typeform payload
    typeform_answers = extract_typeform_answers(payload)
    
    if not typeform_answers:
        return jsonify({
            "success": False,
            "error": "No answers extracted from payload",
            "hint": "Check that your Typeform questions have 'ref' tags set"
        }), 400
    
    print(f"Extracted {len(typeform_answers)} answers from Typeform")
    print(f"Answers: {typeform_answers}")
    
    # Map Typeform answers to PDF fields
    pdf_data = map_to_pdf_fields(typeform_answers)
    
    if not pdf_data:
        return jsonify({
            "success": False,
            "error": "No field mappings matched",
            "extracted_refs": list(typeform_answers.keys()),
            "configured_mappings": list(FIELD_MAPPING.keys()),
            "hint": "Update FIELD_MAPPING to match your Typeform ref tags"
        }), 400
    
    print(f"Mapped to {len(pdf_data)} PDF fields")
    print(f"PDF Data: {pdf_data}")
    
    # Generate output filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    form_token = payload.get("form_response", {}).get("token", "unknown")[:8]
    output_filename = f"output_{timestamp}_{form_token}.pdf"
    output_path = os.path.join(OUTPUT_DIR, output_filename)
    
    # Fill the PDF
    success = fill_pdf(TEMPLATE_PDF, output_path, pdf_data)
    
    if success:
        print(f"Successfully created: {output_path}")
        return jsonify({
            "success": True,
            "message": "PDF filled successfully",
            "output_file": output_filename,
            "output_path": output_path,
            "fields_filled": len(pdf_data),
            "timestamp": timestamp
        })
    else:
        return jsonify({
            "success": False,
            "error": "Failed to fill PDF",
            "hint": "Check server logs for details"
        }), 500


@app.route("/download/<filename>", methods=["GET"])
def download(filename):
    """Download a filled PDF by filename."""
    # Sanitize filename to prevent directory traversal
    safe_filename = os.path.basename(filename)
    file_path = os.path.join(OUTPUT_DIR, safe_filename)
    
    if not os.path.exists(file_path):
        return jsonify({
            "error": f"File not found: {safe_filename}"
        }), 404
    
    return send_file(
        file_path,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=safe_filename
    )


@app.route("/test", methods=["POST"])
def test_fill():
    """
    Test endpoint to fill PDF with sample data.
    Send a POST with JSON containing field values directly:
    {"PlaintiffName_Text": "John Doe", "Date_Text": "2024-01-15"}
    """
    data = request.get_json(force=True, silent=True)
    
    if not data:
        return jsonify({
            "error": "No JSON data provided"
        }), 400
    
    if not os.path.exists(TEMPLATE_PDF):
        return jsonify({
            "error": f"Template PDF not found: {TEMPLATE_PDF}"
        }), 404
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_filename = f"test_{timestamp}.pdf"
    output_path = os.path.join(OUTPUT_DIR, output_filename)
    
    success = fill_pdf(TEMPLATE_PDF, output_path, data)
    
    if success:
        return jsonify({
            "success": True,
            "output_file": output_filename,
            "output_path": output_path
        })
    else:
        return jsonify({
            "success": False,
            "error": "Failed to fill PDF"
        }), 500


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("PDF Filler Backend for Typeform")
    print("=" * 60)
    print(f"Template PDF: {TEMPLATE_PDF}")
    print(f"Output Directory: {OUTPUT_DIR}")
    print(f"Field Mappings: {len(FIELD_MAPPING)}")
    print("=" * 60)
    
    # Check if template exists
    if os.path.exists(TEMPLATE_PDF):
        fields = get_pdf_fields(TEMPLATE_PDF)
        print(f"Template has {len(fields)} form fields")
    else:
        print(f"WARNING: Template PDF not found at '{TEMPLATE_PDF}'")
        print("Please add your template PDF before receiving webhooks.")
    
    print("=" * 60)
    print("Starting Flask server...")
    print("Webhook URL: http://localhost:5000/webhook")
    print("=" * 60)
    
    app.run(host="0.0.0.0", port=5000, debug=True)
