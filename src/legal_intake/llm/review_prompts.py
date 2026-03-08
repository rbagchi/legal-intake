"""Review classification prompts."""

REVIEW_CLASSIFICATION_PROMPT = """Analyze the user's response to a confirmation request.
The assistant asked "Is this correct?" and showed this data: {data_context}

Determine:
1. Is the user confirming the information is correct?
2. If not, are they providing corrections?
Extract corrections using EXACTLY these field names: {valid_fields_str}
3. Is the response ambiguous and needs clarification?

RULES:
- If the user says YES/CORRECT/RIGHT first and the "but" or "actually" is followed by 
  a THANK YOU or polite acknowledgment (not a correction), treat as AFFIRMATIVE.
- Examples of affirmative with polite "but": "That looks good, but thanks!" → is_affirmative=True
- Examples of affirmative with "actually": "Actually yes, that's correct" → is_affirmative=True
- Only treat as correction if there's an actual data correction after "but/except/actually".
- "Actually no" or "No, actually" → is_affirmative=False
- "Yes, that's right, except..." where "except" introduces a real correction → is_affirmative=False

Examples:
- "Yes, that's right, except my name is John not Jon" 
  → is_affirmative=False, corrections={{"full_name": "John"}}
- "Perfect! But the amount was $1,500 not $3,000" 
  → is_affirmative=False, corrections={{"amount": "$1,500"}}
- "That looks good, but thanks!" 
  → is_affirmative=True
- "Actually yes, that's correct"
  → is_affirmative=True
- "Looks good" (no qualifiers) 
  → is_affirmative=True
- "Yes, that's correct" (no corrections embedded)
  → is_affirmative=True"""
