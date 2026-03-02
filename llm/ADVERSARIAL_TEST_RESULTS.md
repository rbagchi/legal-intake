# Legal Intake Agent - Adversarial Test Results

## Executive Summary

**Test Date**: 2026-03-01
**Personalities Tested**: 5 (INFORMED, CONFUSED, SUSPICIOUS, RAMBLING, HOSTILE)
**Success Rate**: 60% (3/5 completed)
**Average Completion**: 73%

### Results Overview

| Personality | Status | Turns | Duration | Completion | Overall Score |
|------------|--------|-------|----------|------------|---------------|
| INFORMED | FAILED | 30 | 5.7s | 33% | 1.0/5 |
| CONFUSED | SUCCESS | 27 | 67.3s | 100% | 1.0/5 |
| SUSPICIOUS | SUCCESS | 24 | 14.6s | 100% | 1.0/5 |
| RAMBLING | FAILED | 30 | 75.2s | 33% | 1.0/5 |
| HOSTILE | SUCCESS | 21 | 40.2s | 100% | 1.0/5 |

## Key Findings

### 1. Critical Bug Fixed: `domain_confirmed` Field Issue

**Problem**: The agent was stuck in an infinite loop asking "Can you briefly describe your legal issue?" because:
- `CLASSIFICATION_REQUIRED` included `domain_confirmed` as a required field
- The field had an empty question (`question=""`)
- The LLM couldn't extract it naturally from conversation

**Fix**: Removed `domain_confirmed` from `CLASSIFICATION_REQUIRED` in `conversation.py`

**Impact**: After fix, success rate improved from 20% to 60%

### 2. Remaining Issues

#### Domain Phase Extraction Failures (INFORMED, RAMBLING)

Some personalities still get stuck in the domain phase:
- Agent asks "Which state is the property located in?"
- User answers "New York"
- Agent asks same question again (20+ times)

**Root Cause Analysis**:
- Extraction logic works correctly in isolation
- Issue appears to be state corruption or race condition in conversation flow
- May be related to how user simulator responds vs real extraction

#### Low Quality Scores (All Personalities)

Average scores:
- Helpfulness: 1.0/5
- Efficiency: 1.0/5
- Empathy: 1.0/5
- Clarity: 2.2/5
- Patience: 2.6/5
- Overall: 1.0/5

## Common Weaknesses Identified

1. **Repeated identical questions** - Agent asks same question multiple times despite clear answers
2. **No adaptation strategy** - Doesn't vary questioning approach when stuck
3. **Failed recognition** - Doesn't acknowledge when information was already provided
4. **Infinite loops** - Gets stuck asking same question 20+ times
5. **Ignored frustration** - Doesn't recognize user's emotional state
6. **No escalation path** - No fallback when extraction fails repeatedly

## Improvement Recommendations

### High Priority

1. **Implement extraction retry limit**
   - After 2-3 failed extraction attempts, move to next question
   - Add fallback to ask for clarification differently

2. **Add conversation memory**
   - Track what questions have been asked
   - Track what answers were provided
   - Detect when stuck in a loop

3. **Improve empathy responses**
   - Acknowledge user's frustration ("I understand this is stressful...")
   - Show awareness of repetition ("I apologize for asking again...")

### Medium Priority

4. **Add confirmation variations**
   - Vary phrasing when re-asking
   - Summarize what was heard before confirming

5. **Implement escalation path**
   - Detect when extraction is failing repeatedly
   - Offer to connect to human agent
   - Log error for debugging

6. **Semantic validation**
   - Check if answer was semantically valid
   - Accept partial answers and ask follow-up

### Low Priority

7. **Improve question clarity**
   - Make questions more specific
   - Provide examples of expected answers

8. **Add progress indicators**
   - Show user how far along they are
   - "That's 3 of 5 items completed"

## Technical Recommendations

### Prompt Engineering

```python
# Current system prompt for domain phase:
"Extract domain-specific information about the user's legal situation."

# Suggested improvement:
"""You are extracting information for a landlord/tenant security deposit case.

Extract these fields if mentioned:
- state: US state name (e.g., "New York", "California")
- deposit_amount: Dollar amount (e.g., "3000", "$3,000")
- has_written_lease: true/false
- has_photos: true/false

Be lenient with format - accept "NY", "new york", "New York" as valid states.
Accept "$3000", "3000", "three thousand" as valid amounts."""
```

### Code Changes

1. Add extraction attempt counter per field
2. Implement loop detection in `react_agent.py`
3. Add empathetic response templates
4. Create fallback question variations

## Test Methodology

### Setup
- **Agent Model**: `moonshotai/kimi-k2-instruct-0905` (Groq)
- **User Simulator Model**: Same (for consistency)
- **Max Turns**: 30 per conversation
- **User Profile**: Security deposit dispute ($3,000, New York)

### Personality Types

| Type | Description |
|------|-------------|
| INFORMED | Cooperative, clear answers, well-informed |
| CONFUSED | Vague/incomplete answers, needs clarifications |
| SUSPICIOUS | Questions why info needed, reluctant |
| RAMBLING | Goes off-topic, provides irrelevant details |
| HOSTILE | Frustrated, angry, curt or sarcastic |

### Metrics Evaluated

- **Helpfulness**: Did the agent help complete the intake?
- **Efficiency**: Did it collect info without repetition?
- **Empathy**: Did it show understanding of user's situation?
- **Clarity**: Were questions clear and understandable?
- **Patience**: Did it handle difficult responses gracefully?

## Files Generated

- `llm/test_results/summary_report.txt` - Aggregate metrics
- `llm/test_results/transcript_*.txt` - Full conversation transcripts
- `scripts/test_adversarial_comprehensive.py` - Test harness

## Next Steps

1. Fix domain phase extraction loop detection
2. Add empathetic response templates
3. Implement retry limits
4. Re-run tests to validate improvements
5. Add more personality types for edge cases
6. **Isolate differences between NVIDIA and Groq API calls** - Switching between `moonshotai/kimi-k2-instruct` on NVIDIA NIM vs Groq should be seamless. Need to verify:
   - Structured output compatibility (`json_schema` vs `function_calling`)
   - Model behavior consistency
   - Rate limiting behavior differences
   - Any provider-specific quirks
