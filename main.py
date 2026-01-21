import os
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List
import PyPDF2
from openai import OpenAI
from dotenv import load_dotenv
load_dotenv()
client = OpenAI(
    api_key= os.getenv("GEMINI_API_KEY"),
    base_url= "https://generativelanguage.googleapis.com/v1beta/openai/"
)
def parse_pdf(file_path: str) -> str:
    """Extract text from a PDF file or markdown/text file."""
    try:
        with open(file_path, 'rb') as f:
            # Read first few bytes to check file type
            first_bytes = f.read(10)
            f.seek(0)  # Reset to beginning
            
            # Check if it's a PDF (starts with %PDF)
            if first_bytes.startswith(b'%PDF'):
                pdf_reader = PyPDF2.PdfReader(f)
                text = ""
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
                return text
            else:
                # It's a text file (markdown, txt, etc.)
                content = f.read().decode('utf-8', errors='ignore')
                return content
    except Exception as e:
        raise RuntimeError(f"Failed to parse PDF: {e}")

def setup_ai_client(brd_content:str) -> str:
    """Setup and return the AI client."""
    prompt = f"""
    You are an expert QA Test automation Engineer specializing in BDD and Gherkin test scenarios and syntax.
    Analyze the following Business Requirements Document (BRD) content and generate a comprehensive Gherkin feature file with comprehensive test scenarios covering all requirements.
    BRD CONTENT:
    {brd_content}

    REQUIREMENTS FOR THE FEATURE FILE GENERATION:
    1.  ** Feature Structure: **
        - Include a clear Feature description with business context.
        - Include appropriate tags at the Feature level (e.g., @regression, @smoke, @critical, @functional).
        - Add background section when applicable.
    2. ** Test Scenarios Coverage: **
        - ** Positive Test Cases: ** Valid inputs and expected successful outcomes.
        - ** Negative Test Cases: ** Invalid inputs, error handling,validation failures.
        - ** Edge Cases: ** Boundary values, empty inputs, maximum/minimum limits.
        - ** Business Rules: ** Scenarios that validate specific business logic outlined in the BRD.
    3. ** Field Testing( For All Fields - Mandatory and Optional) : **
        -** Mandatory Fields: **
            -Missing field validation.
            -Empty field validation.
            -Format validation
            -Length validation
            -Special character handling.
            -Data type validation.
        -** Optional Fields: **
            -Valid input handling.
            -Empty/null handling.
            -Format validation when applicable.
            -Integration with mandatory fields.
    4. ** Test Data Requirements: **
        - Include specific test data in Examples tables
        - Cover all boundary conditions.
        -Include valid and invalid data sets.
        -Real-world senario data
    5. ** Tags to Include: **
        - @positive - for happy path scenarios.
        - @negative - for error scenarios.
        - @edge_case - for boundary cases.
        - @mandatory_field - scenarios for mandatory fields.
        - @optional_field - scenarios for optional fields.
        - @validation - for validation scenarios.
        - @smoke - for critical functionality
        - @regression - for comprehensive testing
        - @functional - for functional requirements
        - @security - for security related scenarios if applicable.
        - @performance - for performance related scenarios if applicable.
    6. ** Scenario Outline Usage: **
        - Use Scenario Outlines with Examples for data-driven tests.
        - Include multiple data sets covering all conditions.
    7. **Clear and Descriptive: **
        - Use business language, not technical jargon.
        - Make steps readable by non-technical stakeholders.
        - Include meaningful assertions.

    GENERATE THE COMPLETE FEATURE FILE(s) with:
    -All identified features from the BRD.
    -Complete test coverage
    -Proper Gherkin syntax
    -Comprehensive Examples tables
    -Appropriate tagging

    Format the output as valid Gherkin feature files that can be directly used with Cucumber or similar BDD frameworks.
    """
    try:
        response = client.chat.completions.create(
                    model="gemini-2.5-flash",
                    messages=[
                        {"role": "system", "content": "You are an expert QA Test automation Engineer specializing in BDD and Gherkin test scenarios and syntax."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7,
                    max_tokens=8000
                )
        return response.choices[0].message.content
    except Exception as e:
        raise RuntimeError(f"Failed to setup AI client: {e}")

def extract_feature_files(generated_content: str) -> Dict[str, str]:
    """Extract individual feature files from the generated content."""
    features = {}
    pattern = r'(?:```gherkin\n|```feature\n|:```\n)?(Feature:.*?)(?:```|\Z)'
    matches = re.findall(pattern, generated_content, re.DOTALL)
    if matches:
        for i, feature_content in enumerate(matches ,1):
            feature_name_match = re.search(r'Feature:\s*(.+)', feature_content)
            if feature_name_match:
                feature_name = feature_name_match.group(1).strip()
                filename = re.sub(r'[^\w\s-]', '', feature_name.lower())
                filename = re.sub(r'[\s]+', '_', filename)
                features[f"{filename}.feature"] = feature_content.strip()
            else:
                features[f"feature_{i}.feature"] = feature_content.strip()
    else:
        features["generated_feature.feature"] = generated_content.strip()

    return features

def save_feature_files(feature_files: Dict[str, str], brd_filename: str) -> List[str]:
    """Save the generated feature files to the specified directory."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    brd_name = Path(brd_filename).stem
    output_path = Path(os.getenv("OUTPUT_DIR", "generated_features")) / f"{brd_name}_{timestamp}"
    output_path.mkdir(parents=True, exist_ok=True)
    saved_files = []
    for filename, content in feature_files.items():
        file_path = output_path / filename
        with open(file_path, 'w' , encoding='utf-8') as f:
            f.write(content)
        saved_files.append(str(file_path))
    
    return saved_files

def process_brd_to_feature(brd_file_path: str) -> List[str]:
    """
    Process a BRD PDF file and generate a feature file with test scenarios.

    Args:
        brd_file_path: Path to the input BRD PDF file.

    Returns:
        List of generated feature file paths.
    """
    print(f"Processing BRD file: {brd_file_path}")

    # Validate file existence
    if not os.path.exists(brd_file_path):
        raise FileNotFoundError(f"BRD file not found: {brd_file_path}")
    # Validate file format
    file_extension = Path(brd_file_path).suffix.lower()
    if file_extension != '.pdf':
        raise ValueError("Input file must be a PDF")

    # Parse PDF document
    print("\n Step 1: Parsing BRD document...")
    brd_content = parse_pdf(brd_file_path)
    print("  ✓ BRD document parsed successfully.")

    # Setup AI client
    print("\n Step 2: Setting up AI client...")
    generated_content = setup_ai_client(brd_content)

    # Generate feature file
    print("\n Step 3: Generating feature file...")
    # generated_content = generate_feature(client, brd_content)

    # Extracted individual feature files
    print("\n Step 4: Extracting feature files...")
    feature_files = extract_feature_files(generated_content)
    print(f"  ✓ Extracted {len(feature_files)} feature files.")

    # Save feature files
    print("\n Step 5: Saving feature files...")
    saved_files = save_feature_files(feature_files, os.path.dirname(brd_file_path))
    print(f"  ✓ Saved {len(saved_files)} feature files.")
    return saved_files


def main():
    """Main entry point for BRD to Feature file processing."""
    print("=" * 70)
    print("BRD to Feature File Processor")
    print("=" * 70)
    
    # Get BRD file path from user
    brd_file_path = input("Enter the path to the BRD PDF file: ").strip()
    brd_file_path = brd_file_path.strip('"').strip("'")  # Clean quotes if any
    try:
        feature_files = process_brd_to_feature(brd_file_path)
        print("\nProcessing complete. Generated feature files:")
        for file in feature_files:
            print(f" - {file}")
    except Exception as e:
        print(f"Error: {e}")


main()

