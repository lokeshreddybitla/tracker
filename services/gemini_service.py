import json
import io
import base64


def _clean_json(text: str) -> dict:
    """Strip markdown fences and parse JSON safely."""
    text = text.strip()
    if "```" in text:
        parts = text.split("```")
        # take the part after the first fence
        text = parts[1] if len(parts) > 1 else parts[0]
        if text.startswith("json"):
            text = text[4:]
    text = text.strip()
    return json.loads(text)


class GeminiService:
    BILL_PROMPT = """
You are a bill/receipt extraction expert.
Analyze the provided bill or receipt and return ONLY a valid JSON object with this exact structure:
{
  "store_name": "string - name of merchant/store/restaurant",
  "date": "YYYY-MM-DD or empty string",
  "bill_number": "invoice/receipt number or empty string",
  "items": [
    {"name": "item name", "quantity": 1, "unit_price": 0.0, "total_price": 0.0}
  ],
  "subtotal": 0.0,
  "tax": 0.0,
  "discount": 0.0,
  "total": 0.0,
  "payment_method": "detected method or empty string",
  "category": "one of: Food & Dining, Groceries, Transportation, Shopping, Entertainment, Healthcare, Utilities, Education, Travel, Housing, Personal Care, Insurance, Subscriptions, Investments, Others",
  "currency": "currency symbol detected",
  "notes": "any extra relevant details"
}
Return ONLY the JSON object. No explanation, no markdown, no extra text.
"""

    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        self._model = None
        self._configured = False
        if api_key:
            self._configure(api_key)

    def _configure(self, api_key: str):
        try:
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            self._model = genai.GenerativeModel("gemini-2.5-flash")
            self._configured = True
        except Exception as e:
            self._configured = False
            raise RuntimeError(f"Gemini configuration failed: {e}")

    def reconfigure(self, api_key: str):
        self.api_key = api_key
        self._configure(api_key)

    def is_configured(self) -> bool:
        return self._configured

    # ── Image analysis ──────────────────────────────────────────────
    def analyze_image(self, image_bytes: bytes, filename: str = "image") -> dict:
        """Send an image to Gemini Vision and extract bill data."""
        if not self._configured:
            return {"error": "Gemini API not configured."}
        try:
            from PIL import Image as PILImage
            import google.generativeai as genai

            img = PILImage.open(io.BytesIO(image_bytes))
            response = self._model.generate_content([self.BILL_PROMPT, img])
            return _clean_json(response.text)
        except Exception as e:
            return {"error": str(e)}

    # ── Text-based analysis ─────────────────────────────────────────
    def analyze_text(self, text_content: str, filename: str = "document") -> dict:
        """Send extracted text to Gemini and extract bill data."""
        if not self._configured:
            return {"error": "Gemini API not configured."}
        prompt = self.BILL_PROMPT + f"\n\nDocument content:\n{text_content[:12000]}"
        try:
            response = self._model.generate_content(prompt)
            return _clean_json(response.text)
        except Exception as e:
            return {"error": str(e)}

    # ── PDF analysis (via page images) ──────────────────────────────
    def analyze_pdf_bytes(self, pdf_bytes: bytes, filename: str = "file.pdf") -> dict:
        """Convert PDF to images then analyse each page; merge results."""
        if not self._configured:
            return {"error": "Gemini API not configured."}
        try:
            import pypdf

            reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
            text = ""
            for page in reader.pages:
                t = page.extract_text()
                if t:
                    text += t + "\n"

            if text.strip():
                return self.analyze_text(text, filename)

            # Fallback: ask Gemini with raw bytes encoded as base64 text description
            return {"error": "PDF has no extractable text. Please upload a scanned image instead."}
        except Exception as e:
            return {"error": str(e)}

    # ── Auto-categorize expense ──────────────────────────────────────
    def categorize(self, title: str, description: str = "") -> str:
        if not self._configured:
            return "Others"
        prompt = (
            "Categorize this expense into exactly one of these categories:\n"
            "Food & Dining, Groceries, Transportation, Shopping, Entertainment, Healthcare, "
            "Utilities, Education, Travel, Housing, Personal Care, Insurance, Subscriptions, "
            "Investments, Others\n\n"
            f"Expense title: {title}\nDescription: {description}\n\n"
            "Return ONLY the category name, nothing else."
        )
        try:
            response = self._model.generate_content(prompt)
            return response.text.strip()
        except Exception:
            return "Others"

    # ── Financial insights ───────────────────────────────────────────
    def get_insights(self, summary: dict) -> dict:
        if not self._configured:
            return {"error": "Gemini API not configured.", "insights": []}
        prompt = (
            "You are a personal finance advisor. Analyze these monthly expense statistics "
            "and provide 4–6 actionable insights.\n\n"
            f"Data:\n{json.dumps(summary, indent=2)}\n\n"
            "Return ONLY a JSON object:\n"
            "{\n"
            '  "insights": [\n'
            '    {"title": "...", "description": "...", "type": "warning|tip|info|success"}\n'
            "  ],\n"
            '  "score": 7,\n'
            '  "summary": "brief overall assessment"\n'
            "}"
        )
        try:
            response = self._model.generate_content(prompt)
            return _clean_json(response.text)
        except Exception as e:
            return {"error": str(e), "insights": []}
